"""The case page: the summary and fields a person edits, and the deadline the list counts down."""

from __future__ import annotations

import pytest
from conftest import TEAMLID

from spec.harness import Sandbox, listed


def test_editing_the_summary_and_a_field_writes_the_case_and_one_audit_line(
    sandbox: Sandbox,
) -> None:
    # given: a new case
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"
    shown = dict(sandbox.zaak(ref).frontmatter)  # what the editor fills in

    # when: a team member sets the status and writes a summary, then saves
    form = {**shown, "status": "in_behandeling", "body": "Woo-verzoek ingediend op 25 juli."}
    r = sandbox.client.post(f"/zaken/{ref}/bewerken", data=form, follow_redirects=False)

    # then: the browser returns to the case, which holds both changes
    assert r.status_code == 303
    assert r.headers["location"] == f"/zaken/{ref}"

    zaak = sandbox.zaak(ref)
    assert zaak.frontmatter["status"] == "in_behandeling"
    assert zaak.body.strip() == "Woo-verzoek ingediend op 25 juli."

    assert sandbox.new_audit(ref) == [(TEAMLID, "index bewerkt (Status: nieuw → in_behandeling)")]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
    }


def test_the_case_editor_refuses_a_deadline_on_a_day_that_does_not_exist(
    sandbox: Sandbox,
) -> None:
    # given: a new case
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"
    shown = dict(sandbox.zaak(ref).frontmatter)  # what the editor fills in

    # when: a team member types 30 February as the deadline, then saves
    form = {**shown, "termijn_datum": "2026-02-30", "body": "Woo-verzoek ingediend op 25 juli."}
    r = sandbox.client.post(f"/zaken/{ref}/bewerken", data=form, follow_redirects=False)

    # then: the editor comes back with the typed day, and the case stays as it was
    assert r.status_code == 422
    assert 'name="termijn_datum" value="2026-02-30"' in r.text

    assert sandbox.new_audit(ref) == []
    assert sandbox.changed_files() == {}


@pytest.mark.xfail(strict=True, reason="B2")
def test_the_case_list_shows_the_days_left_until_the_deadline(sandbox: Sandbox) -> None:
    # given: a case whose deadline is 2026-08-28
    sandbox.datadir("solo", now="2026-08-14 09:00")
    ref = "zk-48426"

    # when: a team member opens the case list
    r = sandbox.client.get("/zaken")

    # then: the row for the case counts 14 days to the deadline
    [row] = [z for z in listed(r) if z.ref == ref]
    assert row.termijn is not None
    assert row.termijn.due == "2026-08-28"
    assert row.termijn.days == 14

    assert sandbox.changed_files() == {}  # reading changes nothing
