"""The holiday autoreply: the file round trip, the once-a-day rule, and the text in the
intake confirmation."""

from __future__ import annotations

import re
from datetime import timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Literal

import pytest
from conftest import eml_files, read_msg, use_example_data, use_outbox
from fastapi.testclient import TestClient

from odas.config import clock
from odas.config.config import Config
from odas.mail import autoreply, mail, mailin
from odas.mail.autoreply import Autoreply
from odas.zaken import folder_store, zaak_create

SENDER = "indiener@example.org"
HOLIDAY = Autoreply(
    aan=True,
    onderwerp="Afwezig ({ref})",
    tekst="We zijn tot 5 januari met vakantie. Uw kenmerk is {ref}.",
)


def _case(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """A fresh case in the veenwacht data, and the outbox its mail lands in."""
    use_example_data("veenwacht", tmp_path, monkeypatch)
    outbox = use_outbox(tmp_path)
    z = zaak_create.create_minimal("Vakantiepost", "hulpvraag")
    return Config().zaken_dir / z.id, outbox


def test_a_missing_autoreply_file_is_off_and_empty() -> None:
    assert autoreply.load() == Autoreply(aan=False, onderwerp="", tekst="")


def test_a_saved_autoreply_loads_back_the_same() -> None:
    autoreply.save(HOLIDAY)
    assert autoreply.load() == HOLIDAY


def test_an_unreadable_autoreply_file_reads_as_off() -> None:
    Config().autoreply_file.write_text("---\naan: [\n---\nTekst\n", encoding="utf8")
    assert autoreply.load() == Autoreply(aan=False, onderwerp="", tekst="")


def test_save_refuses_a_placeholder_the_autoreply_cannot_fill() -> None:
    with pytest.raises(ValueError, match="inzien_url"):
        autoreply.save(Autoreply(aan=True, onderwerp="Afwezig", tekst="Zie {inzien_url}"))
    assert not Config().autoreply_file.exists()


def test_the_autoreply_goes_once_a_day_to_each_sender(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, outbox = _case(tmp_path, monkeypatch)
    autoreply.save(HOLIDAY)

    autoreply.answer(folder, SENDER)
    autoreply.answer(folder, SENDER)
    autoreply.answer(folder, "ander@example.org")

    sent = [read_msg(p) for p in eml_files(outbox)]
    assert sorted(m["To"] for m in sent) == ["ander@example.org", SENDER]
    ref = folder_store.ref_from_folder(folder)
    msg = next(m for m in sent if m["To"] == SENDER)
    assert msg["Auto-Submitted"] == "auto-replied"
    assert msg["Reply-To"] == f"{ref}@odas.veenwacht.example.nl"
    assert msg["Subject"] == f"Afwezig ({ref})"
    assert f"Uw kenmerk is {ref}." in msg.get_content()


def test_an_autoreply_that_is_off_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, outbox = _case(tmp_path, monkeypatch)
    autoreply.save(Autoreply(aan=False, onderwerp=HOLIDAY.onderwerp, tekst=HOLIDAY.tekst))

    autoreply.answer(folder, SENDER)

    assert eml_files(outbox) == []


def test_appended_text_sits_below_the_template_with_its_placeholders_filled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_example_data("veenwacht", tmp_path, monkeypatch)
    outbox = use_outbox(tmp_path)

    mail.send_template(
        mail.INTAKE_BEVESTIGING,
        [SENDER],
        reply_to="zk-1@odas.veenwacht.example.nl",
        values={"ref": "zk-1", "inzien_url": "https://voorbeeld.nl/inzien-x"},
        append="We zijn met vakantie. Uw kenmerk is {ref}.",
    )

    body = read_msg(eml_files(outbox)[0]).get_content()
    assert body.rstrip().endswith(
        "Stichting Veenwacht\n\nWe zijn met vakantie. Uw kenmerk is zk-1."
    )


# ── Mail filed on a case ──────────────────────────────────────────────────────


def _address(folder: Path) -> str:
    return f"{folder_store.ref_from_folder(folder)}@odas.veenwacht.example.nl"


def _letter(folder: Path, header: Literal["To", "Cc", "Bcc"], subject: str = "Vraag") -> bytes:
    """A letter from the sender with the case address in `header`. A Bcc stands in no header."""
    msg = EmailMessage()
    msg["From"] = SENDER
    msg["To"] = _address(folder) if header == "To" else "griffie@rechtbank.example.nl"
    if header == "Cc":
        msg["Cc"] = _address(folder)
    msg["Subject"] = subject
    msg["Date"] = "Thu, 17 Dec 2026 10:00:00 +0100"
    msg["Message-ID"] = f"<{subject}@example.org>"
    msg.set_content("Hoe staat het ervoor?")
    return msg.as_bytes()


def test_an_incoming_mail_on_a_case_gets_one_autoreply_to_its_sender(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, outbox = _case(tmp_path, monkeypatch)
    autoreply.save(HOLIDAY)

    assert mailin.deliver(_address(folder), _letter(folder, "To")).startswith("250")

    sent = [read_msg(p) for p in eml_files(outbox)]
    assert [m["To"] for m in sent] == [SENDER]
    assert sent[0]["Auto-Submitted"] == "auto-replied"


@pytest.mark.parametrize(
    ("header", "why"),
    [("Bcc", "a Bcc copy files as UIT"), ("Cc", "a Cc copy files as a LOG note")],
)
def test_a_copy_the_team_sent_or_noted_gets_no_autoreply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, header: Literal["Cc", "Bcc"], why: str
) -> None:
    folder, outbox = _case(tmp_path, monkeypatch)
    autoreply.save(HOLIDAY)

    assert mailin.deliver(_address(folder), _letter(folder, header)).startswith("250")

    assert eml_files(outbox) == [], why


def test_a_message_delivered_twice_gets_one_autoreply_even_on_another_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next day the daily limit is clear, so only the duplicate check holds it back."""
    folder, outbox = _case(tmp_path, monkeypatch)
    autoreply.save(HOLIDAY)
    raw = _letter(folder, "To")

    assert mailin.deliver(_address(folder), raw).startswith("250")
    tomorrow = clock.now() + timedelta(days=1)
    monkeypatch.setattr(clock, "now", lambda: tomorrow)
    assert mailin.deliver(_address(folder), raw).startswith("250")

    assert len(eml_files(outbox)) == 1


# ── Intake confirmation ───────────────────────────────────────────────────────


def _intake(client: TestClient) -> str:
    """Submit the builtin public form and return the new ref."""
    r = client.post(
        "/indienen",
        data={
            "titel": "Kapvergunning boom",
            "omschrijving": "Zorgen over een vergunning.",
            "contact_naam": "A. de Vries",
            "contact_email": SENDER,
            "mail_toestemming": "nee",
        },
    )
    assert r.status_code == 200
    match = re.search(r"zk-\d{5}", r.text)
    assert match is not None
    return match.group()


def test_an_intake_confirmation_carries_the_autoreply_below_its_text(
    client: TestClient, tmp_path: Path
) -> None:
    (tmp_path / ".app" / "intake.html").unlink(missing_ok=True)
    outbox = use_outbox(tmp_path)
    autoreply.save(HOLIDAY)

    ref = _intake(client)

    sent = eml_files(outbox)
    assert len(sent) == 1
    body = read_msg(sent[0]).get_content()
    assert body.rstrip().endswith(f"Uw kenmerk is {ref}.")
    assert body.index("Stichting Veenwacht") < body.index("met vakantie")


def test_an_intake_confirmation_holds_no_autoreply_when_it_is_off(
    client: TestClient, tmp_path: Path
) -> None:
    (tmp_path / ".app" / "intake.html").unlink(missing_ok=True)
    outbox = use_outbox(tmp_path)
    autoreply.save(Autoreply(aan=False, onderwerp=HOLIDAY.onderwerp, tekst=HOLIDAY.tekst))

    _intake(client)

    sent = eml_files(outbox)
    assert len(sent) == 1
    assert "met vakantie" not in read_msg(sent[0]).get_content()
