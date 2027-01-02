"""Security log: who came in, who was turned away, and which mail has an unproven sender."""

from __future__ import annotations

from email.message import EmailMessage
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import GRANTEE, TEAMLID
from fastapi.testclient import TestClient

from odas import access
from odas import backup as backups
from odas.access.auth import COOKIE_NAME
from spec.harness import Sandbox, page

IP = "203.0.113.7"
FROM_IP = {"X-Forwarded-For": IP}  # what Caddy adds to each request


def new_lines(sandbox: Sandbox) -> list[str]:
    """The lines of `security.log`, without the time in front."""
    path = sandbox.root / ".app/logs/security.log"
    if not path.exists():
        return []
    return [line.split(" ", 2)[2] for line in path.read_text(encoding="utf8").splitlines()]


def fake_pocket_id(monkeypatch: pytest.MonkeyPatch, email: str) -> None:
    """A pocket-id that accepts every login code as `email`."""

    async def endpoints(issuer: str) -> dict[str, str]:
        return {
            "authorization_endpoint": "https://id.example.nl/authorize",
            "token_endpoint": "https://id.example.nl/token",
            "jwks_uri": "https://id.example.nl/jwks",
        }

    async def tokens(*args: str) -> dict[str, str]:
        return {"id_token": "signed"}

    async def keys(uri: str) -> dict[str, str]:
        return {}

    def claims(*args: object) -> dict[str, str]:
        return {"email": email}

    monkeypatch.setattr("odas.access.oidc.get_oidc_config", endpoints)
    monkeypatch.setattr("odas.access.oidc.exchange_code", tokens)
    monkeypatch.setattr("odas.access.oidc.get_jwks", keys)
    monkeypatch.setattr("odas.access.oidc.verify_id_token", claims)
    monkeypatch.setattr("odas.config.require", lambda name: "secret")


def start_login(browser: TestClient) -> str:
    """Press the login button. Returns the state that pocket-id must send back."""
    r = browser.get("/login", follow_redirects=False)
    return parse_qs(urlsplit(r.headers["location"]).query)["state"][0]


def test_a_login_and_a_logout_are_logged_with_account_and_address(sandbox: Sandbox) -> None:
    # given: a visitor who starts to sign in at pocket-id
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    fake_pocket_id(sandbox.monkeypatch, TEAMLID)
    browser = sandbox.visitor()
    state = start_login(browser)

    # when: pocket-id sends them back, and they sign out later
    browser.get(
        "/auth/callback",
        params={"code": "one-time-code", "state": state},
        headers=FROM_IP,
        follow_redirects=False,
    )
    browser.get("/logout", headers=FROM_IP, follow_redirects=False)

    # then: both moments are in the log, and nothing else changed
    assert new_lines(sandbox) == [
        f"login ip={IP} account='{TEAMLID}'",
        f"logout ip={IP} account='{TEAMLID}'",
    ]
    assert sandbox.changed_files() == {}


def test_a_failed_login_is_logged_with_its_reason(sandbox: Sandbox) -> None:
    # given: a visitor who starts to sign in at pocket-id
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    fake_pocket_id(sandbox.monkeypatch, TEAMLID)
    browser = sandbox.visitor()

    # when: three callbacks fail: no login was started, a wrong state, a pocket-id error
    browser.get("/auth/callback", headers=FROM_IP, follow_redirects=False)
    start_login(browser)
    browser.get("/auth/callback?state=guess", headers=FROM_IP, follow_redirects=False)
    browser.get("/auth/callback?error=access_denied", headers=FROM_IP, follow_redirects=False)

    # then: each one is a line that names the reason
    assert new_lines(sandbox) == [
        f"login_failed ip={IP} account='' detail='missing_state'",
        f"login_failed ip={IP} account='' detail='invalid_state'",
        f"login_failed ip={IP} account='' detail='access_denied'",
    ]
    assert sandbox.changed_files() == {}


def test_a_visitor_without_a_session_is_logged_with_address_and_path(sandbox: Sandbox) -> None:
    # given: a visitor who did not sign in
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    browser = sandbox.visitor()

    # when: they open the case list, and a path that no route serves
    r = browser.get("/zaken", headers=FROM_IP, follow_redirects=False)
    browser.get("/wp-login.php", headers=FROM_IP, follow_redirects=False)

    # then: they must sign in, and only the case list has a line
    assert r.headers["location"] == "/login?next=/zaken"
    assert new_lines(sandbox) == [f"login_required ip={IP} account='' detail='/zaken'"]
    assert sandbox.changed_files() == {}


def test_a_refused_session_is_logged(sandbox: Sandbox) -> None:
    # given: one browser with a forged cookie, one whose account pocket-id removed
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    forger = sandbox.visitor()
    forger.cookies.set(COOKIE_NAME, "forged:cookie")
    removed = sandbox.browser("weg@example.org")

    # when: both open the case list
    forger.get("/zaken", headers=FROM_IP, follow_redirects=False)
    removed.get("/zaken", headers=FROM_IP)

    # then: the log names the removed account; a forged cookie proves no account
    assert new_lines(sandbox) == [
        f"session_refused ip={IP} account='' detail='forged or expired cookie'",
        f"session_refused ip={IP} account='weg@example.org' detail='no such account'",
    ]
    assert sandbox.changed_files() == {}


