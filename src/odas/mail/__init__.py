"""Public API of odas.mail. Other packages import only these names."""

from odas.mail.autoreply import Autoreply, load, save
from odas.mail.coordinators import coordinator_warning, load_coordinators, save_coordinators
from odas.mail.digest import collect_digests, digest_text, send_digest, site_url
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
from odas.mail.mail_transport import destination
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
    "collect_digests",
    "coordinator_warning",
    "cut_at",
    "destination",
    "digest_text",
    "file_sent",
    "handles_in",
    "load",
    "load_coordinators",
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
    "save_coordinators",
    "send",
    "send_digest",
    "send_template",
    "site_url",
    "strip_quote",
]
