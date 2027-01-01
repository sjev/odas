"""Daily digest: each person gets one mail a day with the cases that wait for them."""

from __future__ import annotations

from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import httpx2 as httpx
from conftest import GRANTEE, TEAMLID, set_load_users
from typer.testing import CliRunner, Result

from odas import zaken
from odas.access import User
from odas.cli.cli import app
from odas.config.clock import zone
from odas.mail import MailError
from odas.notices import DigestSettings
from spec.harness import Sandbox, page

MARIEKE = "marieke@example.org"
UMA = "uma@example.org"
PEOPLE = [
    User(first_name="John", last_name="Travolta", email=TEAMLID, is_team=True),
    User(first_name="Uma", last_name="Thurman", email=UMA, is_team=True),
    User(first_name="Marieke", last_name="de Ruiter", email=MARIEKE, is_team=True),
    User(first_name="Vincent", last_name="van Gogh", email=GRANTEE, is_team=False),
]
SITE = "https://hulpvraag.veenwacht.example.nl"
OWN = "zk-93810"  # the one case of Marieke: `afgerond`, flag at 2026-06-06
EMPTY = "zk-48595"  # no `behandelaar`, no flag, no log entries
FLAGGED = ["zk-93810", "zk-67234", "zk-42817", "zk-00001"]  # oldest date first


def _start(sandbox: Sandbox, now: str) -> None:
    """The help desk with four people, on the morning of `now`."""
    sandbox.datadir("veenwacht", now=now)
    set_load_users(sandbox.monkeypatch, lambda: PEOPLE)


def _move_clock(sandbox: Sandbox, now: str) -> None:
    moment = datetime.fromisoformat(now).replace(tzinfo=zone())
    sandbox.monkeypatch.setattr("odas.config.clock.now", lambda: moment)
    sandbox.monkeypatch.setattr("odas.config.now", lambda: moment)


def _digest(*options: str) -> Result:
    """What cron does each morning."""
    return CliRunner().invoke(app, ["digest", *options])


def _choose_recipients(sandbox: Sandbox, coordinators: str, behandelaars: bool = False) -> str:
    """Save the form on the Admin page. Returns where the browser goes."""
    form = {"coordinatoren": coordinators}
    if behandelaars:  # a browser sends nothing for an empty checkbox
        form["behandelaars"] = "ja"
    r = sandbox.client.post("/admin/herinneringen", data=form, follow_redirects=False)
    assert r.status_code == 303
    return r.headers["location"]


def _receive_in(sandbox: Sandbox, ref: str) -> None:
    """A message arrives on the case."""
    address = f"{ref}@odas.veenwacht.example.nl"
    msg = EmailMessage()
    msg["From"] = "b@example.org"
    msg["To"] = address
    msg["Subject"] = "Vraag"
    msg.set_content("Vertrouwelijke inhoud.")
    assert sandbox.receive(msg, address).startswith("250")


def _part(mail: EmailMessage, kind: str) -> str:
    part = mail.get_body((kind,))
    assert part is not None, f"no {kind} part"
    text = part.get_content()
    assert isinstance(text, str)
    return text


def _refs(mail: EmailMessage) -> list[str]:
    """The refs in the plain text of a mail, in order."""
    return [line.split()[1] for line in _part(mail, "plain").splitlines() if line[:2] == "- "]


