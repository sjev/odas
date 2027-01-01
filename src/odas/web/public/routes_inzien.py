"""Public indiener pages: reply-token view, reply POST, own-fields editor."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from odas import zaken
from odas.config import public_fields
from odas.fields import Field
from odas.web.core.forms import read_uploads
from odas.web.core.templating import templates
from odas.web.core.web_helpers import token_folder
from odas.web.log import log_files
from odas.web.zaken.zaak_view import public_view, zaak_context

router = APIRouter()


def _indiener_fields(folder: Path) -> dict[str, Field]:
    """The fields the indiener may edit. One rule, shared with the intake form."""
    return public_fields(zaken.load_safe(folder).soort)


@router.get("/inzien-{token}", tags=["public"])
async def inzien(request: Request, token: str, sent: str = "") -> Response:
    folder = token_folder(request, token)
    ctx = zaak_context(request, folder, public=True, values={}, errors={}, sent=bool(sent))
    return templates.TemplateResponse(request=request, name="zaak.html", context=ctx)


@router.post("/inzien-{token}", tags=["public"])
async def reply_submit(
    request: Request,
    token: str,
    naam: str = Form(""),
    onderwerp: str = Form(""),
    bericht: str = Form(""),
    documenten: list[UploadFile] = File(default=[]),
) -> Response:
    folder = token_folder(request, token)
    naam, onderwerp, bericht = naam.strip(), onderwerp.strip(), bericht.strip()
    values = {"naam": naam, "onderwerp": onderwerp, "bericht": bericht}  # fills the form again
    errors = {key: "Dit veld is verplicht." for key, value in values.items() if not value}
    docs, doc_error = await read_uploads([f for f in documenten if f.filename])
    if doc_error:
        errors["documenten"] = doc_error

    if errors:
        ctx = zaak_context(request, folder, public=True, values=values, errors=errors, sent=False)
        return templates.TemplateResponse(
            request=request, name="zaak.html", context=ctx, status_code=422
        )

    # No notice mail to the team: the IN sets the flag, and the digest carries the flag.
    draft = zaken.LogDraft(
        direction="IN",
        day="",
        fields={"onderwerp": onderwerp},
        body=bericht,
        files=docs,
    )
    # Reading the PDFs takes seconds; the loop serves everyone.
    await run_in_threadpool(
        zaken.file_entry_unchecked, folder, draft, naam, act="reactie ontvangen"
    )
    return RedirectResponse(f"/inzien-{token}?sent=1#success-banner", status_code=303)


@router.get("/inzien-{token}/log/{entry_name}/bijlage/{filename}", tags=["public"])
async def inzien_attachment(
    request: Request, token: str, entry_name: str, filename: str
) -> Response:
    """A document of a log item the indiener can see.

    `public_view` is the one rule for which items reach them, so an internal
    note is no more fetchable here than it is readable there. The message
    itself is not a document, and stays with the team.
    """
    folder = token_folder(request, token)
    stem = entry_name.removesuffix(".md")
    entries = public_view(zaken.load(folder)).log_entries
    if filename in zaken.SKIP or not any(e.name == stem for e in entries):
        raise HTTPException(status_code=404, detail="bijlage niet gevonden")
    return log_files.serve(folder, stem, filename)


@router.get("/inzien-{token}/bewerken", tags=["public"])
async def inzien_edit_form(request: Request, token: str) -> Response:
    folder = token_folder(request, token)
    fields = _indiener_fields(folder)
    if not fields:
        raise HTTPException(status_code=404, detail="pagina niet gevonden")
    ctx = {"zaak": zaken.load(folder), "token": token, "error": None, "fields": fields}
    return templates.TemplateResponse(request=request, name="inzien_bewerken.html", context=ctx)


@router.post("/inzien-{token}/bewerken", tags=["public"])
async def inzien_edit(request: Request, token: str) -> Response:
    """Indiener edits a small whitelist of fields; other fields stay untouched."""
    folder = token_folder(request, token)
    fields = _indiener_fields(folder)
    if not fields:
        raise HTTPException(status_code=404, detail="pagina niet gevonden")
    form = await request.form()
    # Iterate the fields the role may edit, not the submitted keys: an injected
    # key is never read. A field owning several disk keys contributes all of them.
    updates = {k: str(form.get(k, "")) for key, f in fields.items() for k in f.disk_keys(key)}
    try:
        zaken.update_fields(folder, updates, by="indiener")
    except ValueError as e:
        z = zaken.load(folder)
        z.frontmatter.update(updates)  # keep the indiener's submitted values on the form
        ctx = {"zaak": z, "token": token, "error": str(e), "fields": fields}
        return templates.TemplateResponse(
            request=request, name="inzien_bewerken.html", context=ctx, status_code=422
        )
    return RedirectResponse(f"/inzien-{token}", status_code=303)
