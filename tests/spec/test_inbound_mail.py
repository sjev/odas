"""Mail to the case address: replies, forwards and copies that file themselves in the logbook."""

from __future__ import annotations

from email import message_from_string
from email.message import EmailMessage
from email.policy import default

import pytest
from conftest import TEAMLID

from spec.harness import Sandbox

REF = "zk-48595"
FOLDER = "zaken/zk-48595-woo-schutterij"
ADDRESS = "zk-48595@odas.veenwacht.example.nl"


def mail(sender: str, subject: str, body: str, **headers: str) -> EmailMessage:
    """One plain message; `headers` adds To, Cc, In-Reply-To and the like."""
    msg = EmailMessage()
    msg["From"] = sender
    msg["Subject"] = subject
    msg["Date"] = "Sat, 01 Aug 2026 09:30:00 +0200"
    msg["Message-ID"] = f"<{subject.lower().replace(' ', '-')}@example.org>"
    for name, value in headers.items():
        msg[name.replace("_", "-")] = value
    msg.set_content(body)
    return msg


@pytest.mark.xfail(strict=True, reason="B3")
def test_a_reply_to_a_sent_message_lands_as_in_without_the_quote_and_flags_the_case(
    sandbox: Sandbox,
) -> None:
    # given: the team mailed the indiener from the case
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    sandbox.client.post(
        f"/zaken/{REF}/log",
        data={
            "direction": "UIT",
            "entry_date": "2026-07-31",
            "onderwerp": "Uw hulpvraag",
            "body": "We kijken ernaar.",
            "aan": "b@example.org",
            "action": "send",
        },
    )
    [sent] = sandbox.sent
    assert sandbox.zaak(REF).follow_up is None

    # when: the indiener answers, quoting that message
    reply = mail(
        "b@example.org",
        "Re: Uw hulpvraag",
        "Beste Veenwacht,\n\nDank, ik wacht af.\n\nGroet,\nBram\n\n"
        f"Op vr 31 jul 2026 om 10:00 schreef Veenwacht <{ADDRESS}>:\n"  # as Gmail writes it in Dutch
        "> We kijken ernaar.\n",
        To=ADDRESS,
        In_Reply_To=sent["Message-ID"],
    )
    assert sandbox.receive(reply, ADDRESS) == f"250 2.0.0 Vastgelegd op {REF}"

    # then: the answer is an IN entry with only the new text, and the case is flagged
    zaak = sandbox.zaak(REF)
    [entry] = [e for e in zaak.log_entries if e.direction == "IN"]
    assert entry.name == "2026-08-01-A-IN-re-uw-hulpvraag"
    assert entry.frontmatter["van"] == "b@example.org"
    assert zaak.follow_up is not None

    assert sandbox.new_audit(REF) == [
        (TEAMLID, "e-mail verstuurd (UIT): Uw hulpvraag"),
        ("b@example.org", "Opvolgen gewijzigd: — → 2026-08-02"),
        ("b@example.org", "e-mail vastgelegd (IN): Re: Uw hulpvraag"),
    ]

    sent_entry = "2026-07-31-A-UIT-uw-hulpvraag"
    assert sandbox.changed_files() == {
        f"{FOLDER}/index.md": "changed",
        f"{FOLDER}/audit.log": "changed",
        f"{FOLDER}/log/{sent_entry}/index.md": "created",
        f"{FOLDER}/log/{sent_entry}/bericht.eml": "created",
        f"{FOLDER}/log/{entry.name}/index.md": "created",
        f"{FOLDER}/log/{entry.name}/bericht.eml": "created",  # the whole reply, quote included
    }

    assert entry.body.strip() == (
        "Beste Veenwacht,\n\nDank, ik wacht af.\n\nGroet,\nBram\n\n*[eerder bericht weggelaten]*"
    )


