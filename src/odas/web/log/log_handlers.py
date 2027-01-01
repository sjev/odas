"""Log-entry CRUD: the flow behind the routes in `routes_log`.

The routes hold the URLs, the auth and the two flows, make and edit; this holds the
send and the entry editor.

An entry may also go out as mail. That is one act: the message leaves first,
and only a message the relay took is filed. The zaak address is the Reply-To,
so the answer comes back into this same log.
"""

from __future__ import annotations

from email.message import EmailMessage
from pathlib import Path

from fastapi import Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from odas import access, config, mail, textfile, zaken
from odas.config import mailin_address
from odas.web.core import forms
from odas.web.core.forms import log_values
from odas.web.core.templating import templates
from odas.web.log import log_reply

TEMPLATE = "log_bewerken.html"

# A note reaches a colleague through a mention, so it never leaves as mail and an
# answer to it never comes back as one.
ONLY_UIT = "Alleen een UIT-item gaat als e-mail weg. Noem een collega met @ in een notitie."
ALREADY_SENT = "Dit bericht is al verstuurd."


def carries_message(frontmatter: dict[str, str]) -> bool:
    """A `message_id` means `bericht.eml` is filed beside the entry."""
    return bool(frontmatter.get("message_id"))


def locked_keys(frontmatter: dict[str, str]) -> list[str]:
    """The recipients of an entry that carries the message itself.

    The message is on the wire, so the editor reads those headers out, and a save
    cannot move them.
    """
    return list(forms.MAIL_KEYS) if carries_message(frontmatter) else []


def log_edit_context(folder: Path, ref: str, entry_name: str, raw: str) -> dict[str, object]:
    """Context for the log-entry editor form."""
    entry = zaken.find_entry(folder, entry_name)
    fm, body, _ = textfile.parse_or_raw(raw)
    return {
        "ref": ref,
        "base_url": f"/zaken/{ref}",
        "entry_name": entry_name.removesuffix(".md"),  # canonical identity in every emitted URL
        "fm": fm,
        "body": body,
        "attachments": [p.split("/")[-1] for p in entry.attachments] if entry else [],
        "can_attach": True,  # a flat entry is promoted to a folder on its first attachment
        "direction": entry.direction if entry else "",
        "locked": locked_keys(fm),
        "known": log_reply.known_addresses(zaken.load(folder)),
        "error": None,
    }


def kept_attachments(folder: Path, change: zaken.LogChange) -> list[tuple[str, bytes]]:
    """The files an entry still holds after this change, as bytes, so a send can carry them.

    `bericht.eml` is proof of an earlier message, never a document of this one.
    """
    entry = zaken.find_entry(folder, change.name)
    if entry is None:
        raise FileNotFoundError(change.name)
    dropped = {Path(name).name for name in change.remove} | {mail.RAW_NAME}
    kept = [folder / rel for rel in entry.attachments if Path(rel).name not in dropped]
    return [(path.name, path.read_bytes()) for path in kept]


async def send_entry(
    ref: str,
    entry: zaken.LogDraft | zaken.LogChange,
    files: list[tuple[str, bytes]],
    by: str,
) -> EmailMessage:
    """Put a typed entry on the wire. Raises `mail.MailError`, in words a person reads.

    `files` is every document of the entry: what the entry holds is what the
    recipient gets. The relay runs in a worker thread: a relay that does not
    answer must hold this one request and no other.
    """
    to = mail.parse_addresses(entry.fields.get("aan", ""))
    cc = mail.parse_addresses(entry.fields.get("cc", ""))
    if not to and not cc:
        raise mail.MailError("Vul bij Aan of Cc een adres in, of kies Opslaan.")
    try:
        return await run_in_threadpool(
            mail.send,
            to,
            entry.fields.get("onderwerp") or ref,
            entry.body,
            files,
            reply_to=mailin_address(ref),
            cc=cc,
            from_name=access.display_name(by),
        )
    except mail.MailError as e:
        raise mail.MailError(f"Versturen is niet gelukt: {e} De tekst staat er nog.") from e


async def send_and_file(folder: Path, ref: str, draft: zaken.LogDraft, by: str) -> Path:
    """Mail a typed entry, then file the message itself, so the log holds its bytes.

    The wire first: an entry that claims it went out when it did not is the one
    state a person cannot recover from.
    """
    draft.check()  # a mail that left cannot be refused any more
    msg = await send_entry(ref, draft, draft.files, by)
    return await run_in_threadpool(mail.file_sent, folder, msg, draft, by)


async def send_and_file_edit(
    folder: Path, ref: str, change: zaken.LogChange, by: str
) -> zaken.LogChange:
    """Mail an entry that was only saved before, then file the message with it.

    The wire first, as in `send_and_file`. Returns what the entry now holds.
    """
    change.check()  # a mail that left cannot be refused any more
    files = [*kept_attachments(folder, change), *change.add]
    msg = await send_entry(ref, change, files, by)
    return await run_in_threadpool(mail.file_sent_edit, folder, msg, change, by)


async def edited_fields(request: Request, entry: zaken.LogEntry) -> dict[str, str]:
    """The fields of an entry after this edit: what is on disk, with the typed ones over it.

    Keys read off a received message are not on the form, so an edit of the text
    never drops them. The stamp says that a person changed the entry.
    """
    locked = locked_keys(entry.frontmatter)
    typed = {k: v for k, v in (await log_values(request)).items() if k not in locked}
    return {**entry.frontmatter, **typed, "gewijzigd": config.stamp()}


async def edit_refused(
    request: Request, folder: Path, entry: zaken.LogEntry, error: str | Exception
) -> Response:
    """The entry editor again, with the error, and the fields and the text the person typed."""
    form = await request.form()
    fields = await edited_fields(request, entry)
    raw = zaken.dump(fields, str(form.get("body", "")), config.log_fields())
    ref = request.path_params["ref"]
    context = log_edit_context(folder, ref, entry.name, raw)
    context["error"] = str(error)
    context["mail_error"] = str(error) if isinstance(error, mail.MailError) else ""
    return templates.TemplateResponse(
        request=request, name=TEMPLATE, context=context, status_code=422
    )
