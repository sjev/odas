"""The public form and the token link: how an indiener opens a case and follows it."""

from __future__ import annotations

import json

import pytest
import yaml
from conftest import write_config

from odas.mail import MailError
from spec.harness import Sandbox, page

EXAMPLE_PDF = "zaken/zk-00001-mestverwerking-grubbenvorst/log/2026-02-10-A-IN-hulpvraag/ecologisch-onderzoek.pdf"


def test_the_public_form_creates_a_case_files_the_documents_and_mails_a_token_link(
    sandbox: Sandbox,
) -> None:
    # given: the help desk with its public form
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    pdf = (sandbox.root / EXAMPLE_PDF).read_bytes()
    answers = {
        "titel": "Kap van de eikenlaan",
        "body": "De gemeente wil 40 eiken kappen.",
        "velden": {
            "contact_naam": "Bram de Vries",
            "contact_email": "bram@example.org",
            "mail_toestemming": "nee",
        },
    }

    # when: a visitor fills in the form, adds a file and submits, as the form's script does
    r = sandbox.visitor().post(
        "/indienen",
        data={"zaak": json.dumps(answers), "website": "", "bedenktijd": "40"},
        files={"documenten": ("besluit.pdf", pdf)},
    )

    # then: a case exists with the answers, one entry holds the file, and the link is mailed
    assert r.status_code == 200, r.text
    done = r.json()
    ref = done["ref"]
    assert done["melding"] == ""  # the confirmation went out

    zaak = sandbox.zaak(ref)
    assert zaak.titel == "Kap van de eikenlaan"
    assert zaak.frontmatter["contact_email"] == "bram@example.org"
    [entry] = zaak.log_entries
    assert entry.direction == "IN"
    assert entry.attachments == [f"log/{entry.name}/besluit.pdf"]

    [mail] = sandbox.sent
    assert mail["To"] == "bram@example.org"
    assert done["inzien_url"] == f"http://testserver/inzien-{zaak.token}"
    assert done["inzien_url"] in mail.get_content()

    assert entry.name == "2026-08-01-A-IN-indiening"
    assert "Bevestiging verstuurd naar bram@example.org." in entry.body  # the team sees it went out

    assert sandbox.new_audit(ref) == [
        ("indiener", "zaak aangemaakt"),
        ("indiener", "Opvolgen gewijzigd: — → 2026-08-02"),
        ("systeem", "bevestiging verstuurd naar bram@example.org"),
    ]

    folder = f"zaken/{ref}-kap-van-de-eikenlaan"
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "created",
        f"{folder}/audit.log": "created",
        f"{folder}/.access-token": "created",
        f"{folder}/log/{entry.name}/index.md": "created",
        f"{folder}/log/{entry.name}/besluit.pdf": "created",
        f"{folder}/log/{entry.name}/besluit.pdf.tekst.md": "created",
    }


def _refuse(*args: object) -> None:
    raise MailError("relay.example.nl nam het bericht niet aan.")


def test_a_confirmation_that_did_not_leave_is_noted_on_the_entry_and_in_the_trail(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given: the help desk, and a mail relay that refuses each message
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    monkeypatch.setattr("odas.mail.mail_transport._to_folder", _refuse)
    answers = {
        "titel": "Kap van de eikenlaan",
        "body": "De gemeente wil 40 eiken kappen.",
        "velden": {
            "contact_naam": "Bram de Vries",
            "contact_email": "bram@example.org",
            "mail_toestemming": "nee",
        },
    }

    # when: a visitor submits the form
    r = sandbox.visitor().post(
        "/indienen", data={"zaak": json.dumps(answers), "website": "", "bedenktijd": "40"}
    )

    # then: the case stands, and the team reads the reason; the visitor reads only that no mail left
    assert r.status_code == 200, r.text
    done = r.json()
    assert done["melding"].startswith("Er ging geen bevestiging per e-mail uit.")
    assert "relay.example.nl" not in done["melding"]
    assert sandbox.sent == []

    ref = done["ref"]
    [entry] = sandbox.zaak(ref).log_entries
    reason = "relay.example.nl nam het bericht niet aan"
    assert entry.body.endswith(f"Bevestiging niet verstuurd naar bram@example.org: {reason}.")
    assert entry.edited == ""  # no person changed the words

    assert sandbox.new_audit(ref) == [
        ("indiener", "zaak aangemaakt"),
        ("indiener", "Opvolgen gewijzigd: — → 2026-08-02"),
        ("systeem", f"bevestiging niet verstuurd naar bram@example.org: {reason}"),
    ]

    folder = f"zaken/{ref}-kap-van-de-eikenlaan"
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "created",
        f"{folder}/audit.log": "created",
        f"{folder}/.access-token": "created",
        f"{folder}/log/{entry.name}.md": "created",
    }


