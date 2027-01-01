"""Mentions on the pages: the hint list, and the warning about who was not told."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import Request

from odas import access, notices

FAILED_PARAM = "niet_gemeld"


def case_url(ref: str, not_told: list[str]) -> str:
    """The case page after a save. It warns about each person in `not_told`."""
    if not not_told:
        return f"/zaken/{ref}"
    return f"/zaken/{ref}?{FAILED_PARAM}={quote(', '.join(not_told))}"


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
        "handle": notices.TEAM,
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
