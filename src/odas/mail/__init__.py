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
from odas.mail.mail_sent import file_sent, file_sent_edit
from odas.mail.mail_source import readable
from odas.mail.mail_transport import destination
from odas.mail.mailin_server import run
from odas.mail.mailin_store import RAW_NAME
from odas.mail.quotes import cut_at, strip_quote

__all__ = [
    "INTAKE_BEVESTIGING",
    "RAW_NAME",
    "Autoreply",
    "FromAddress",
    "MailError",
    "cut_at",
    "destination",
    "file_sent",
    "file_sent_edit",
    "load",
    "parse_addresses",
    "readable",
    "run",
    "sample_values",
    "save",
    "send",
    "send_template",
    "strip_quote",
]
