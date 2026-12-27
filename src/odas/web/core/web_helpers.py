"""Request-level helpers shared by the route modules: who is asking, and may they.

The access rule itself lives in `access`, which needs no `Request`. Template
context lives in `zaak_view`.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, Request

from odas import access, zaken
from odas.config import get_config


def require_team(request: Request) -> None:
    viewer = access.of(request)
    refusal = access.create_refusal(viewer)
    if refusal:
        if not viewer.is_team:  # a full demonstration also refuses, and that is no intrusion
            access.record(request, "access_refused", detail=request.url.path)
        raise HTTPException(status_code=403, detail=refusal)


def require_admin(request: Request) -> None:
    """The team, outside a demonstration. There every visitor is the team, and the
    logs hold the addresses of the others who mailed it."""
    if get_config().demo is not None:
        raise HTTPException(status_code=404, detail="pagina niet gevonden")
    require_team(request)


def zaak_folder(request: Request, zaak_id: str) -> Path:
    """Resolve zaak_id to its folder, enforcing access.

    A zaak the viewer holds no grant on answers 404, the same as one that does not
    exist: the number of zaken we hold is itself not theirs to learn.
    """
    folder = zaken.find(zaak_id)
    if folder is None:
        raise HTTPException(status_code=404, detail="zaak niet gevonden")
    if not access.may_access(access.of(request), zaken.load_safe(folder)):
        access.record(request, "access_refused", detail=request.url.path)
        raise HTTPException(status_code=404, detail="zaak niet gevonden")
    return folder


def token_folder(request: Request, token: str) -> Path:
    """Resolve a reply token to its zaak folder. Raises 404."""
    folder = zaken.find_by_token(token)
    if folder is None:
        access.record(request, "unknown_token")  # never the token: a mistyped one is nearly a key
        raise HTTPException(status_code=404, detail="pagina niet gevonden")
    return folder


def get_by(request: Request) -> str:
    return access.actor(access.of(request))