def test_a_reaction_through_the_token_link_lands_as_in_and_flags_the_case(sandbox: Sandbox) -> None:
    # given: an unflagged case and its token link
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"
    zaak = sandbox.zaak(ref)
    assert zaak.follow_up is None

    # when: the indiener sends a reaction on the token page
    r = sandbox.visitor().post(
        f"/inzien-{zaak.token}",
        data={
            "naam": "Bram de Vries",
            "onderwerp": "Aanvulling",
            "bericht": "Het besluit is gepubliceerd.",
        },
        follow_redirects=False,
    )

    # then: the case holds it as IN and is flagged; no mail goes to the team
    assert r.status_code == 303
    zaak = sandbox.zaak(ref)
    [entry] = zaak.log_entries
    assert entry.name == "2026-08-01-A-IN-aanvulling"
    assert entry.body.strip() == "Het besluit is gepubliceerd."
    assert zaak.follow_up is not None
    assert sandbox.sent == []

    assert sandbox.new_audit(ref) == [
        ("Bram de Vries", "Opvolgen gewijzigd: — → 2026-08-02"),
        ("Bram de Vries", "reactie ontvangen: Aanvulling"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }


def test_a_reaction_is_filed_when_the_log_requires_a_field_that_the_visitor_does_not_see(
    sandbox: Sandbox,
) -> None:
    # given: a data dir whose log entries require a field of the organisation itself
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    config = yaml.safe_load((sandbox.root / ".app" / "config.yaml").read_text(encoding="utf8"))
    config["fields"]["log"]["kenmerk"] = {"type": "str", "required": True}
    write_config(sandbox.root, config)
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: the indiener reacts
    r = sandbox.visitor().post(
        f"/inzien-{sandbox.zaak(ref).token}",
        data={"naam": "Bram de Vries", "onderwerp": "Aanvulling", "bericht": "Zie het besluit."},
        follow_redirects=False,
    )

    # then: the case holds the reaction, and the team can fill the field later
    assert r.status_code == 303
    [entry] = sandbox.zaak(ref).log_entries
    assert entry.name == "2026-08-01-A-IN-aanvulling"
    assert entry.frontmatter["kenmerk"] == ""

    assert sandbox.new_audit(ref) == [
        ("Bram de Vries", "Opvolgen gewijzigd: — → 2026-08-02"),
        ("Bram de Vries", "reactie ontvangen: Aanvulling"),
    ]
    assert sandbox.changed_files() == {
        ".app/config.yaml": "changed",
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }


def test_the_token_page_shows_only_public_fields_and_no_documents(sandbox: Sandbox) -> None:
    # given: a case with documents, internal fields and a toegang grant
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    zaak = sandbox.zaak("zk-00001")

    # when: the indiener opens the token link
    r = sandbox.visitor().get(f"/inzien-{zaak.token}")

    # then: the page shows public values only, and Documenten is empty
    # (the field filter is in the template, so this reads the page itself)
    assert r.status_code == 200
    assert "jan.janssen@example.com" in r.text  # contact_email is public
    assert zaak.frontmatter["actie"] not in r.text  # "Actie Veenwacht" is internal
    assert "f.wielinga@example.org" not in r.text  # in toegang and an internal note
    assert page(r)["documenten"] == []
    assert sandbox.changed_files() == {}
