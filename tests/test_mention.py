"""Parsing of `@First.Last` handles: what is a mention, and who it names."""

from __future__ import annotations

from odas.access import User
from odas.notices.mention import handles_in, resolve

VINCENT = User(
    first_name="Vincent", last_name="van Gogh", email="vincent@example.org", is_team=True
)
VINCENT2 = User(
    first_name="Vincent", last_name="van Gogh", email="vincent2@example.org", is_team=True
)


def test_handles_skip_addresses_and_drop_a_closing_full_stop() -> None:
    text = "Mail a@b.nl of @Vincent.van.Gogh. Dank, @Vincent.van.Gogh! (@Jean-Claude.Van.Damme)"
    assert handles_in(text) == ["Vincent.van.Gogh", "Jean-Claude.Van.Damme"]


def test_a_handle_matches_any_case_and_two_people_with_one_name_are_unclear() -> None:
    assert resolve(["vincent.VAN.gogh"], [VINCENT]) == ([VINCENT], [])
    assert resolve(["Vincent.van.Gogh", "Piet"], [VINCENT, VINCENT2]) == (
        [],
        ["Vincent.van.Gogh", "Piet"],
    )


def test_team_names_every_team_member_once_and_never_an_outsider() -> None:
    guest = User(first_name="Bruce", last_name="Willis", email="bruce@example.org", is_team=False)
    assert resolve(["team", "Vincent.van.Gogh"], [VINCENT, guest]) == ([VINCENT], [])
