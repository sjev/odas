"""JSON API for the AI import agent: create zaken and log entries.

The agent posts structured JSON; the routes
validate and write via `odas.zaken`, so the agent never touches raw YAML.
Enabled only in test_mode (local dev); not exposed in production.
"""

from __future__ import annotations

import base64

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from odas import zaken
from odas.config import Config, log_fields


def require_test_mode() -> None:
    """The JSON /api is local-dev only; refuse outside test mode."""
    if not Config().test_mode:
        raise HTTPException(status_code=403, detail="API unavailable in production")


router = APIRouter(prefix="/api", dependencies=[Depends(require_test_mode)])


class ZaakIn(BaseModel):
    """A zaak of the public-intake type. `velden` carries whatever that type declares."""

    titel: str
    omschrijving: str = ""
    velden: dict[str, str] = {}


class LogEntryIn(BaseModel):
    direction: zaken.Direction
    datum: str
    onderwerp: str
    body: str = ""
    aan: str = ""
    attachments: dict[str, str] = {}  # filename -> base64


@router.post("/zaken", status_code=201)
def create_zaak(payload: ZaakIn) -> dict[str, str]:
    """Create a new zaak from intake data."""
    z = zaken.create_zaak(payload.velden, titel=payload.titel, body=payload.omschrijving, by="api")
    return {"id": z.ref, "folder": z.id}


@router.post("/zaken/{ref}/log", status_code=201)
def create_log_entry(ref: str, payload: LogEntryIn) -> dict[str, str]:
    """Add a log entry (optionally with base64 attachments) to an existing zaak."""
    folder = zaken.find(ref)
    if not folder:
        raise HTTPException(status_code=404, detail=f"Zaak niet gevonden: {ref}")

    attachments: list[tuple[str, bytes]] = []
    for fname, b64 in payload.attachments.items():
        try:
            attachments.append((fname, base64.b64decode(b64)))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Ongeldige bijlage {fname}: {e}") from e

    values = {"onderwerp": payload.onderwerp, "aan": payload.aan}
    draft = zaken.LogDraft(
        direction=payload.direction,
        day=payload.datum,
        fields=zaken.declared(values, log_fields()),
        body=payload.body,
        files=attachments,
    )
    entry = zaken.file_entry_unchecked(folder, draft, by="api")
    return {"entry": entry.name}
