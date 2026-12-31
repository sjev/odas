"""Mentions: a note names a colleague with @First.Last, and that person gets a mail."""

from __future__ import annotations

from conftest import GRANTEE, TEAMLID, set_load_users, set_mail_send

from odas.access.users import User
from odas.mail import MailError
from spec.harness import Sandbox, page

COLLEGA = "uma@example.org"
PEOPLE = [
    User(first_name="John", last_name="Travolta", email=TEAMLID, is_team=True),
    User(first_name="Uma", last_name="Thurman", email=COLLEGA, is_team=True),
    User(first_name="Vincent", last_name="van Gogh", email=GRANTEE, is_team=False),
]


def _people(sandbox: Sandbox) -> None:
    set_load_users(sandbox.monkeypatch, lambda: PEOPLE)


def _refuse(*args: object, **kwargs: object) -> None:
    raise MailError("relay.example.nl nam het bericht niet aan.")


def test_a_note_that_names_a_colleague_mails_them_the_text_and_a_link(sandbox: Sandbox) -> None:
    # given: an empty case and a team of two
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    _people(sandbox)
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: John saves a note that names Uma
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-05-20",
            "onderwerp": "Overleg",
            "body": "@Uma.Thurman kun jij dit oppakken?",
        },
        follow_redirects=False,
    )

    # then: the note is saved, and Uma gets its text with a link to the case
    assert r.status_code == 303
    assert r.headers["location"] == f"/zaken/{ref}"

    [mail] = sandbox.sent
    assert mail["To"] == COLLEGA
    # a system notice: the relay signs only for `sender`, so the noreply name and
    # Reply-To show it, not the From address
    assert mail["From"] == "ODAS <noreply@hulpvraag.veenwacht.example.nl>"
    assert mail["Subject"] == f"[ODAS] John Travolta noemt je in {ref}: Overleg"
    assert mail["Reply-To"] == "ODAS <systeem@hulpvraag.veenwacht.example.nl>"
    text = mail.get_content()
    assert "@Uma.Thurman kun jij dit oppakken?" in text
    assert f"http://testserver/zaken/{ref}" in text

    [entry] = sandbox.zaak(ref).log_entries
    assert entry.name == "2026-05-20-A-LOG-overleg"

    assert sandbox.new_audit(ref) == [
        (TEAMLID, "log-item aangemaakt (LOG): Overleg"),
        (TEAMLID, "melding verstuurd aan Uma Thurman <uma@example.org>: Overleg"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }


def test_an_unknown_name_refuses_the_note_and_keeps_the_text(sandbox: Sandbox) -> None:
    # given: an empty case and a team of two
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    _people(sandbox)
    ref = "zk-48595"

    # when: John misspells Uma's name
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-05-20",
            "onderwerp": "Overleg",
            "body": "@Uma.Thurmann kun jij dit oppakken?",
        },
        follow_redirects=False,
    )

    # then: nothing is saved or sent, and the form comes back with the text
    assert r.status_code == 422
    context: dict[str, object] = r.context  # type: ignore[attr-defined]
    assert context["log_error"] == (
        "Geen eenduidige naam: @Uma.Thurmann. Kies een naam uit de lijst die verschijnt als je @ typt."
    )
    assert context["log_body"] == "@Uma.Thurmann kun jij dit oppakken?"
    assert sandbox.sent == []
    assert sandbox.changed_files() == {}


