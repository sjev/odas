"""Zaak log-entry routes: the URLs, the auth, and the making and the editing of an entry."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from odas import access, mail, notices, zaken
from odas.web.core.forms import log_values, read_uploads
from odas.web.core.templating import templates
from odas.web.core.web_helpers import get_by, zaak_folder
from odas.web.log import log_files, log_handlers, log_mention
from odas.web.zaken.zaak_view import zaak_context

router = APIRouter()


def _entry_or_404(folder: Path, entry_name: str) -> zaken.LogEntry:
    entry = zaken.find_entry(folder, entry_name)
    if entry is None:
        raise HTTPException(status_code=404, detail="log-item niet gevonden")
    return entry


async def _refused(request: Request, folder: Path, error: str, mail_error: str = "") -> Response:
    """The zaak page again, with the error and everything the person typed."""
    form = await request.form()
    context = zaak_context(
        request,
        folder,
        log_error=error,
        mail_error=mail_error,
        log_fm=await log_values(request),
        log_body=form.get("body"),
        log_direction=form.get("direction") or "LOG",
        log_date=form.get("entry_date") or date.today().isoformat(),
    )
    return templates.TemplateResponse(
        request=request, name="zaak.html", context=context, status_code=422
    )


@router.post("/zaken/{ref}/log", tags=["ui"])
async def log_create(
    request: Request,
    ref: str,
    direction: str = Form("LOG"),
    entry_date: str = Form(""),
    body: str = Form(""),
    action: str = Form(""),  # "send" = the Verstuur e-mail button
    documenten: list[UploadFile] = File(default=[]),
) -> Response:
    """Make one log entry. A refused save comes back on the zaak page it was typed on."""
    folder = zaak_folder(request, ref)
    by = get_by(request)
    docs, upload_error = await read_uploads([f for f in documenten if f.filename])
    if upload_error:
        return await _refused(request, folder, upload_error)
    if action == "send" and direction != "UIT":
        return await _refused(request, folder, log_handlers.ONLY_UIT)
    mentions = notices.check_mentions(folder, body)
    if mentions.error:
        return await _refused(request, folder, mentions.error)

    try:
        draft = zaken.LogDraft(
            direction=zaken.parse_direction(direction),
            day=entry_date,
            fields=await log_values(request),
            body=body,
            sender=access.sender(by),
            files=docs,
        )
        if action == "send":
            entry = await log_handlers.send_and_file(folder, ref, draft, by)
        else:
            # A worker thread: reading the PDFs takes seconds, and the loop serves everyone.
            entry = await run_in_threadpool(zaken.file_entry, folder, draft, by)
    except mail.MailError as e:
        return await _refused(request, folder, str(e), mail_error=str(e))
    except ValueError as e:
        return await _refused(request, folder, str(e))

    label = draft.fields.get("onderwerp") or entry.name.removesuffix(".md")
    link = str(request.url_for("zaak_view", zaak_id=ref))
    notice = notices.MentionNotice(ref=ref, onderwerp=label, text=body, link=link, by=by)
    not_told = notices.send_mentions(folder, notice, mentions)
    return RedirectResponse(log_mention.case_url(ref, not_told), status_code=303)


@router.get("/zaken/{ref}/personen", tags=["ui"])
async def people(request: Request, ref: str) -> Response:
    """Who a note on this zaak may mention: the hint list behind `@`."""
    folder = zaak_folder(request, ref)
    return JSONResponse(log_mention.people_list(zaken.load(folder).toegang))


@router.get("/zaken/{ref}/log/{entry_name}/bewerken", tags=["ui"])
async def log_edit_form(request: Request, ref: str, entry_name: str) -> Response:
    folder = zaak_folder(request, ref)
    raw = zaken.read_log_entry_raw(folder, entry_name)
    if raw is None:
        raise HTTPException(status_code=404, detail="log-item niet gevonden")
    return templates.TemplateResponse(
        request=request,
        name=log_handlers.TEMPLATE,
        context=log_handlers.log_edit_context(folder, ref, entry_name, raw),
    )


@router.get("/zaken/{ref}/log/{entry_name}/verwijderen", tags=["ui"])
async def log_delete_form(request: Request, ref: str, entry_name: str) -> Response:
    """The one confirm step: what goes, how much of it, and where it lands."""
    folder = zaak_folder(request, ref)
    entry = _entry_or_404(folder, entry_name)
    return templates.TemplateResponse(
        request=request,
        name="verwijderen.html",
        context={
            "ref": ref,
            "kop": "Logboek-item verwijderen",
            "wat": entry.frontmatter.get("onderwerp") or entry.name,
            "aantal": len(entry.attachments),
            "action_url": f"/zaken/{ref}/log/{entry_name}/verwijderen",
            "cancel_url": f"/zaken/{ref}/log/{entry_name}/bewerken",
        },
    )


@router.post("/zaken/{ref}/log/{entry_name}/verwijderen", tags=["ui"])
async def log_delete(request: Request, ref: str, entry_name: str) -> Response:
    folder = zaak_folder(request, ref)
    _entry_or_404(folder, entry_name)
    zaken.trash_entry(folder, entry_name, get_by(request))
    return RedirectResponse(f"/zaken/{ref}", status_code=303)


@router.get("/zaken/{ref}/log/{entry_name}/bericht", tags=["ui"])
async def log_message(request: Request, ref: str, entry_name: str) -> Response:
    """The stored message as readable text: what the `.eml` window shows."""
    folder = zaak_folder(request, ref)
    path = log_files.entry_file(folder, entry_name, mail.RAW_NAME)
    return PlainTextResponse(mail.readable(path.read_bytes()))


@router.get("/zaken/{ref}/log/{entry_name}/bijlage/{filename}", tags=["ui"])
async def log_attachment(request: Request, ref: str, entry_name: str, filename: str) -> Response:
    """Any file in the entry, including the received `bericht.eml`: the message is
    stored as an ordinary attachment, so it needs no route of its own."""
    return log_files.serve(zaak_folder(request, ref), entry_name, filename)


@router.post("/zaken/{ref}/log/{entry_name}/bewerken", tags=["ui"])
async def log_edit_submit(
    request: Request,
    ref: str,
    entry_name: str,
    body: str = Form(""),
    direction: str = Form(""),
    action: str = Form(""),  # "send" = the Verstuur e-mail button
    documenten: list[UploadFile] = File(default=[]),
    verwijder: list[str] = Form([]),
) -> Response:
    """Change one log entry. A refused save comes back in the entry editor.

    An entry that never went out may still go, with the button that a new one has.
    """
    folder = zaak_folder(request, ref)
    by = get_by(request)
    entry = _entry_or_404(folder, entry_name)
    direction = direction or entry.direction
    docs, upload_error = await read_uploads([f for f in documenten if f.filename])
    if upload_error:
        return await log_handlers.edit_refused(request, folder, entry, upload_error)
    if action == "send" and direction != "UIT":
        return await log_handlers.edit_refused(request, folder, entry, log_handlers.ONLY_UIT)
    mentions = notices.check_mentions(folder, body)
    if mentions.error:
        return await log_handlers.edit_refused(request, folder, entry, mentions.error)
    if action == "send" and log_handlers.carries_message(entry.frontmatter):
        return await log_handlers.edit_refused(request, folder, entry, log_handlers.ALREADY_SENT)

    try:
        change = zaken.LogChange(
            name=entry_name,
            direction=zaken.parse_direction(direction),
            fields=await log_handlers.edited_fields(request, entry),
            body=body,
            add=docs,
            remove=verwijder,
        )
        if action == "send":
            change = await log_handlers.send_and_file_edit(folder, ref, change, by)
        else:
            await run_in_threadpool(zaken.change_entry, folder, change, by)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail="log-item niet gevonden") from e
    except (mail.MailError, ValueError) as e:
        return await log_handlers.edit_refused(request, folder, entry, e)

    label = change.fields.get("onderwerp") or entry_name
    link = str(request.url_for("zaak_view", zaak_id=ref))
    notice = notices.MentionNotice(ref=ref, onderwerp=label, text=body, link=link, by=by)
    not_told = notices.send_mentions(folder, notice, mentions)
    return RedirectResponse(log_mention.case_url(ref, not_told), status_code=303)
