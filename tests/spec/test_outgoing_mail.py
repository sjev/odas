"""Outgoing mail: what leaves ODAS for the relay, and what the case keeps of it."""

from __future__ import annotations

from conftest import TEAMLID

from spec.harness import Sandbox, page


def test_a_sent_log_entry_goes_out_and_the_case_keeps_it(sandbox: Sandbox) -> None:
    # given: an empty case, never worked on
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: a team member writes an outgoing message and presses send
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

    # then: the browser returns to the case, one mail leaves, the case keeps a copy
    assert r.status_code == 303
    assert r.headers["location"] == f"/zaken/{ref}"

    [mail] = sandbox.sent  # exactly one mail went out
    assert mail["To"] == "b@example.org"
    assert mail["Subject"] == "Uw hulpvraag"
    assert mail["Reply-To"] == f"{ref}@odas.veenwacht.example.nl"  # replies land in this case
    assert "We kijken ernaar." in mail.get_content()

    [entry] = sandbox.zaak(ref).log_entries  # the case had no entries before
    assert entry.name == "2026-05-20-A-UIT-uw-hulpvraag"  # A: the first entry of the day
    assert entry.frontmatter["aan"] == "b@example.org"
    assert entry.attachments == [f"log/{entry.name}/bericht.eml"]

    assert sandbox.new_audit(ref) == [(TEAMLID, "e-mail verstuurd (UIT): Uw hulpvraag")]

    assert sandbox.changed_files() == {  # nothing else on disk changed
        f"{folder}/index.md": "changed",  # the gewijzigd stamp
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}/index.md": "created",
        f"{folder}/log/{entry.name}/bericht.eml": "created",
    }


def test_the_send_check_knows_the_indiener_and_the_team_and_marks_any_other_address(
    sandbox: Sandbox,
) -> None:
    # given: a case whose indiener is jan.janssen@example.com
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    ref = "zk-00001"

    # when: a team member opens the case to write a message
    r = sandbox.client.get(f"/zaken/{ref}")

    # then: the send check gets only the indiener and the team; the browser marks any
    # other recipient red before anything goes out
    assert page(r)["log_known"] == f"jan.janssen@example.com,{TEAMLID}"
    assert sandbox.sent == []
    assert sandbox.changed_files() == {}


def test_save_stores_the_entry_with_its_recipient_and_sends_nothing(sandbox: Sandbox) -> None:
    # given: a case; a team member already mailed the indiener from another program
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: the team member records that mail and presses Opslaan
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "UIT",
            "entry_date": "2026-07-30",
            "onderwerp": "Ontvangstbevestiging",
            "body": "We hebben uw verzoek ontvangen.",
            "aan": "b@example.org",
        },
        follow_redirects=False,
    )

    # then: the case keeps the entry and its recipient, and no mail leaves
    assert r.status_code == 303
    assert sandbox.sent == []

    [entry] = sandbox.zaak(ref).log_entries
    assert entry.name == "2026-07-30-A-UIT-ontvangstbevestiging"
    assert entry.frontmatter["aan"] == "b@example.org"
    assert entry.attachments == []  # no .eml: nothing went out

    assert sandbox.new_audit(ref) == [(TEAMLID, "log-item aangemaakt (UIT): Ontvangstbevestiging")]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }


def test_a_note_cannot_be_sent_as_mail(sandbox: Sandbox) -> None:
    # given: an empty case
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    ref = "zk-48595"

    # when: a team member presses send on a LOG note with a recipient
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-05-20",
            "onderwerp": "Overleg",
            "body": "Kun jij dit oppakken?",
            "aan": "collega@example.org",
            "action": "send",
        },
        follow_redirects=False,
    )

    # then: nothing leaves and nothing is saved; the form says how to reach a colleague
    assert r.status_code == 422
    context: dict[str, object] = r.context  # type: ignore[attr-defined]
    assert context["log_error"] == (
        "Alleen een UIT-item gaat als e-mail weg. Noem een collega met @ in een notitie."
    )
    assert sandbox.sent == []
    assert sandbox.changed_files() == {}


def test_a_mail_with_a_bad_day_is_refused_and_does_not_leave(sandbox: Sandbox) -> None:
    # given: an empty case
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    ref = "zk-48595"

    # when: a team member presses send on a message with a day ODAS cannot read
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "UIT",
            "entry_date": "20-05-2026",
            "onderwerp": "Uw hulpvraag",
            "body": "We kijken ernaar.",
            "aan": "b@example.org",
            "action": "send",
        },
        follow_redirects=False,
    )

    # then: the form names the bad day, no mail leaves and nothing is saved
    assert r.status_code == 422
    context: dict[str, object] = r.context  # type: ignore[attr-defined]
    assert context["log_error"] == "Ongeldige datum: 20-05-2026. Gebruik JJJJ-MM-DD."
    assert sandbox.sent == []
    assert sandbox.changed_files() == {}


def test_a_sent_entry_keeps_the_fields_that_are_not_mail_headers(sandbox: Sandbox) -> None:
    # given: an empty case
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: a team member ticks Markdown and presses send
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "UIT",
            "entry_date": "2026-05-20",
            "onderwerp": "Uw hulpvraag",
            "body": "We kijken **ernaar**.",
            "aan": "b@example.org",
            "markdown": "ja",
            "action": "send",
        },
        follow_redirects=False,
    )

    # then: the mail leaves, and the entry keeps the tick beside the mail headers
    assert r.status_code == 303
    assert len(sandbox.sent) == 1

    [entry] = sandbox.zaak(ref).log_entries
    assert entry.frontmatter["markdown"] == "ja"
    assert entry.frontmatter["aan"] == "b@example.org"
    assert entry.frontmatter["message_id"] == sandbox.sent[0]["Message-ID"]

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}/index.md": "created",
        f"{folder}/log/{entry.name}/bericht.eml": "created",
    }
