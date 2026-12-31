"""A log entry names a person with `@First.Last`, and that person gets it by mail.

The notice carries the text of the entry and a link. An answer belongs in the
zaak, where the team and the record see it, so the notice carries the noreply
name and Reply-To, not the writer's name: a system notice is no personal mail.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from odas import zaken
from odas.access import User, handle
from odas.mail import mail
from odas.mail.mail_transport import MailError

log = logging.getLogger(__name__)

# Names the whole team group. People reached only through `toegang` are not in it.
TEAM = "team"

# Not after a letter, digit or dot, so an address such as a@b.nl is no mention.
HANDLE = re.compile(r"(?<![\w.])@(\w[\w.'-]*)")


@dataclass
class Notice:
    """What the mentioned person reads: who wrote what, where."""

    ref: str
    onderwerp: str
    text: str
    author: str
    link: str


def handles_in(text: str) -> list[str]:
    """Each handle in the text once, in order. A full stop that ends a sentence is no part."""
    found: list[str] = []
    for match in HANDLE.finditer(text):
        name = match.group(1).rstrip(".'-")
        if name and name not in found:
            found.append(name)
    return found


def resolve(handles: list[str], people: list[User]) -> tuple[list[User], list[str]]:
    """The people behind the handles, each once, and the handles that name no one or more than one."""
    found: list[User] = []
    unclear: list[str] = []
    for h in handles:
        if h.lower() == TEAM:
            named = [u for u in people if u.is_team]
        else:
            named = [u for u in people if handle(u).lower() == h.lower()]
            if len(named) != 1:
                unclear.append(h)
                continue
        found.extend(u for u in named if u not in found)
    return found, unclear


def refusal(unclear: list[str]) -> str:
    """Why a save is refused: the names the list would have offered exactly."""
    names = ", ".join(f"@{h}" for h in unclear)
    return (
        f"Geen eenduidige naam: {names}. Kies een naam uit de lijst die verschijnt als je @ typt."
    )


def _body(n: Notice) -> str:
    return (
        f"{n.text.rstrip()}\n\n"
        "--\n"
        f"{n.author} noemt je in een logboek-item bij {n.ref}.\n"
        f"Open de zaak: {n.link}\n"
        "Dit is een automatisch bericht. Antwoord in ODAS en niet op deze e-mail.\n"
    )


def notify(folder: Path, n: Notice, people: list[User], by: str) -> list[str]:
    """Mail each person once. Returns the names of those whose notice did not go.

    The entry is already on disk. A notice that fails does not undo it: the audit
    line and the caller's warning say who was not told.
    """
    failed: list[str] = []
    subject = f"{mail.SUBJECT_TAG} {n.author} noemt je in {n.ref}: {n.onderwerp}"
    for u in people:
        naam = f"{u.first_name} {u.last_name}".strip()
        # The audit names the address: a name says who was meant, the address where it went.
        to = f"{naam} <{u.email}>" if naam else u.email
        try:
            mail.send([u.email], subject, _body(n), via="noreply")
        except MailError as e:
            log.warning(f"Mention notice failed: ref={n.ref!r} to={u.email!r} reason={e}")
            zaken.write(folder, f"melding niet verstuurd aan {to}: {n.onderwerp}", by=by)
            failed.append(naam)
            continue
        zaken.write(folder, f"melding verstuurd aan {to}: {n.onderwerp}", by=by)
    return failed
