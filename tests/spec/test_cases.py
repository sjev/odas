"""Create and find a case: a title is enough, the list puts the last change on top, a flag marks work."""

from __future__ import annotations

from datetime import date

import pytest
from conftest import TEAMLID

from odas.zaken.zaak import FollowUp
from spec.harness import Sandbox, listed


def test_a_new_case_needs_only_a_title_and_gets_a_ref_with_its_type_prefix(
    sandbox: Sandbox,
) -> None:
    # given: the help desk, whose first type is `hulpvraag` with prefix `zk`
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member presses Nieuw and types only a title
    r = sandbox.client.post("/zaken", data={"titel": "Kap van de linde"}, follow_redirects=False)

    # then: the browser opens the new case, which carries the title and a `zk-` ref
    assert r.status_code == 303
    ref = r.headers["location"].removeprefix("/zaken/")
    assert ref.startswith("zk-")

    zaak = sandbox.zaak(ref)
    assert zaak.titel == "Kap van de linde"
    assert zaak.soort == "hulpvraag"
    assert zaak.frontmatter["status"] == "nieuw"

    assert sandbox.new_audit(ref) == [(TEAMLID, "zaak aangemaakt")]

    folder = f"zaken/{ref}-kap-van-de-linde"
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "created",
        f"{folder}/audit.log": "created",
        f"{folder}/.access-token": "created",  # the token link of the indiener
    }


def test_the_case_list_shows_the_most_recently_changed_case_first(sandbox: Sandbox) -> None:
    # given: zk-67234 is the help-desk case changed longest ago
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-67234"
    assert listed(sandbox.client.get("/zaken"))[-1].ref == ref

    # when: a team member adds a note to it, then opens the case list
    sandbox.client.post(
        f"/zaken/{ref}/log",
        data={"direction": "LOG", "entry_date": "2026-08-01", "onderwerp": "Gebeld", "body": "-"},
    )
    r = sandbox.client.get("/zaken")

    # then: that case is now on top
    assert [z.ref for z in listed(r)] == [
        "zk-67234",
        "zk-48595",
        "zk-42817",
        "zk-00001",
        "zk-93810",
    ]

    folder = "zaken/zk-67234-advies-additionaliteitsvereiste-gelderland"
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",  # the gewijzigd stamp
        f"{folder}/audit.log": "changed",
        f"{folder}/log/2026-08-01-A-LOG-gebeld.md": "created",
    }


def _receive(sandbox: Sandbox, ref: str) -> None:
    """A team member files a received message on the case."""
    sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "IN",
            "entry_date": "2026-08-01",
            "onderwerp": "Vraag",
            "body": "Hoe staat het?",
        },
    )


def _pick(sandbox: Sandbox, ref: str, datum: str) -> None:
    """A team member saves the flag dialog; an empty date is the button that clears it."""
    r = sandbox.client.post(f"/zaken/{ref}/flag", data={"datum": datum}, follow_redirects=False)
    assert r.status_code == 303


def test_an_in_entry_flags_the_case_for_the_next_day(sandbox: Sandbox) -> None:
    # given: a case without a flag
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"
    assert sandbox.zaak(ref).follow_up is None

    # when: a message comes in
    _receive(sandbox, ref)

    # then: the case waits for the team from tomorrow
    zaak = sandbox.zaak(ref)
    assert zaak.follow_up == FollowUp(due=date(2026, 8, 2), passed=False)
    [entry] = zaak.log_entries
    assert entry.direction == "IN"

    assert sandbox.new_audit(ref) == [
        (TEAMLID, "Opvolgen gewijzigd: — → 2026-08-02"),
        (TEAMLID, "log-item aangemaakt (IN): Vraag"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",  # no files, so no folder
    }


def test_an_in_entry_sets_the_flag_with_the_days_of_its_case_type(sandbox: Sandbox) -> None:
    # given: an overleg, whose type declares `days: 3`
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "ov-29772"
    assert sandbox.zaak(ref).follow_up is None

    # when: a message comes in
    _receive(sandbox, ref)

    # then: the flag falls due three days from now
    assert sandbox.zaak(ref).follow_up == FollowUp(due=date(2026, 8, 4), passed=False)


def test_a_person_picks_a_date_for_the_flag_changes_it_and_clears_it(sandbox: Sandbox) -> None:
    # given: a case without a flag
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: a team member picks a date, picks another, then clears the flag
    _pick(sandbox, ref, "2026-08-14")
    picked = sandbox.zaak(ref).follow_up
    _pick(sandbox, ref, "2026-08-10")
    changed = sandbox.zaak(ref).follow_up
    _pick(sandbox, ref, "")
    cleared = sandbox.zaak(ref).follow_up

    # then: the case held each date in turn, and the trail tells all three steps
    assert picked == FollowUp(due=date(2026, 8, 14), passed=False)
    assert changed == FollowUp(due=date(2026, 8, 10), passed=False)
    assert cleared is None

    assert sandbox.new_audit(ref) == [
        (TEAMLID, "Opvolgen gewijzigd: — → 2026-08-14"),
        (TEAMLID, "Opvolgen gewijzigd: 2026-08-14 → 2026-08-10"),
        (TEAMLID, "Opvolgen gewijzigd: 2026-08-10 → —"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
    }


@pytest.mark.parametrize(
    ("now", "passed"), [("2026-06-23 23:59", False), ("2026-06-24 00:00", True)]
)
def test_a_flag_is_upcoming_the_day_before_its_date_and_passed_on_the_date(
    sandbox: Sandbox, now: str, passed: bool
) -> None:
    # given: a case with a flag for 2026-06-24
    sandbox.datadir("veenwacht", now=now)

    # when: a team member opens the case list
    r = sandbox.client.get("/zaken")

    # then: the flag calls for action from the first minute of that day
    [row] = [z for z in listed(r) if z.ref == "zk-00001"]
    assert row.follow_up == FollowUp(due=date(2026, 6, 24), passed=passed)

    assert sandbox.changed_files() == {}  # reading changes nothing


@pytest.mark.parametrize(
    ("standing", "after"),
    [("2026-08-20", date(2026, 8, 2)), ("2026-07-15", date(2026, 7, 15))],
)
def test_an_in_entry_moves_a_later_date_forward_and_leaves_an_earlier_date_alone(
    sandbox: Sandbox, standing: str, after: date
) -> None:
    # given: a case that a team member flagged for a date
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"
    _pick(sandbox, ref, standing)

    # when: a message comes in
    _receive(sandbox, ref)

    # then: the flag holds the earlier of that date and tomorrow
    follow_up = sandbox.zaak(ref).follow_up
    assert follow_up is not None
    assert follow_up.due == after


def test_a_click_on_the_opvolgen_header_puts_the_earliest_date_first(sandbox: Sandbox) -> None:
    # given: the help desk, with four flagged cases and one without a flag
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member orders the list on the flag, then turns the order round
    up = listed(sandbox.client.get("/zaken?sort=flag"))
    down = listed(sandbox.client.get("/zaken?sort=-flag"))

    # then: the dates run up, then down, and the case without a flag is last both times
    assert [z.ref for z in up] == ["zk-93810", "zk-67234", "zk-42817", "zk-00001", "zk-48595"]
    assert [z.ref for z in down] == ["zk-00001", "zk-42817", "zk-67234", "zk-93810", "zk-48595"]
