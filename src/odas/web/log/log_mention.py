"""Mentions on a log save: check the names before the write, tell the people after.

Every direction mentions: a colleague may be asked to act on a letter as much
as on a note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from fastapi import Request

from odas import access, mail, zaken

FAILED_PARAM = "niet_gemeld"


@dataclass
class Mentions:
    """The outcome of the check: who to tell, and what stops or spoils the save."""

    people: list[access.User] = field(default_factory=list)
    unchecked: list[str] = field(default_factory=list)  # the directory did not answer
    error: str = ""


def check(folder: Path, body: str) -> Mentions:
    """The people named in this save. A save of an edit tells them all again."""
    new = mail.handles_in(body)
    if not new:
        return Mentions()
    people = access.mentionable(zaken.load(folder).toegang)
    if people is None:
        return Mentions(unchecked=[f"@{h}" for h in new])
    found, unclear = mail.resolve(new, people)
    if unclear:
        return Mentions(error=mail.refusal(unclear))
    return Mentions(people=found)


def tell(
    request: Request, folder: Path, ref: str, m: Mentions, onderwerp: str, body: str, by: str
) -> str:
    """Send the notices. Returns where the browser goes: the zaak, with who was not told."""
    notice = mail.Notice(
        ref=ref,
        onderwerp=onderwerp,
        text=body,
        author=access.display_name(by),
        link=str(request.url_for("zaak_view", zaak_id=ref)),
    )
    failed = [*m.unchecked, *mail.notify(folder, notice, m.people, by)]
    if not failed:
        return f"/zaken/{ref}"
    return f"/zaken/{ref}?{FAILED_PARAM}={quote(', '.join(failed))}"


def failed_message(request: Request) -> str:
    """The warning for an entry that was saved while someone was not told."""
    names = request.query_params.get(FAILED_PARAM, "")
    return (
        f"Geen melding verstuurd aan: {names}. Het logboek-item is wel opgeslagen." if names else ""
    )


def people_list(toegang: set[str]) -> list[dict[str, str | bool]]:
    """The hint list a person picks from after typing `@`: the team, then the people in `toegang`."""
    people = access.mentionable(toegang) or []
    team: dict[str, str | bool] = {
        "handle": mail.TEAM,
        "naam": "Het hele team",
        "email": "",
        "team": False,
    }
    return [team] + [
        {
            "handle": access.handle(u),
            "naam": f"{u.first_name} {u.last_name}".strip(),
            "email": u.email,  # the confirm step shows where each mail goes
            "team": u.is_team,  # the confirm step spells out who `@team` reaches
        }
        for u in people
    ]
