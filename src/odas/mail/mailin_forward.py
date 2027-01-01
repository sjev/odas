"""Read the letter out of a forwarded message.

A mail client wraps a forwarded letter in prose: a marker line, the headers of
the original, then the message. That wrapper is not correspondence, so what the
zaak files is the letter under it. An attached message needs no guessing; a
wrapper written in prose is read as far as it is readable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from email.message import EmailMessage

import dateparser

from odas import clock
from odas.mail import htmltext

FORWARD = re.compile(r"^\s*-*\s*(begin\s+)?(forwarded message|doorgestuurd bericht)", re.I)
QUOTE = re.compile(r"^\s*-+\s*(original message|oorspronkelijke? bericht)\s*-*\s*$", re.I)
# What each client calls a header, and the field of `Forward` it fills.
FIELDS = {
    "from": "van",
    "van": "van",
    "afzender": "van",
    "to": "aan",
    "aan": "aan",
    "ontvanger": "aan",
    "cc": "cc",
    "kopie": "cc",
    "sent": "sent",
    "verzonden": "sent",
    "date": "sent",
    "datum": "sent",
    "subject": "onderwerp",
    "onderwerp": "onderwerp",
}
HEADER = re.compile(rf"^\s*({'|'.join(FIELDS)})\s*:\s*(.*)$", re.I)
# A client can write `<woo@gemeente.example.nl mailto:woo@gemeente.example.nl?to=...>`, no address list at all.
ADDRESS = re.compile(r"(?<!mailto:)\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
FWD_PREFIX = re.compile(r"^\s*(fwd?|doorst|doorgestuurd)\s*:\s*", re.I)
# Mail here writes the day first. "12" and "gisteren" are no dates: a guess would file on a wrong day.
DATE_RULES = {
    "DATE_ORDER": "DMY",
    "REQUIRE_PARTS": ["day", "month", "year"],
    "PARSERS": ["absolute-time"],
}

# More text than a covering note above the marker means a message of its own.
NOTE_LINES = 15


@dataclass(frozen=True)
class Forward:
    """The letter a forward carries. An empty field is one the wrapper never gave."""

    van: str = ""
    aan: str = ""
    cc: str = ""
    onderwerp: str = ""
    sent: datetime | None = None  # the moment, when the wrapper states one
    message_id: str = ""
    note: str = ""
    body: str = ""
    attachments: list[tuple[str, bytes]] = field(default_factory=list)


def files_in(msg: EmailMessage) -> list[tuple[str, bytes]]:
    """Every attached part that has a name and bytes to write."""
    parts = ((p.get_filename(), p.get_payload(decode=True)) for p in msg.iter_attachments())
    return [(name, load) for name, load in parts if name and isinstance(load, bytes)]


def plain_subject(subject: str) -> str:
    """The subject of the letter, without the prefixes forwarding put in front."""
    while (stripped := FWD_PREFIX.sub("", subject, count=1)) != subject:
        subject = stripped
    return subject.strip()


def unwrap(msg: EmailMessage) -> Forward | None:
    """The letter this message forwards, or None when it forwards nothing."""
    return _attached(msg) or _inline(msg)


def _attached(msg: EmailMessage) -> Forward | None:
    """A message attached as a message: its own headers, so nothing is guessed."""
    for part in msg.walk():
        letter = part.get_payload(0) if part.get_content_type() == "message/rfc822" else None
        if not isinstance(letter, EmailMessage):
            continue
        body = letter.get_body(preferencelist=("plain", "html"))
        return Forward(
            note=_text(msg),  # what the forwarder typed
            van=_addresses(letter.get("From", "")).partition(",")[0],
            aan=_addresses(letter.get("To", "")),
            cc=_addresses(letter.get("Cc", "")),
            onderwerp=(letter["Subject"] or "").strip(),
            sent=moment(letter.get("Date", "")),
            message_id=(letter["Message-ID"] or "").strip(),
            body=htmltext.part_text(body.get_content(), body.get_content_type())
            if body is not None
            else "",
            attachments=files_in(letter),
        )
    return None


def _inline(msg: EmailMessage) -> Forward | None:
    """A wrapper typed into the text. Only the topmost one opens."""
    lines = _text(msg).splitlines()
    for i, line in enumerate(lines):
        above = "\n".join(lines[:i]).strip()
        if QUOTE.match(line):  # this marker heads a reply as often as a forward
            return _read(lines, i, "") if not above else None
        if FORWARD.match(line):
            return _read(lines, i, above) if i <= NOTE_LINES else None
    return None


def _text(msg: EmailMessage) -> str:
    """The text of the message itself. Some clients send HTML alone."""
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    return htmltext.part_text(part.get_content(), part.get_content_type()).strip()


def _read(lines: list[str], marker: int, note: str) -> Forward | None:
    """The header block under the marker, then everything below it."""
    i = marker + 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    values: dict[str, str] = {}
    key = ""
    while i < len(lines):
        if found := HEADER.match(lines[i]):
            key = FIELDS[found.group(1).lower()]
            values.setdefault(key, found.group(2))
        elif _continues(key, lines[i:], values):
            values[key] = f"{values[key].rstrip()} {lines[i].strip()}"
        else:
            break
        i += 1
    if not values.keys() & {"van", "onderwerp"}:
        return None  # a marker with no headers under it says nothing about a letter

    return Forward(
        van=_addresses(values.get("van", "")).partition(",")[0],
        aan=_addresses(values.get("aan", "")),
        cc=_addresses(values.get("cc", "")),
        onderwerp=values.get("onderwerp", "").strip(),
        sent=moment(values.get("sent", "")),
        note=note,
        body="\n".join(lines[i:]).strip(),
    )


def _continues(key: str, lines: list[str], values: dict[str, str]) -> bool:
    """Whether the first line belongs to the header above it: a client breaks a long one."""
    if key in {"van", "aan", "cc"}:
        return ADDRESS.search(lines[0]) is not None
    return key == "onderwerp" and _next_header(lines) in {"van", "aan", "sent"} - values.keys()


def _next_header(lines: list[str]) -> str:
    """The field of the first header before an empty line.

    A letter can start directly below its wrapper, with headings such as `Datum:`.
    So a caller must check that the wrapper still lacks this field.
    """
    for line in lines:
        if not line.strip():
            return ""
        if found := HEADER.match(line):
            return FIELDS[found.group(1).lower()]
    return ""


def _addresses(value: str) -> str:
    """Every address in one wrapper line, comma-joined and without repeats."""
    return ", ".join(dict.fromkeys(found.group(0).lower() for found in ADDRESS.finditer(value)))


def moment(value: str) -> datetime | None:
    """The moment a mail states, on the clock of the org. None when it states no full date."""
    try:
        at = dateparser.parse(value, languages=["nl", "en"], settings=DATE_RULES)
        return clock.local(at) if at else None
    except OverflowError:  # the last day of year 9999 in another zone; the mail must still file
        return None
