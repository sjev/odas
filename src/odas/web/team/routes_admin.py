"""The Admin page: a test mail, the autoreply, back-ups, and the audit and log tails. Team only."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from odas import access, mail, zaken
from odas.config import Config, get_config
from odas.web.core.templating import templates
from odas.web.core.web_helpers import require_admin
from odas.web.log import log_mention

router = APIRouter()

TAIL_LINES = 200
EVENT_LIMIT = 500  # how far the audit log reaches; a page size, not organisation behaviour


def _tail(name: str) -> str:
    path = Config().log_file(name)
    if not path.exists():
        return ""
    lines = path.read_text(encoding="utf8", errors="replace").splitlines()
    return "\n".join(lines[-TAIL_LINES:])


@router.get("/admin", tags=["ui"])
async def admin_page(
    request: Request, sent: str = "", bewaard: str = "", coordinatoren: str = ""
) -> Response:
    require_admin(request)
    coordinator_warning = await run_in_threadpool(mail.coordinator_warning)  # asks pocket-id
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={
            "template_names": list(get_config().smtp.templates),
            "sender": get_config().smtp.sender,
            "noreply": get_config().smtp.noreply,  # "" hides the address choice
            "sent": sent,  # "" before a test mail, "ok" after one, else the reason it stayed
            "autoreply": mail.load(),
            "mail_goes_out": bool(get_config().smtp.host),  # no host means no mail at all
            "intake_confirmed": mail.INTAKE_BEVESTIGING in get_config().smtp.templates,
            "bewaard": bewaard,  # "" before a save, "ok" after one, else the reason it was refused
            "digest_settings": mail.load_digest_settings(),
            "coordinator_warning": coordinator_warning,
            "digest_saved": coordinatoren,  # the same three states as `bewaard`
            "events": zaken.recent(EVENT_LIMIT),
            "app_log": _tail("app"),
            "mail_log": _tail("mail"),
            "security_log": "\n".join(access.read_security_log().splitlines()[-TAIL_LINES:]),
            "backups": zaken.list_backups(),
            "backup_running": zaken.RUNNING.locked(),
        },
    )


@router.post("/admin/testmail", tags=["ui"])
async def send_testmail(
    request: Request,
    template: str = Form(),
    to: str = Form(),
    via: mail.FromAddress = Form("sender"),
) -> RedirectResponse:
    require_admin(request)
    try:
        msg = await run_in_threadpool(
            mail.send_template, template, [to.strip()], values=mail.sample_values(), via=via
        )
        sent = "ok" if msg is not None else f"Het sjabloon {template} is niet aangegeven."
    except mail.MailError as e:
        sent = str(e)
    return RedirectResponse(f"/admin?sent={quote(sent)}", status_code=303)


@router.post("/admin/autoreply", tags=["ui"])
async def save_autoreply(
    request: Request,
    onderwerp: str = Form(""),
    tekst: str = Form(""),
    aan: str | None = Form(None),
) -> RedirectResponse:
    require_admin(request)
    # A browser sends a textarea with CRLF line ends; the file holds plain LF.
    reply = mail.Autoreply(aan=aan is not None, onderwerp=onderwerp, tekst=tekst.replace("\r", ""))
    try:
        mail.save(reply)
        bewaard = "ok"
    except ValueError as e:
        bewaard = str(e)
    return RedirectResponse(f"/admin?bewaard={quote(bewaard)}", status_code=303)


@router.get("/admin/teamleden", tags=["ui"])
async def team_members(request: Request) -> Response:
    """Who can be coordinator: the hint list behind `@`."""
    require_admin(request)
    return JSONResponse(await run_in_threadpool(log_mention.people_list, set()))


@router.post("/admin/herinneringen", tags=["ui"])
async def save_digest_settings(
    request: Request, coordinatoren: str = Form(""), behandelaars: str | None = Form(None)
) -> RedirectResponse:
    require_admin(request)
    # A browser sends nothing for an empty checkbox.
    settings = mail.DigestSettings(
        behandelaars=behandelaars is not None, coordinators=coordinatoren
    )
    try:
        await run_in_threadpool(mail.save_digest_settings, settings)
        saved = "ok"
    except ValueError as e:
        saved = str(e)
    return RedirectResponse(f"/admin?coordinatoren={quote(saved)}", status_code=303)


@router.post("/admin/backup", tags=["ui"])
async def make_backup(request: Request, tasks: BackgroundTasks) -> RedirectResponse:
    require_admin(request)
    if zaken.start():  # a sync task runs in a worker thread, after the redirect is sent
        tasks.add_task(zaken.run)
    return RedirectResponse("/admin", status_code=303)


@router.get("/admin/backups/{name}", tags=["ui"])
async def download_backup(request: Request, name: str) -> Response:
    require_admin(request)
    path = zaken.find_backup(name)
    if path is None:
        raise HTTPException(status_code=404, detail="back-up niet gevonden")
    access.record(request, "backup_downloaded", detail=name)
    return FileResponse(path, media_type="application/zip", filename=name)


@router.post("/admin/backups/{name}/verwijderen", tags=["ui"])
async def delete_backup(request: Request, name: str) -> RedirectResponse:
    require_admin(request)
    path = zaken.find_backup(name)
    if path is None:
        raise HTTPException(status_code=404, detail="back-up niet gevonden")
    zaken.delete(path)
    access.record(request, "backup_deleted", detail=name)
    return RedirectResponse("/admin", status_code=303)
