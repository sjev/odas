"""The entry editor: what it shows, what it may change, and a save it refuses."""

from __future__ import annotations

from pathlib import Path

from fastapi import Request
from fastapi.responses import Response

from odas import config, mail, textfile, zaken
from odas.web.core import forms
from odas.web.core.templating import templates
from odas.web.log import log_reply

TEMPLATE = "log_bewerken.html"


def carries_message(frontmatter: dict[str, str]) -> bool:
    """A `message_id` means `bericht.eml` is filed beside the entry."""
    return bool(frontmatter.get("message_id"))


def _locked_keys(frontmatter: dict[str, str]) -> list[str]:
    """The recipients of an entry that carries the message itself.

    The message is on the wire, so the editor reads those headers out, and a save
    cannot move them.
    """
    return list(forms.MAIL_KEYS) if carries_message(frontmatter) else []


def page_context(folder: Path, ref: str, entry_name: str, raw: str) -> dict[str, object]:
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
        "locked": _locked_keys(fm),
        "known": log_reply.known_addresses(zaken.load(folder)),
        "error": None,
    }


async def edited_fields(request: Request, entry: zaken.LogEntry) -> dict[str, str]:
    """The fields of an entry after this edit: what is on disk, with the typed ones over it.

    Keys read off a received message are not on the form, so an edit of the text
    never drops them. The stamp says that a person changed the entry.
    """
    locked = _locked_keys(entry.frontmatter)
    typed = {k: v for k, v in (await forms.log_values(request)).items() if k not in locked}
    return {**entry.frontmatter, **typed, "gewijzigd": config.stamp()}


async def refused(
    request: Request, folder: Path, entry: zaken.LogEntry, error: str | Exception
) -> Response:
    """The entry editor again, with the error, and the fields and the text the person typed."""
    form = await request.form()
    fields = await edited_fields(request, entry)
    raw = zaken.dump(fields, str(form.get("body", "")), config.log_fields())
    ref = request.path_params["ref"]
    context = page_context(folder, ref, entry.name, raw)
    context["error"] = str(error)
    context["mail_error"] = str(error) if isinstance(error, mail.MailError) else ""
    return templates.TemplateResponse(
        request=request, name=TEMPLATE, context=context, status_code=422
    )
