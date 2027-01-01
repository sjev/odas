"""Who gets the daily digest: the coordinators, and each `behandelaar` when the team turns it on.

`.app/digest.md` holds both: `behandelaars` in the frontmatter, and the handles of
the coordinators on one line as the body, `@Uma.Thurman @John.Travolta`. It is read
on each use, so a change takes effect without a restart. A person can leave the team
after the save, so each use checks the handles again. A coordinator must be in the
team, because their mail shows every case.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import yaml

from odas import access, zaken
from odas.config import Config
from odas.notices.mention import handles_in, refusal, resolve
from odas.zaken import write_text_atomic

log = logging.getLogger(__name__)

NO_DIRECTORY = "De gebruikerslijst is niet bereikbaar, dus ODAS kan de namen niet controleren."


@dataclass
class DigestSettings:
    behandelaars: bool  # each `behandelaar` gets a mail with their own cases
    coordinators: str  # handles; each gets a mail with every case


def load_digest_settings() -> DigestSettings:
    """The settings as the file holds them. A missing or unreadable file mails nobody."""
    target = Config().digest_file
    if not target.is_file():
        return DigestSettings(behandelaars=False, coordinators="")
    try:
        fm, body = zaken.parse(target.read_text(encoding="utf8"))
    except yaml.YAMLError as e:
        log.warning(f"Digest settings unreadable, nobody gets a digest: {e}")
        return DigestSettings(behandelaars=False, coordinators="")
    return DigestSettings(behandelaars=fm.get("behandelaars") == "True", coordinators=body)


def save_digest_settings(settings: DigestSettings) -> None:
    """Write the file. Raises `ValueError` when a word names no one, or not one person, in the team."""
    text = settings.coordinators
    # A name typed without its `@` would else vanish from the list in silence.
    loose = [word for word in text.replace(",", " ").split() if not handles_in(word)]
    if loose:
        raise ValueError(f"Geen naam met @: {', '.join(loose)}. Typ @ en kies uit de lijst.")
    handles = handles_in(text)
    if handles:
        team = access.mentionable(set())
        if team is None:
            raise ValueError(NO_DIRECTORY)
        _, unclear = resolve(handles, team)
        if unclear:
            raise ValueError(refusal(unclear))
    line = " ".join(f"@{h}" for h in handles)
    content = zaken.frontmatter({"behandelaars": settings.behandelaars}, line)
    write_text_atomic(Config().digest_file, content)


def coordinator_warning() -> str:
    """Which saved coordinators get no mail, for the Admin page; "" when all is well."""
    handles = handles_in(load_digest_settings().coordinators)
    if not handles:
        return ""
    team = access.mentionable(set())
    if team is None:
        return NO_DIRECTORY
    _, unclear = resolve(handles, team)
    if not unclear:
        return ""
    names = ", ".join(f"@{h}" for h in unclear)
    return f"Krijgt geen e-mail: {names}. De naam hoort niet bij precies één teamlid."
