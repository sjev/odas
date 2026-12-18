"""Outgoing mail: what leaves ODAS for the relay, and what the case keeps of it."""

from __future__ import annotations

from spec.harness import Sandbox

ME = "test@example.com"  # the team member that sandbox.client signs in as


def test_a_sent_log_entry_goes_out_and_the_case_keeps_it(sandbox: Sandbox) -> None:
    # given: an empty case, never worked on
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # action: write an outgoing message and press send
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "UIT",
            "entry_date": "2026-05-20",
            "onderwerp": "Uw hulpvraag",
            "body": "We kijken ernaar.",
            "aan": "b@example.org",
            "action": "send",
        },
        follow_redirects=False,
    )

    # validation
    assert r.status_code == 303

    [mail] = sandbox.sent  # exactly one mail went out
    assert mail["To"] == "b@example.org"
    assert mail["Subject"] == "Uw hulpvraag"
    assert mail["Reply-To"] == f"{ref}@odas.veenwacht.example.nl"
    assert "We kijken ernaar." in mail.get_content()

    [entry] = sandbox.zaak(ref).log_entries  # the case had no entries before
    assert entry.name == "2026-05-20-A-UIT-uw-hulpvraag"
    assert entry.frontmatter["aan"] == "b@example.org"
    assert entry.attachments == [f"log/{entry.name}/bericht.eml"]

    [event] = sandbox.new_audit(ref)
    assert (event.by, event.text) == (ME, "e-mail verstuurd (UIT): Uw hulpvraag")

    assert sandbox.changed_files() == {  # nothing else on disk changed
        f"{folder}/index.md": "changed",  # the gewijzigd stamp
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}/index.md": "created",
        f"{folder}/log/{entry.name}/bericht.eml": "created",
    }
