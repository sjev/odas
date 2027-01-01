"""File a message this app sent, the way a received one is filed.

The proof of sending is the message itself. `mailin_store` keeps the bytes of
what came in; this keeps the bytes of what went out, under the same file name
and the same frontmatter keys, so one template draws both. The zaak log is the
sent folder of the zaak.

What a send proves is that the relay took the message. Whether it reached a
person is answered by a bounce, and a bounce is a message like any other.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from email.message import EmailMessage
from pathlib import Path

from odas import config, zaken
from odas.mail import mailin_store

log = logging.getLogger(__name__)


def message_fields(msg: EmailMessage) -> dict[str, str]:
    """The headers a filed message keeps, limited to what this data dir declares."""
    values = {
        "onderwerp": str(msg["Subject"] or ""),
        "aan": str(msg["To"] or ""),
        "cc": str(msg["Cc"] or ""),
        "message_id": str(msg["Message-ID"] or ""),
    }
    return zaken.declared(values, config.log_fields())


def proof(msg: EmailMessage) -> tuple[str, bytes]:
    """The bytes that went out, under the name a received message is filed with."""
    return (mailin_store.RAW_NAME, msg.as_bytes())


def file_sent(folder: Path, msg: EmailMessage, draft: zaken.LogDraft, by: str) -> Path:
    """File a draft that left as `msg`: its headers win, and `bericht.eml` is the proof."""
    fields = {**draft.fields, **message_fields(msg)}
    sent = replace(draft, fields=fields, files=[proof(msg), *draft.files])
    entry = zaken.file_entry(folder, sent, by, act=f"e-mail verstuurd ({sent.direction})")
    log.info(f"Mail filed: ref={folder.name!r} entry={entry.name!r} to={str(msg['To'] or '')!r}")
    return entry


def file_sent_edit(
    folder: Path, msg: EmailMessage, change: zaken.LogChange, by: str
) -> zaken.LogChange:
    """File an entry on disk that left as `msg`, as `file_sent` does. Returns what it now holds."""
    fields = {**change.fields, **message_fields(msg)}
    sent = replace(change, fields=fields, add=[proof(msg), *change.add])
    line = f"e-mail verstuurd ({sent.direction}): {fields.get('onderwerp', '')}"
    zaken.change_entry(folder, sent, by, audit_line=line)
    return sent