def test_a_team_forward_keeps_the_original_sender_date_and_subject_and_the_remark(
    sandbox: Sandbox,
) -> None:
    # given: a case; the municipality mailed a team member on 30 July
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    forward = mail(
        TEAMLID,
        "Fwd: Besluit op uw Woo-verzoek",
        "Graag bewaren bij de zaak.\n\n"
        "---------- Forwarded message ---------\n"
        "From: Gemeente Schutterij <woo@schutterij.example.nl>\n"
        "Date: Thu, 30 Jul 2026 at 14:02\n"
        "Subject: Besluit op uw Woo-verzoek\n"
        f"To: <{TEAMLID}>\n\n"
        "Hierbij het besluit.\n",
        To=ADDRESS,
    )

    # when: the team member forwards it to the case address with a remark
    assert sandbox.receive(forward, ADDRESS) == f"250 2.0.0 Vastgelegd op {REF}"

    # then: the entry is the municipality's letter of 30 July, the remark above it
    [entry] = sandbox.zaak(REF).log_entries
    assert entry.name == "2026-07-30-A-IN-besluit-op-uw-woo-verzoek"
    assert entry.frontmatter["onderwerp"] == "Besluit op uw Woo-verzoek"
    assert entry.frontmatter["van"] == "woo@schutterij.example.nl"
    assert entry.body.strip() == "Graag bewaren bij de zaak.\n\nHierbij het besluit."

    assert sandbox.new_audit(REF) == [
        (TEAMLID, "Opvolgen gewijzigd: — → 2026-08-02"),
        (TEAMLID, "e-mail vastgelegd (IN): Besluit op uw Woo-verzoek"),
    ]
    assert sandbox.changed_files() == {
        f"{FOLDER}/index.md": "changed",
        f"{FOLDER}/audit.log": "changed",
        f"{FOLDER}/log/{entry.name}/index.md": "created",
        f"{FOLDER}/log/{entry.name}/bericht.eml": "created",
    }


@pytest.mark.parametrize(
    "written",
    [
        "30/07/2026 14:02 CEST",
        "7/30/2026 2:02 PM CEST",
        "2026-07-30T12:02:00+0000",
        "donderdag 30 juli 2026 14:02",
    ],
)
def test_a_team_forward_keeps_the_original_date_and_time_in_any_common_format(
    sandbox: Sandbox, written: str
) -> None:
    # given: a case; a letter of 30 July, its date as one mail client writes it
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    forward = mail(
        TEAMLID,
        "Fwd: Besluit op uw Woo-verzoek",
        "---------- Original Message ----------\n"
        "From: Gemeente Schutterij <woo@schutterij.example.nl>\n"
        f"To: <{TEAMLID}>\n"
        f"Date: {written}\n"
        "Subject: Besluit op uw Woo-verzoek\n\n"
        "Hierbij het besluit.\n",
        To=ADDRESS,
    )

    # when: a team member forwards it to the case address
    assert sandbox.receive(forward, ADDRESS) == f"250 2.0.0 Vastgelegd op {REF}"

    # then: the entry has the day and the time of the letter
    [entry] = sandbox.zaak(REF).log_entries
    assert entry.name == "2026-07-30-A-IN-besluit-op-uw-woo-verzoek"
    assert entry.time == "14:02"

    assert sandbox.new_audit(REF) == [
        (TEAMLID, "Opvolgen gewijzigd: — → 2026-08-02"),
        (TEAMLID, "e-mail vastgelegd (IN): Besluit op uw Woo-verzoek"),
    ]
    assert sandbox.changed_files() == {
        f"{FOLDER}/index.md": "changed",
        f"{FOLDER}/audit.log": "changed",
        f"{FOLDER}/log/{entry.name}/index.md": "created",
        f"{FOLDER}/log/{entry.name}/bericht.eml": "created",
    }