def test_a_signed_in_person_without_permission_is_logged(sandbox: Sandbox) -> None:
    # given: a person outside the team, named in zk-00001 only
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    guest = sandbox.browser(GRANTEE)

    # when: they open their own case, another case, a case that does not exist, and Admin
    guest.get("/zaken/zk-00001", headers=FROM_IP)
    guest.get("/zaken/zk-48595", headers=FROM_IP)
    guest.get("/zaken/zk-99999", headers=FROM_IP)
    guest.get("/admin", headers=FROM_IP)

    # then: only the two real refusals are in the log
    assert new_lines(sandbox) == [
        f"access_refused ip={IP} account='{GRANTEE}' detail='/zaken/zk-48595'",
        f"access_refused ip={IP} account='{GRANTEE}' detail='/admin'",
    ]
    assert sandbox.changed_files() == {}


def test_an_unknown_inzien_link_is_logged_without_its_token(sandbox: Sandbox) -> None:
    # given: the public site of the help desk
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")

    # when: a visitor tries a link that opens no case
    r = sandbox.visitor().get("/inzien-guessed-token", headers=FROM_IP)

    # then: the attempt is in the log; the token is not, since a mistyped one is nearly a key
    assert r.status_code == 404
    assert new_lines(sandbox) == [f"unknown_token ip={IP} account=''"]
    assert sandbox.changed_files() == {}


def test_a_backup_that_is_downloaded_or_deleted_is_logged(sandbox: Sandbox) -> None:
    # given: a data dir with one back-up
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    sandbox.client.post("/admin/backup")
    [backup] = backups.list_all()

    # when: a team member downloads it, then deletes it
    sandbox.client.get(f"/admin/backups/{backup.name}", headers=FROM_IP)
    sandbox.client.post(f"/admin/backups/{backup.name}/verwijderen", headers=FROM_IP)

    # then: both are in the log, by name
    assert new_lines(sandbox) == [
        f"backup_downloaded ip={IP} account='{TEAMLID}' detail='{backup.name}'",
        f"backup_deleted ip={IP} account='{TEAMLID}' detail='{backup.name}'",
    ]
    assert sandbox.changed_files() == {}


def test_a_mail_with_an_unproven_sender_is_filed_and_logged(sandbox: Sandbox) -> None:
    # given: the mail listener runs; only mail from example.org has a valid signature
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    access.join_security_log()
    sandbox.monkeypatch.setattr("odas.mail.mailin.verify_dkim", lambda raw: "example.org")
    address = "zk-48595@odas.veenwacht.example.nl"

    # when: a mail arrives from that domain, and one that names a colleague as its sender
    for sender in ("b@example.org", TEAMLID):
        msg = EmailMessage()
        msg["From"] = sender
        msg["To"] = address
        msg["Subject"] = f"Brief van {sender}"
        msg["Date"] = "Sat, 01 Aug 2026 09:30:00 +0200"
        msg.set_content("Zie de bijlage.")
        sandbox.receive(msg, address)

    # then: both are in the case, and only the second one is in the log
    senders = [e.frontmatter["van"] for e in sandbox.zaak("zk-48595").log_entries]
    assert senders == ["b@example.org", TEAMLID]
    assert new_lines(sandbox) == [
        f"unproven_sender from='{TEAMLID}' signer='example.org' rcpt='{address}'"
    ]
    case = "zaken/zk-48595-woo-schutterij"
    first, second = (e.name for e in sandbox.zaak("zk-48595").log_entries)
    assert sandbox.changed_files() == {
        f"{case}/index.md": "changed",
        f"{case}/audit.log": "changed",
        f"{case}/log/{first}/index.md": "created",
        f"{case}/log/{first}/bericht.eml": "created",
        f"{case}/log/{second}/index.md": "created",
        f"{case}/log/{second}/bericht.eml": "created",
    }


def test_the_admin_page_shows_the_security_log_across_days(sandbox: Sandbox) -> None:
    # given: a file from an earlier day, and one refusal today
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    logs = sandbox.root / ".app/logs"
    logs.mkdir(exist_ok=True)
    earlier = f"2026-07-31 09:00:00 login ip={IP} account='{TEAMLID}'"
    (logs / "security.log.2026-07-31").write_text(earlier + "\n", encoding="utf8")
    sandbox.visitor().get("/inzien-guessed-token", headers=FROM_IP)

    # when: a team member opens Admin
    r = sandbox.client.get("/admin")

    # then: the page holds both lines, the newest one last
    shown = page(r)["security_log"]
    assert isinstance(shown, str)
    first, last = shown.splitlines()
    assert first == earlier
    assert last.endswith(f"unknown_token ip={IP} account=''")
    assert sandbox.changed_files() == {}
