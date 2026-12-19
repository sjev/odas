"""The holiday autoreply: one message the team sets, sent back to whoever writes in.

The file `.app/autoreply.md` holds it whole: `aan` and `onderwerp` in the
frontmatter, the text as the body. It is read on each use, so a change takes
effect without a restart.

Another autoresponder may answer the autoreply, and so on. The case's audit trail
breaks that loop: a sender gets at most one autoreply per case per day.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import yaml

from odas import audit, clock, folder_store, mail, schema, zaak
from odas.appconfig import mailin_address
from odas.config import Config
from odas.folder_store import write_text_atomic

log = logging.getLogger(__name__)

# The text sees only what every case has. An intake confirmation fills more.
_PLACEHOLDERS = {"ref": "zk-00000", "zaak_adres": "zk-00000@voorbeeld.nl"}


@dataclass
class Autoreply:
    aan: bool
    onderwerp: str
    tekst: str


def load() -> Autoreply:
    """The autoreply as the file holds it. A missing or unreadable file is off.

    The mail daemon calls this while it files a message, so a hand-edited file
    must never stop the filing.
    """
    target = Config().autoreply_file
    if not target.is_file():
        return Autoreply(aan=False, onderwerp="", tekst="")
    try:
        fm, body = schema.parse(target.read_text(encoding="utf8"))
    except yaml.YAMLError as e:
        log.warning(f"Autoreply file unreadable, read as off: {e}")
        return Autoreply(aan=False, onderwerp="", tekst="")
    return Autoreply(aan=fm.get("aan") == "True", onderwerp=fm.get("onderwerp", ""), tekst=body)


def save(reply: Autoreply) -> None:
    """Write the file. Raises `ValueError` when the words ask for an unknown placeholder."""
    _check_placeholders(reply.onderwerp)
    _check_placeholders(reply.tekst)
    text = schema.frontmatter({"aan": reply.aan, "onderwerp": reply.onderwerp}, reply.tekst)
    write_text_atomic(Config().autoreply_file, text)


def _check_placeholders(text: str) -> None:
    try:
        text.format_map(_PLACEHOLDERS)
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(
            f"De tekst vraagt om {e}. Gebruik alleen {{ref}} en {{zaak_adres}}, "
            "en schrijf een losse accolade dubbel: {{ of }}."
        ) from e


def answer(folder: Path, to: str) -> None:
    """Send the autoreply to `to`, for a mail filed on the case in `folder`.

    A failed send is a warning in the mail log only: the incoming mail is filed
    either way, and the sender loses nothing they had before.
    """
    reply = load()
    if not reply.aan:
        return
    line = f"automatisch antwoord verstuurd naar {to}"
    if _sent_today(folder, line):
        return
    ref = folder_store.ref_from_folder(folder)
    address = mailin_address(ref)
    filled = {"ref": ref, "zaak_adres": address}
    try:
        subject = reply.onderwerp.format_map(filled)
        body = reply.tekst.format_map(filled)
        mail.send([to], subject, body, reply_to=address, auto_reply=True)
    except (KeyError, IndexError, ValueError, mail.MailError) as e:
        log.warning(f"Autoreply not sent: ref={ref!r} to={to!r} error={e}")
        return
    audit.write(folder, line, by="systeem")


def _sent_today(folder: Path, line: str) -> bool:
    """True when the audit trail already holds this line by `systeem` today."""
    trail = folder / zaak.AUDIT_FILE
    if not trail.is_file():
        return False
    today = f"{clock.now():%Y-%m-%d}"
    for raw in trail.read_text(encoding="utf8").splitlines():
        match = audit.LINE.match(raw)
        if match is None:
            continue
        at, by, text = match.groups()
        if at.startswith(today) and by == "systeem" and text == line:
            return True
    return False
