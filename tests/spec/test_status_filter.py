"""Filter on status: the case list counts each status, and a badge hides its cases.

A click on a badge works in the browser and never reaches the server. These specs
fix what the server hands it; `tests/js/status_filter.test.cjs` covers the click.
"""

from __future__ import annotations

from urllib.parse import urlencode

from httpx2 import Response

from odas.config import Option
from spec.harness import Sandbox, listed, page


def badges(r: Response) -> list[tuple[str, int]]:
    """(label, count) per status badge above the table."""
    counts = page(r)["status_counts"]
    assert isinstance(counts, list)
    found = []
    for option, count in counts:
        assert isinstance(option, Option)
        found.append((option.label, count))
    return found


def test_the_case_list_counts_the_cases_of_each_status_in_the_declared_order(
    sandbox: Sandbox,
) -> None:
    # given: five help-desk cases, none of which has status `wacht`
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member opens the case list
    r = sandbox.client.get("/zaken")

    # then: each declared status has a badge, and the list still holds every case
    assert badges(r) == [("Nieuw", 1), ("In behandeling", 3), ("Wacht", 0), ("Afgerond", 1)]
    assert len(listed(r)) == 5
    assert sandbox.changed_files() == {}


def test_the_status_counts_follow_the_open_tab(sandbox: Sandbox) -> None:
    # given: one case of type `overleg`, with status `nieuw`
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member opens that tab
    r = sandbox.client.get("/zaken?soort=overleg")

    # then: the badges count that tab alone
    assert badges(r) == [("Nieuw", 1), ("In behandeling", 0), ("Wacht", 0), ("Afgerond", 0)]
    assert sandbox.changed_files() == {}


def test_the_status_counts_follow_the_search(sandbox: Sandbox) -> None:
    # given: zk-93810 is the one case about the euromast, and it is `afgerond`
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member searches for it
    r = sandbox.client.get("/zaken?" + urlencode({"q": "euromast"}))

    # then: the badge counts the hit, also for a person who turned Afgerond off
    assert badges(r) == [("Nieuw", 0), ("In behandeling", 0), ("Wacht", 0), ("Afgerond", 1)]
    assert [z.ref for z in listed(r)] == ["zk-93810"]
    assert sandbox.changed_files() == {}


def test_a_case_type_without_a_status_gets_no_badges(sandbox: Sandbox) -> None:
    # given: a `dossier` declares no status
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member opens the dossiers
    r = sandbox.client.get("/zaken?soort=dossier")

    # then: the list holds the dossiers, without badges
    assert len(listed(r)) == 2
    assert badges(r) == []
    assert sandbox.changed_files() == {}
