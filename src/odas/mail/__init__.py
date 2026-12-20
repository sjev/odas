"""Public API of odas.mail. Other packages import only these names."""

from odas.mail.autoreply import Autoreply, load, save
from odas.mail.mail import (
    INTAKE_BEVESTIGING,
    FromAddress,
    MailError,
    parse_addresses,
    sample_values,
    send,
    send_template,
)
from odas.mail.mail_sent import audit_sent, file_sent, message_fields, proof
from odas.mail.mail_source import readable
from odas.mail.mailin_server import run
from odas.mail.mailin_store import RAW_NAME
from odas.mail.mention import TEAM, Notice, handles_in, notify, refusal, resolve
from odas.mail.quotes import cut_at, strip_quote

__all__ = [
    "INTAKE_BEVESTIGING",
    "RAW_NAME",
    "TEAM",
    "Autoreply",
    "FromAddress",
    "MailError",
    "Notice",
    "audit_sent",
    "cut_at",
    "file_sent",
    "handles_in",
    "load",
    "message_fields",
    "notify",
    "parse_addresses",
    "proof",
    "readable",
    "refusal",
    "resolve",
    "run",
    "sample_values",
    "save",
    "send",
    "send_template",
    "strip_quote",
]
