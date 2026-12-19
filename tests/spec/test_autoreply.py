"""Autoreply: one answer per sender, per case, per day, and inside the intake confirmation."""

from __future__ import annotations

import json
from email.message import EmailMessage

from odas import mail
from spec.harness import Sandbox

ADDRESS = "zk-48595@odas.veenwacht.example.nl"
TEXT = "Wij reageren binnen vijf werkdagen."


def autoreply_on() -> None:
    """Switch the autoreply on, as the Admin page saves it."""
    mail.save(mail.Autoreply(aan=True, onderwerp="Ontvangen: {ref}", tekst=TEXT))


def message(subject: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = "b@example.org"
    msg["To"] = ADDRESS
    msg["Subject"] = subject
    msg["Message-ID"] = f"<{subject.lower()}@example.org>"
    msg.set_content("Zie bijlage.")
    return msg


def test_a_sender_gets_the_autoreply_once_per_case_per_day(sandbox: Sandbox) -> None:
    # given: the autoreply is on
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    autoreply_on()

    # when: the same person mails the case twice on one day
    sandbox.receive(message("Eerste"), ADDRESS)
    sandbox.receive(message("Tweede"), ADDRESS)

    # then: both mails are filed, and one autoreply went back
    assert [e.direction for e in sandbox.zaak("zk-48595").log_entries] == ["IN", "IN"]
    [reply] = sandbox.sent
    assert reply["To"] == "b@example.org"
    assert reply["Subject"] == "Ontvangen: zk-48595"
    assert reply["Reply-To"] == ADDRESS  # an answer to it lands on the case
    assert reply.get_content().strip() == TEXT

    assert ("systeem", "automatisch antwoord verstuurd naar b@example.org") in sandbox.new_audit(
        "zk-48595"
    )

    folder = "zaken/zk-48595-woo-schutterij"
    first, second = (e.name for e in sandbox.zaak("zk-48595").log_entries)
    assert sandbox.changed_files() == {
        ".app/autoreply.md": "created",  # the given
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{first}/index.md": "created",
        f"{folder}/log/{first}/bericht.eml": "created",
        f"{folder}/log/{second}/index.md": "created",
        f"{folder}/log/{second}/bericht.eml": "created",
    }


def test_an_indiener_through_the_form_gets_the_autoreply_inside_the_confirmation(
    sandbox: Sandbox,
) -> None:
    # given: the autoreply is on, and the help desk confirms each intake
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    autoreply_on()
    answers = {
        "titel": "Kap van de eikenlaan",
        "body": "De gemeente wil 40 eiken kappen.",
        "velden": {
            "contact_naam": "Bram",
            "contact_email": "bram@example.org",
            "mail_toestemming": "nee",
        },
    }

    # when: a visitor submits the public form
    r = sandbox.visitor().post(
        "/indienen", data={"zaak": json.dumps(answers), "website": "", "bedenktijd": "40"}
    )

    # then: one mail goes out: the confirmation, with the autoreply text in it
    assert r.status_code == 200
    [confirmation] = sandbox.sent
    assert confirmation["To"] == "bram@example.org"
    assert confirmation["Subject"] == f"Bevestiging van uw hulpvraag ({r.json()['ref']})"
    assert TEXT in confirmation.get_content()

    folder = f"zaken/{r.json()['ref']}-kap-van-de-eikenlaan"
    assert sandbox.changed_files() == {
        ".app/autoreply.md": "created",  # the given
        f"{folder}/index.md": "created",
        f"{folder}/audit.log": "created",
        f"{folder}/.access-token": "created",
        f"{folder}/log/2026-08-01-A-IN-indiening.md": "created",
    }