def test_a_behandelaar_gets_a_mail_with_only_their_own_cases(sandbox: Sandbox) -> None:
    # given: the checkbox is on, and one of the four cases with a passed date is Marieke's
    _start(sandbox, now="2026-06-24 07:00")
    _choose_recipients(sandbox, "", behandelaars=True)

    # when: cron starts the digest
    r = _digest()

    # then: only Marieke gets a mail, with her own case
    assert r.exit_code == 0
    [mail] = sandbox.sent
    assert mail["To"] == MARIEKE
    assert mail["From"] == "ODAS <noreply@hulpvraag.veenwacht.example.nl>"
    assert mail["Reply-To"] == "ODAS <systeem@hulpvraag.veenwacht.example.nl>"
    assert mail["Subject"] == "[ODAS] 1 zaak op jouw naam op te volgen"
    assert _refs(mail) == [OWN]
    for kind in ("plain", "html"):
        text = _part(mail, kind)
        assert "ODAS-zakenoverzicht van 24 juni 2026" in text
        assert "1 zaak op jouw naam wacht op opvolging." in text
        assert "omdat je behandelaar bent van deze zaak." in text
        assert "Kapvergunning euromast rotterdam" in text
        assert "Marieke de Ruiter" in text
        assert "18 dagen" in text  # 6 to 24 June
        assert f"{SITE}/zaken/{OWN}" in text
    # the save on the Admin page wrote this file; a digest changes no case
    assert sandbox.changed_files() == {".app/digest.md": "created"}


def test_a_coordinator_gets_every_case_in_one_mail(sandbox: Sandbox) -> None:
    # given: Uma and Marieke are coordinators, and Marieke is also a `behandelaar`
    _start(sandbox, now="2026-06-24 07:00")
    _choose_recipients(sandbox, "@Uma.Thurman @Marieke.de.Ruiter")

    # when: cron starts the digest
    r = _digest()

    # then: each of them gets one mail with all passed dates, oldest first
    assert r.exit_code == 0
    assert [m["To"] for m in sandbox.sent] == [UMA, MARIEKE]
    for mail in sandbox.sent:
        assert mail["Subject"] == "[ODAS] 4 zaken op te volgen"
        assert _refs(mail) == FLAGGED
        for kind in ("plain", "html"):
            text = _part(mail, kind)
            assert "ODAS-zakenoverzicht van 24 juni 2026" in text
            assert "4 zaken wachten op opvolging." in text
            assert "omdat je coördinator bent in ODAS." in text
            assert "Marieke de Ruiter" in text
            assert "geen behandelaar" in text
            assert "vandaag" in text  # the date of zk-00001 is today


def test_only_coordinators_get_a_mail_while_the_checkbox_is_off(sandbox: Sandbox) -> None:
    # given: Uma is coordinator, Marieke has a waiting case, and the checkbox is off
    _start(sandbox, now="2026-06-24 07:00")
    _choose_recipients(sandbox, "@Uma.Thurman")

    # when: cron starts the digest
    r = _digest()

    # then: only Uma gets a mail, and it still holds the case of Marieke
    assert r.exit_code == 0
    [mail] = sandbox.sent
    assert mail["To"] == UMA
    assert _refs(mail) == FLAGGED
    assert sandbox.changed_files() == {".app/digest.md": "created"}


def test_a_coordinator_sees_which_behandelaar_is_not_in_the_team(sandbox: Sandbox) -> None:
    # given: Uma is coordinator, and Marieke left the team
    _start(sandbox, now="2026-06-10 07:00")
    _choose_recipients(sandbox, "@Uma.Thurman")
    set_load_users(sandbox.monkeypatch, lambda: [u for u in PEOPLE if u.email != MARIEKE])

    # when: cron starts the digest
    _digest()

    # then: only Uma gets a mail, and it says why Marieke gets none
    [mail] = sandbox.sent
    assert mail["To"] == UMA
    for kind in ("plain", "html"):
        assert "Marieke de Ruiter (niet in team)" in _part(mail, kind)


def test_a_case_comes_back_each_day_until_a_person_clears_the_flag(sandbox: Sandbox) -> None:
    # given: the checkbox is on, and the case of Marieke has a passed date
    _start(sandbox, now="2026-06-09 07:00")
    _choose_recipients(sandbox, "", behandelaars=True)

    # when: the digest runs on two days, Marieke clears the flag, and it runs again
    _digest()
    _move_clock(sandbox, "2026-06-10 07:00")
    _digest()
    sandbox.client.post(f"/zaken/{OWN}/flag", data={"datum": ""})
    _move_clock(sandbox, "2026-06-11 07:00")
    last = _digest()

    # then: she got the case twice, and nothing after that
    assert [_refs(m) for m in sandbox.sent] == [[OWN], [OWN]]
    assert last.exit_code == 0


