"""Access: the team sees every case; a person outside it sees only the cases that name them."""

from __future__ import annotations

from conftest import GRANTEE, TEAMLID

from spec.harness import Sandbox, listed


def test_a_person_in_toegang_edits_that_case_and_sees_no_other(sandbox: Sandbox) -> None:
    # given: zk-00001 names a person outside the team in its toegang
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-00001"
    folder = "zaken/zk-00001-mestverwerking-grubbenvorst"
    shown = dict(sandbox.zaak(ref).frontmatter)
    guest = sandbox.browser(GRANTEE)

    # when: that person sets the status and saves
    r = guest.post(
        f"/zaken/{ref}/bewerken", data={**shown, "status": "wacht"}, follow_redirects=False
    )

    # then: the edit is stored in their name, and their list holds this case alone
    assert r.status_code == 303
    assert sandbox.zaak(ref).frontmatter["status"] == "wacht"
    assert sandbox.new_audit(ref) == [(GRANTEE, "index bewerkt (Status: in_behandeling → wacht)")]

    assert [z.ref for z in listed(guest.get("/zaken"))] == [ref]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
    }


def test_removing_the_address_from_toegang_revokes_the_access(sandbox: Sandbox) -> None:
    # given: zk-00001 names a person outside the team in its toegang
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-00001"
    folder = "zaken/zk-00001-mestverwerking-grubbenvorst"
    shown = dict(sandbox.zaak(ref).frontmatter)
    del shown["toegang"]  # the access dialog posts no box for a removed address

    # when: a team member removes the address and saves
    r = sandbox.client.post(f"/zaken/{ref}/bewerken", data=shown, follow_redirects=False)

    # then: the case no longer exists for that person
    assert r.status_code == 303
    assert sandbox.zaak(ref).toegang == set()
    assert sandbox.new_audit(ref) == [(TEAMLID, f"index bewerkt (Toegang: {GRANTEE} → —)")]

    assert sandbox.browser(GRANTEE).get(f"/zaken/{ref}").status_code == 404

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
    }
