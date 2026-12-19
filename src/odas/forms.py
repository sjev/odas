"""Which fields a form shows, and what a submit holds: field values and uploads."""

from __future__ import annotations

from fastapi import Request
from starlette.datastructures import UploadFile  # the base class: accepts both flavours

from odas.appconfig import log_fields
from odas.fields import Field

_MAX_FILES = 150
_MAX_FILE_BYTES = 150 * 1024 * 1024


def log_form_fields() -> dict[str, Field]:
    """The log fields a person may type. The rest is read off a received message."""
    return {k: f for k, f in log_fields().items() if "team" in f.editable}


MAIL_KEYS = ("aan", "cc")


def log_mail_fields() -> dict[str, Field]:
    """The recipients, when this data dir lets a person type them. Empty = no sending."""
    return {k: f for k, f in log_form_fields().items() if k in MAIL_KEYS}


Section = tuple[str, list[tuple[str, Field]]]


def form_sections(
    fields: dict[str, Field],
    role: str,
    skip: list[str] | None = None,
    locked: list[str] | None = None,
) -> tuple[list[tuple[str, Field]], list[Section]]:
    """(facts, sections) for a form: what the role may not edit, then what it may.

    Editable fields that share a `group` stand together, at the place the group
    first appears in the declaration. A field without one is a section of its own.
    `locked` names fields this one page may not edit, whatever the declaration says.
    """
    facts, sections = [], []
    by_group: dict[str, Section] = {}
    for key, f in fields.items():
        if key in (skip or []):
            continue
        if role not in f.editable or key in (locked or []):
            facts.append((key, f))
        elif not f.group:
            sections.append(("", [(key, f)]))
        elif f.group in by_group:
            by_group[f.group][1].append((key, f))
        else:
            by_group[f.group] = (f.group, [(key, f)])
            sections.append(by_group[f.group])
    return facts, sections


async def log_values(request: Request) -> dict[str, str]:
    """The submitted log-entry fields, taken from what `fields.log` declares.

    Iterate the declared keys, never the submitted ones: an injected key is never
    read. A key the data dir marks `editable: []` is read off a received message,
    so it is not the form's to set and does not appear here at all.
    """
    form = await request.form()
    declared = log_fields().items()
    return {k: str(form.get(k, "")).strip() for k, f in declared if "team" in f.editable}


async def read_uploads(files: list[UploadFile]) -> tuple[list[tuple[str, bytes]], str | None]:
    """Read uploaded files into (name, bytes) pairs; second item is a Dutch error or None."""
    if len(files) > _MAX_FILES:
        return [], f"Maximaal {_MAX_FILES} bestanden."
    docs: list[tuple[str, bytes]] = []
    error: str | None = None
    for f in files:
        content = await f.read()
        if len(content) > _MAX_FILE_BYTES:
            error = f"'{f.filename}' is te groot (max 150 MB)."
        docs.append((f.filename or "", content))
    return docs, error
