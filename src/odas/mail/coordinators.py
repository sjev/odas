"""The intake coordinators: the team members whose daily digest shows every case.

`.app/digest.md` holds their handles on one line, `@Uma.Thurman @John.Travolta`.
It is read on each use, so a change takes effect without a restart. A person can
leave the team after the save, so each use checks the handles again.
"""

from __future__ import annotations

from odas import access
from odas.config import Config
from odas.mail.mention import handles_in, refusal, resolve
from odas.zaken import write_text_atomic

NO_DIRECTORY = "De gebruikerslijst is niet bereikbaar, dus ODAS kan de namen niet controleren."


def load_coordinators() -> str:
    """The handles as the file holds them. A missing file names nobody."""
    target = Config().coordinators_file
    return target.read_text(encoding="utf8").strip() if target.is_file() else ""


def save_coordinators(text: str) -> None:
    """Write the file. Raises `ValueError` when a word names no one, or not one person, in the team."""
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
    write_text_atomic(Config().coordinators_file, f"{line}\n")


def coordinator_warning() -> str:
    """Which saved coordinators get no mail, for the Admin page; "" when all is well."""
    handles = handles_in(load_coordinators())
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