def test_a_new_message_brings_its_case_into_the_mail_of_the_next_day(sandbox: Sandbox) -> None:
    # given: Uma is coordinator, and a message comes in on a case without a flag
    _start(sandbox, now="2026-06-10 06:00")
    _choose_recipients(sandbox, "@Uma.Thurman")
    _receive_in(sandbox, EMPTY)

    # when: the digest runs today and tomorrow
    _digest()
    today = next(m for m in sandbox.sent if m["To"] == UMA)
    sandbox.sent.clear()
    _move_clock(sandbox, "2026-06-11 07:00")
    _digest()
    tomorrow = next(m for m in sandbox.sent if m["To"] == UMA)

    # then: the case is in the second mail, without the text of the message
    assert EMPTY not in _refs(today)
    assert EMPTY in _refs(tomorrow)
    assert "Vertrouwelijke inhoud" not in tomorrow.as_string()


def test_a_failed_mail_does_not_stop_the_others_and_the_run_fails(sandbox: Sandbox) -> None:
    # given: Marieke and Uma both get a mail, and the relay refuses the one to Uma
    _start(sandbox, now="2026-06-10 07:00")
    _choose_recipients(sandbox, "@Uma.Thurman", behandelaars=True)

    def refuse_uma(host: str, msg: EmailMessage, to: list[str]) -> Path:
        if to == [UMA]:
            raise MailError("relay.example.nl nam het bericht niet aan.")
        return sandbox._to_folder(host, msg, to)

    sandbox.monkeypatch.setattr("odas.mail.mail_transport._to_folder", refuse_uma)

    # when: cron starts the digest
    r = _digest()

    # then: Marieke got her mail, and the exit code, the output and the mail log report Uma
    assert r.exit_code == 1
    assert [m["To"] for m in sandbox.sent] == [MARIEKE]
    assert f"FAILED {UMA}" in r.output
    assert UMA in (sandbox.root / ".app/logs/mail.log").read_text(encoding="utf8")


def test_a_dry_run_prints_the_mails_and_sends_nothing(sandbox: Sandbox) -> None:
    # given: Marieke has a passed date, and already got her mail today
    _start(sandbox, now="2026-06-09 07:00")
    _choose_recipients(sandbox, "", behandelaars=True)
    _digest()
    sandbox.sent.clear()

    # when: the owner tries the digest
    r = _digest("--dry-run")

    # then: the terminal shows the recipient and the text, and nothing left
    assert r.exit_code == 0
    assert f"To: {MARIEKE}" in r.output
    assert "Subject: [ODAS] 1 zaak op jouw naam op te volgen" in r.output
    assert "Kapvergunning euromast rotterdam" in r.output
    assert sandbox.sent == []
    # the save on the Admin page wrote this file; a dry run changes nothing
    assert sandbox.changed_files() == {".app/digest.md": "created"}


def test_without_the_directory_nothing_is_sent_and_the_run_fails(sandbox: Sandbox) -> None:
    # given: pocket-id does not answer
    _start(sandbox, now="2026-06-09 07:00")

    def down() -> list[User]:
        raise httpx.ConnectError("no route to host")

    set_load_users(sandbox.monkeypatch, down)

    # when: cron starts the digest
    r = _digest()

    # then: no mail, and an exit code that cron can report
    assert r.exit_code == 1
    assert sandbox.sent == []
    assert sandbox.changed_files() == {}


