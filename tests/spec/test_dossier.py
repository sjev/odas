"""Bundle cases: a dossier links other cases and leaves them as they are."""

from __future__ import annotations

from conftest import TEAMLID

from spec.harness import Sandbox


def test_linking_a_case_to_a_dossier_leaves_the_case_unchanged(sandbox: Sandbox) -> None:
    # given: a dossier of three cases, and a fourth case outside it
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    folder = "zaken/ds-4886-gedempte-sloten"

    # when: a team member picks the case in the dossier's Zaken field
    r = sandbox.client.post(
        "/zaken/ds-4886/relatie/zaken", data={"ref": "zk-67234"}, follow_redirects=False
    )

    # then: the dossier lists the case; only the dossier's own files changed
    assert r.status_code == 303
    assert sandbox.zaak("ds-4886").frontmatter["zaken"] == "zk-93810, zk-00001, zk-42817, zk-67234"
    assert sandbox.new_audit("ds-4886") == [
        (
            TEAMLID,
            "Zaken gewijzigd: zk-93810, zk-00001, zk-42817 → zk-93810, zk-00001, zk-42817, zk-67234",
        )
    ]
    assert sandbox.new_audit("zk-67234") == []

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
    }