def test_a_team_forward_keeps_the_original_headers_when_the_subject_continues_on_a_second_line(
    sandbox: Sandbox,
) -> None:
    # given: a case; a letter of 30 July with a long subject, forwarded as Roundcube writes it
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    forward = mail(
        TEAMLID,
        "Fwd: Besluit op uw Woo-verzoek over de kap van oude bomen in het park",
        "-------- Oorspronkelijke bericht --------\n"
        "Onderwerp: Besluit op uw Woo-verzoek over de kap van oude bomen in \n"
        "het park\n"
        "Datum: 2026-07-30 14:02\n"
        "Afzender: Gemeente Schutterij <woo@schutterij.example.nl>\n"
        f"Ontvanger: {TEAMLID}\n\n"
        "Hierbij het besluit.\n",
        To=ADDRESS,
    )

    # when: a team member forwards it to the case address
    assert sandbox.receive(forward, ADDRESS) == f"250 2.0.0 Vastgelegd op {REF}"

    # then: the entry has the day, the time, the sender and the full subject of the letter
    [entry] = sandbox.zaak(REF).log_entries
    subject = "Besluit op uw Woo-verzoek over de kap van oude bomen in het park"
    assert entry.name.startswith("2026-07-30-A-IN-")
    assert entry.time == "14:02"
    assert entry.frontmatter["van"] == "woo@schutterij.example.nl"
    assert entry.frontmatter["onderwerp"] == subject
    assert entry.body == "Hierbij het besluit."

    assert sandbox.new_audit(REF) == [
        (TEAMLID, "Opvolgen gewijzigd: — → 2026-08-02"),
        (TEAMLID, f"e-mail vastgelegd (IN): {subject}"),
    ]
    assert sandbox.changed_files() == {
        f"{FOLDER}/index.md": "changed",
        f"{FOLDER}/audit.log": "changed",
        f"{FOLDER}/log/{entry.name}/index.md": "created",
        f"{FOLDER}/log/{entry.name}/bericht.eml": "created",
    }


def test_the_case_address_in_bcc_files_uit_and_in_cc_files_log(sandbox: Sandbox) -> None:
    # given: a case
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")

    # when: a team member mails the indiener with the case in Bcc, and a colleague with it in Cc
    bcc = mail(TEAMLID, "Stand van zaken", "Het besluit is binnen.", To="b@example.org")
    cc = mail(TEAMLID, "Overleg", "Zullen we bezwaar maken?", To="collega@example.org", Cc=ADDRESS)
    sandbox.receive(bcc, ADDRESS)  # a Bcc stands in no header, only on the envelope
    sandbox.receive(cc, ADDRESS)

    # then: the first is filed as sent, the second as an internal note, and nothing is flagged
    zaak = sandbox.zaak(REF)
    assert [e.name for e in zaak.log_entries] == [
        "2026-08-01-A-UIT-stand-van-zaken",
        "2026-08-01-B-LOG-overleg",
    ]
    assert zaak.follow_up is None

    assert sandbox.new_audit(REF) == [
        (TEAMLID, "e-mail vastgelegd (UIT): Stand van zaken"),
        (TEAMLID, "e-mail vastgelegd (LOG): Overleg"),
    ]
    uit, log = (e.name for e in zaak.log_entries)
    assert sandbox.changed_files() == {
        f"{FOLDER}/index.md": "changed",
        f"{FOLDER}/audit.log": "changed",
        f"{FOLDER}/log/{uit}/index.md": "created",
        f"{FOLDER}/log/{uit}/bericht.eml": "created",
        f"{FOLDER}/log/{log}/index.md": "created",
        f"{FOLDER}/log/{log}/bericht.eml": "created",
    }


@pytest.mark.parametrize("subject", ["=", "2026-02-30", "=?utf-8?q?a=07b?="])
def test_a_message_is_filed_whatever_its_subject_and_the_case_stays_readable(
    sandbox: Sandbox, subject: str
) -> None:
    # given: a case
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")

    # when: a message arrives with a subject that means something else in YAML
    raw = (
        f"From: b@example.org\r\nTo: {ADDRESS}\r\nSubject: {subject}\r\n"
        "Date: Sat, 01 Aug 2026 09:30:00 +0200\r\nMessage-ID: <1@example.org>\r\n\r\nHallo.\r\n"
    )
    message = message_from_string(raw, _class=EmailMessage, policy=default)
    typed = message["Subject"]
    assert sandbox.receive(message, ADDRESS) == f"250 2.0.0 Vastgelegd op {REF}"

    # then: the entry holds that exact text, and the case page opens
    [entry] = sandbox.zaak(REF).log_entries
    assert entry.frontmatter["onderwerp"] == typed
    assert sandbox.client.get(f"/zaken/{REF}").status_code == 200

    assert sandbox.new_audit(REF) == [
        ("b@example.org", "Opvolgen gewijzigd: — → 2026-08-02"),
        ("b@example.org", f"e-mail vastgelegd (IN): {typed}"),
    ]

    assert sandbox.changed_files() == {
        f"{FOLDER}/index.md": "changed",
        f"{FOLDER}/audit.log": "changed",
        f"{FOLDER}/log/{entry.name}/index.md": "created",
        f"{FOLDER}/log/{entry.name}/bericht.eml": "created",
    }