def test_html_in_a_title_shows_as_text_in_the_mail(sandbox: Sandbox) -> None:
    # given: a visitor put HTML in the title of the form
    _start(sandbox, now="2026-07-01 07:00")
    _choose_recipients(sandbox, "@Uma.Thurman")
    zaken.create_zaak({}, '<a href="https://kwaad.example">Klik</a>')

    # when: the digest runs a day later
    _move_clock(sandbox, "2026-07-02 07:00")
    _digest()

    # then: the coordinator reads the code, and gets no link
    mail = next(m for m in sandbox.sent if m["To"] == UMA)
    html = _part(mail, "html")
    assert '<a href="https://kwaad.example">' not in html
    assert "&lt;a href=" in html


def test_the_admin_page_keeps_the_coordinators_and_the_checkbox(sandbox: Sandbox) -> None:
    # given: the help desk without coordinators
    _start(sandbox, now="2026-07-01 07:00")

    # when: a team member picks two people from the list and turns the checkbox on
    offered = sandbox.client.get("/admin/teamleden").json()
    location = _choose_recipients(sandbox, "@Uma.Thurman, @John.Travolta ", behandelaars=True)

    # then: the list offers the team only, and the page and the disk hold both names and the choice
    assert [p["handle"] for p in offered] == [
        "team",
        "John.Travolta",
        "Uma.Thurman",
        "Marieke.de.Ruiter",
    ]
    assert location == "/admin?coordinatoren=ok"
    context = page(sandbox.client.get("/admin"))
    assert context["digest_settings"] == DigestSettings(
        behandelaars=True, coordinators="@Uma.Thurman @John.Travolta"
    )
    assert context["coordinator_warning"] == ""
    assert (sandbox.root / ".app/digest.md").read_text(encoding="utf8") == (
        "---\nbehandelaars: true\n---\n\n@Uma.Thurman @John.Travolta\n"
    )
    assert sandbox.changed_files() == {".app/digest.md": "created"}


def test_the_admin_page_refuses_an_unknown_name_and_a_person_outside_the_team(
    sandbox: Sandbox,
) -> None:
    # given: the help desk, where Vincent has an account but is not in the team
    _start(sandbox, now="2026-07-01 07:00")

    # when: a team member saves a misspelled name, an outsider, and a name without `@`
    unknown = _choose_recipients(sandbox, "@Uma.Thurmann")
    outsider = _choose_recipients(sandbox, "@Uma.Thurman @Vincent.van.Gogh")
    bare = _choose_recipients(sandbox, "Uma Thurman")

    # then: each save is refused with the name, and nothing is written
    assert "Uma.Thurmann" in unknown
    assert "Vincent.van.Gogh" in outsider
    assert "Uma.Thurman" not in outsider
    assert bare != "/admin?coordinatoren=ok"
    assert sandbox.changed_files() == {}


def test_a_coordinator_who_left_the_team_gets_no_mail_and_the_admin_page_says_so(
    sandbox: Sandbox,
) -> None:
    # given: the checkbox is on, Uma and John are coordinators, and Uma leaves the team
    _start(sandbox, now="2026-07-01 07:00")
    _choose_recipients(sandbox, "@Uma.Thurman @John.Travolta", behandelaars=True)
    set_load_users(sandbox.monkeypatch, lambda: [u for u in PEOPLE if u.email != UMA])

    # when: the digest runs, and a team member opens the Admin page
    r = _digest()
    context = page(sandbox.client.get("/admin"))

    # then: John still gets the mail, and the page and the mail log name Uma
    assert r.exit_code == 0
    assert [m["To"] for m in sandbox.sent] == [TEAMLID, MARIEKE]
    assert "@Uma.Thurman" in str(context["coordinator_warning"])
    assert "@John.Travolta" not in str(context["coordinator_warning"])
    mail_log = (sandbox.root / ".app/logs/mail.log").read_text(encoding="utf8")
    assert "Uma.Thurman" in mail_log
