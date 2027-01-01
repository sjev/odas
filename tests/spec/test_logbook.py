"""The logbook: notes, sent and received items, each under the date it happened."""

from __future__ import annotations

import pytest
from conftest import TEAMLID

from spec.harness import Sandbox


def test_a_note_with_an_earlier_date_and_a_file_is_stored_under_that_date(
    sandbox: Sandbox,
) -> None:
    # given: a case; today is 14 August
    sandbox.datadir("solo", now="2026-08-14 09:00")
    ref = "zk-48426"
    folder = "zaken/zk-48426-zienswijze-ontwerpbesluit-veehouderij-grubbenvorst"

    # when: a team member records a phone call of 20 July, with its notes as a file
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-07-20",
            "onderwerp": "Gesprek met de gemeente",
            "body": "Gemeente wacht op de geurberekening.",
        },
        files={"documenten": ("verslag.txt", b"Aantekeningen van het gesprek.")},
        follow_redirects=False,
    )

    # then: the entry carries the date of the call and holds the file
    assert r.status_code == 303
    entry = next(e for e in sandbox.zaak(ref).log_entries if e.datum == "2026-07-20")
    assert entry.name == "2026-07-20-A-LOG-gesprek-met-de-gemeente"
    assert entry.frontmatter["onderwerp"] == "Gesprek met de gemeente"
    assert entry.attachments == [f"log/{entry.name}/verslag.txt"]

    assert sandbox.new_audit(ref) == [
        (TEAMLID, "log-item aangemaakt (LOG): Gesprek met de gemeente")
    ]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}/index.md": "created",
        f"{folder}/log/{entry.name}/verslag.txt": "created",
    }


def test_editing_an_entry_changes_its_text_and_direction(sandbox: Sandbox) -> None:
    # given: a note of 4 August
    sandbox.datadir("solo", now="2026-08-14 09:00")
    ref = "zk-48426"
    folder = "zaken/zk-48426-zienswijze-ontwerpbesluit-veehouderij-grubbenvorst"
    name = "2026-08-04-A-LOG-geurberekening-nalopen"

    # when: a team member makes it an outgoing item with new text
    r = sandbox.client.post(
        f"/zaken/{ref}/log/{name}/bewerken",
        data={
            "direction": "UIT",
            "onderwerp": "Geurberekening nalopen",
            "body": "Vraag over de emissiefactor naar de gemeente gestuurd.",
        },
        follow_redirects=False,
    )

    # then: the entry is renamed for its new direction and holds the new text
    assert r.status_code == 303
    [entry] = [e for e in sandbox.zaak(ref).log_entries if e.datum == "2026-08-04"]
    assert entry.name == "2026-08-04-A-UIT-geurberekening-nalopen"
    assert entry.direction == "UIT"
    assert entry.body.strip() == "Vraag over de emissiefactor naar de gemeente gestuurd."

    assert sandbox.new_audit(ref) == [(TEAMLID, "log-item bewerkt (UIT): Geurberekening nalopen")]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{name}.md": "removed",
        f"{folder}/log/{entry.name}.md": "created",
    }


@pytest.mark.parametrize("subject", ["=", "<<", "2026-02-30", "no", "1.10", "a\x07b"])
def test_an_entry_keeps_its_subject_as_typed_and_the_case_stays_readable(
    sandbox: Sandbox, subject: str
) -> None:
    # given: a case
    sandbox.datadir("solo", now="2026-08-14 09:00")
    ref = "zk-48426"
    folder = "zaken/zk-48426-zienswijze-ontwerpbesluit-veehouderij-grubbenvorst"

    # when: a team member types a subject that means something else in YAML
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-08-14",
            "onderwerp": subject,
            "body": "Notitie.",
        },
        follow_redirects=False,
    )

    # then: the entry holds that exact text, and the case page opens
    assert r.status_code == 303
    [entry] = [e for e in sandbox.zaak(ref).log_entries if e.datum == "2026-08-14"]
    assert entry.frontmatter["onderwerp"] == subject
    assert sandbox.client.get(f"/zaken/{ref}").status_code == 200

    assert sandbox.new_audit(ref) == [(TEAMLID, f"log-item aangemaakt (LOG): {subject}")]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }
