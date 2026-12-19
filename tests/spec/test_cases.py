"""Create and find a case: a title is enough, the list puts the last change on top, a flag marks work."""

from __future__ import annotations

from conftest import TEAMLID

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


def test_an_in_entry_flags_the_case_and_the_checkbox_clears_the_flag(sandbox: Sandbox) -> None:
    # given: a case without a flag gets a received message
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"
    assert not sandbox.zaak(ref).flagged
    sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "IN",
            "entry_date": "2026-08-01",
            "onderwerp": "Vraag",
            "body": "Hoe staat het?",
        },
    )
    assert sandbox.zaak(ref).flagged

    # when: a team member unticks Opvolgen on the case page
    r = sandbox.client.post(f"/zaken/{ref}/flag", data={}, follow_redirects=False)

    # then: the flag is gone and the entry stays
    assert r.status_code == 303
    zaak = sandbox.zaak(ref)
    assert not zaak.flagged
    [entry] = zaak.log_entries
    assert entry.direction == "IN"

    assert sandbox.new_audit(ref) == [
        (TEAMLID, "Opvolgen gewijzigd: — → ja"),
        (TEAMLID, "log-item aangemaakt (IN): Vraag"),
        (TEAMLID, "Opvolgen gewijzigd: ja → —"),
    ]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",  # no files, so no folder
    }