def test_an_edit_mails_every_name_again(sandbox: Sandbox) -> None:
    # given: a note that already named Uma, on a case Vincent may open
    sandbox.datadir("veenwacht", now="2026-06-10 10:00")
    _people(sandbox)
    ref = "zk-00001"
    folder = "zaken/zk-00001-mestverwerking-grubbenvorst"
    sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-06-10",
            "onderwerp": "Bezwaar",
            "body": "@Uma.Thurman graag lezen.",
        },
    )
    name = "2026-06-10-A-LOG-bezwaar"
    sandbox.sent.clear()

    # when: John adds Vincent to the note
    r = sandbox.client.post(
        f"/zaken/{ref}/log/{name}/bewerken",
        data={
            "onderwerp": "Bezwaar",
            "body": "@Uma.Thurman graag lezen. @Vincent.van.Gogh ook.",
        },
        follow_redirects=False,
    )

    # then: Uma gets the changed text again, and Vincent gets it too
    assert r.status_code == 303
    assert [m["To"] for m in sandbox.sent] == [COLLEGA, GRANTEE]

    assert sandbox.new_audit(ref) == [
        (TEAMLID, "log-item aangemaakt (LOG): Bezwaar"),
        (TEAMLID, "melding verstuurd aan Uma Thurman <uma@example.org>: Bezwaar"),
        (TEAMLID, "log-item bewerkt (LOG): Bezwaar"),
        (TEAMLID, "melding verstuurd aan Uma Thurman <uma@example.org>: Bezwaar"),
        (TEAMLID, f"melding verstuurd aan Vincent van Gogh <{GRANTEE}>: Bezwaar"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{name}.md": "created",
    }


def test_the_name_list_holds_the_team_and_the_people_with_access_to_the_case(
    sandbox: Sandbox,
) -> None:
    # given: Vincent is in the toegang of zk-00001 only; the indiener has no account
    sandbox.datadir("veenwacht", now="2026-06-10 10:00")
    _people(sandbox)

    # when: the hint list is asked for two cases
    granted = sandbox.client.get("/zaken/zk-00001/personen").json()
    other = sandbox.client.get("/zaken/zk-48595/personen").json()

    # then: the team is on both lists, Vincent only on his own case
    assert granted == [
        {"handle": "team", "naam": "Het hele team", "email": "", "team": False},
        {"handle": "John.Travolta", "naam": "John Travolta", "email": TEAMLID, "team": True},
        {"handle": "Uma.Thurman", "naam": "Uma Thurman", "email": COLLEGA, "team": True},
        {"handle": "Vincent.van.Gogh", "naam": "Vincent van Gogh", "email": GRANTEE, "team": False},
    ]
    assert other == granted[:3]
    assert sandbox.changed_files() == {}


def test_a_failed_notice_keeps_the_note_and_says_so(sandbox: Sandbox) -> None:
    # given: a relay that refuses every message
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    _people(sandbox)
    set_mail_send(sandbox.monkeypatch, _refuse)
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: John saves a note that names Uma
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-05-20",
            "onderwerp": "Overleg",
            "body": "@Uma.Thurman kun jij dit oppakken?",
        },
    )

    # then: the note stands, and the case page says that Uma got no mail
    assert page(r)["mail_error"] == (
        "Geen melding verstuurd aan: Uma Thurman. Het logboek-item is wel opgeslagen."
    )
    [entry] = sandbox.zaak(ref).log_entries
    assert sandbox.new_audit(ref) == [
        (TEAMLID, "log-item aangemaakt (LOG): Overleg"),
        (TEAMLID, "melding niet verstuurd aan Uma Thurman <uma@example.org>: Overleg"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }


def test_a_name_in_a_received_entry_mails_the_colleague_too(sandbox: Sandbox) -> None:
    # given: an empty case
    sandbox.datadir("veenwacht", now="2026-05-20 10:00")
    _people(sandbox)
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"

    # when: John records a received letter and names Uma under it
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "IN",
            "entry_date": "2026-05-20",
            "onderwerp": "Brief",
            "body": "De gemeente vraagt om uitstel.\n\n@Uma.Thurman wil jij reageren?",
        },
        follow_redirects=False,
    )

    # then: the entry is saved as typed, and Uma gets a mail
    assert r.status_code == 303
    [mail] = sandbox.sent
    assert mail["To"] == COLLEGA
    [entry] = sandbox.zaak(ref).log_entries
    assert sandbox.new_audit(ref) == [
        (TEAMLID, "Opvolgen gewijzigd: — → 2026-05-21"),  # an IN entry sets the flag
        (TEAMLID, "log-item aangemaakt (IN): Brief"),
        (TEAMLID, "melding verstuurd aan Uma Thurman <uma@example.org>: Brief"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }


def test_the_team_mention_mails_every_team_member_once(sandbox: Sandbox) -> None:
    # given: a team of three, and Vincent who has access to one case only
    sandbox.datadir("veenwacht", now="2026-06-10 10:00")
    bruce = User(first_name="Bruce", last_name="Willis", email="bruce@example.org", is_team=True)
    set_load_users(sandbox.monkeypatch, lambda: [*PEOPLE, bruce])
    ref = "zk-00001"
    folder = "zaken/zk-00001-mestverwerking-grubbenvorst"

    # when: John names the team, and Uma once more
    r = sandbox.client.post(
        f"/zaken/{ref}/log",
        data={
            "direction": "LOG",
            "entry_date": "2026-06-10",
            "onderwerp": "Termijn",
            "body": "@team de termijn loopt af. @Uma.Thurman jij schrijft.",
        },
        follow_redirects=False,
    )

    # then: each team member, John too, gets one mail; Vincent gets none
    assert r.status_code == 303
    assert [m["To"] for m in sandbox.sent] == [TEAMLID, COLLEGA, "bruce@example.org"]
    [entry] = [e for e in sandbox.zaak(ref).log_entries if e.datum == "2026-06-10"]
    assert sandbox.new_audit(ref) == [
        (TEAMLID, "log-item aangemaakt (LOG): Termijn"),
        (TEAMLID, "melding verstuurd aan John Travolta <test@example.com>: Termijn"),
        (TEAMLID, "melding verstuurd aan Uma Thurman <uma@example.org>: Termijn"),
        (TEAMLID, "melding verstuurd aan Bruce Willis <bruce@example.org>: Termijn"),
    ]
    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{entry.name}.md": "created",
    }
