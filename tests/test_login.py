"""Signing in with pocket-id, over a fake wire: real requests, real signatures.

`ODAS_TEST_MODE` skips the login, so nothing else here runs it. The fake is the
identity provider itself and not our functions, so a change inside `odas.access`
needs no change here.
"""

from __future__ import annotations

import base64
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlsplit

import httpx2 as httpx
import pytest
from conftest import GRANTEE, TEAMLID, fake_users, use_example_data, write_secrets
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import ECKey, KeySet

from odas.access.auth import COOKIE_NAME, STATE_MAX_AGE

ISSUER = "https://id.veenwacht.example.nl"  # what the example data declares
CALLBACK = "https://hulpvraag.veenwacht.example.nl/auth/callback"
SECRET = "oidc-shh"
TEMP_COOKIES = {"oidc_state", "oidc_next"}


def _key() -> ECKey:
    return ECKey.generate_key("P-256", {"kid": "pocket-id"})


@dataclass
class PocketId:
    """An identity provider that signs `claims` for anyone who brings a code."""

    claims: dict[str, object] = field(
        default_factory=lambda: {"iss": ISSUER, "aud": "odas", "email": TEAMLID, "name": "Tess"}
    )
    signs_with: ECKey = field(default_factory=_key)
    publishes: ECKey | None = None  # None: the key it signs with
    token_status: int = 200
    is_down: bool = False
    token_request: dict[str, str] = field(default_factory=dict)  # the last one it got

    def answer(self, request: httpx.Request) -> httpx.Response:
        if self.is_down:
            return httpx.Response(503)
        path = request.url.path
        if path == "/.well-known/openid-configuration":
            names = ("authorization", "token", "end_session")
            endpoints = {f"{name}_endpoint": f"{ISSUER}/{name}" for name in names}
            return httpx.Response(200, json={**endpoints, "jwks_uri": f"{ISSUER}/jwks"})
        if path == "/jwks":
            key = self.publishes or self.signs_with
            return httpx.Response(200, json=KeySet([key]).as_dict(private=False))
        assert path == "/token", path
        self.token_request = dict(parse_qsl(request.content.decode()))
        header = {"alg": "ES256", "kid": "pocket-id"}
        token = jwt.encode(header, self.claims, self.signs_with)
        return httpx.Response(self.token_status, json={"id_token": token})


@pytest.fixture
def pocket_id(monkeypatch: pytest.MonkeyPatch) -> PocketId:
    fake = PocketId()
    real = httpx.AsyncClient
    monkeypatch.setattr(
        "odas.access.oidc.httpx.AsyncClient",
        lambda: real(transport=httpx.MockTransport(fake.answer)),
    )
    return fake


@pytest.fixture
def browser(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pocket_id: PocketId) -> TestClient:
    """A visitor of the veenwacht data, without a session."""
    use_example_data("veenwacht", tmp_path, monkeypatch)
    write_secrets(tmp_path, {"oidc_client_secret": SECRET})
    monkeypatch.delenv("ODAS_TEST_MODE", raising=False)
    fake_users(monkeypatch, TEAMLID, others=(GRANTEE,))

    from odas.web.core.app import create_app

    return TestClient(create_app(), follow_redirects=False)


def _start(browser: TestClient, next_url: str = "/zaken") -> dict[str, str]:
    """Press the login button. Returns what the browser takes along to pocket-id."""
    r = browser.get("/login", params={"next": next_url})
    assert r.status_code == 302
    url = urlsplit(r.headers["location"])
    assert f"{url.scheme}://{url.netloc}{url.path}" == f"{ISSUER}/authorization"
    return {k: v[0] for k, v in parse_qs(url.query).items()}


def _come_back(browser: TestClient, state: str) -> httpx.Response:
    return browser.get("/auth/callback", params={"code": "one-time-code", "state": state})


def _security_log(tmp_path: Path) -> str:
    return (tmp_path / ".app" / "logs" / "security.log").read_text(encoding="utf8")


def test_a_login_opens_the_page_that_was_asked_for(browser: TestClient) -> None:
    asked = _start(browser, next_url="/zaken?soort=dossier")

    r = _come_back(browser, asked["state"])

    assert r.status_code == 303
    assert r.headers["location"] == "/zaken?soort=dossier"
    assert browser.get("/zaken").status_code == 200  # the session is good for the next page
    assert not TEMP_COOKIES & set(browser.cookies)  # a used login leaves nothing to replay


def test_the_login_asks_for_the_groups_and_proves_it_started_this_login(
    browser: TestClient, pocket_id: PocketId
) -> None:
    """PKCE: a stolen code is worth nothing without the verifier behind the challenge."""
    asked = _start(browser)
    _come_back(browser, asked["state"])

    assert asked["scope"] == "openid profile email groups"
    assert (asked["client_id"], asked["redirect_uri"]) == ("odas", CALLBACK)
    sent = pocket_id.token_request
    digest = hashlib.sha256(sent.pop("code_verifier").encode()).digest()
    assert asked["code_challenge_method"] == "S256"
    assert asked["code_challenge"] == base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    assert sent == {
        "grant_type": "authorization_code",
        "code": "one-time-code",
        "redirect_uri": CALLBACK,
        "client_id": "odas",
        "client_secret": SECRET,
    }


@pytest.mark.parametrize(
    "elsewhere",
    [
        "https://evil.example.org/",
        "//evil.example.org",
        "////evil.example.org",
        "/\\evil.example.org",
        "//[",
        "zaken",
    ],
)
def test_a_login_never_leads_to_another_site(browser: TestClient, elsewhere: str) -> None:
    asked = _start(browser, next_url=elsewhere)

    assert _come_back(browser, asked["state"]).headers["location"] == "/zaken"


@pytest.mark.parametrize(
    "fault",
    [
        {"claims": {"iss": "https://evil.example.org", "aud": "odas", "email": TEAMLID}},
        {"claims": {"iss": ISSUER, "aud": "another-app", "email": TEAMLID}},
        {"claims": {"iss": ISSUER, "aud": ["another-app"], "email": TEAMLID}},
        {"publishes": _key()},
        {"token_status": 400},
    ],
    ids=[
        "another issuer",
        "another app",
        "a list of other apps",
        "a signature of another key",
        "a refused code",
    ],
)
def test_an_answer_that_cannot_be_trusted_gives_no_session(
    browser: TestClient, pocket_id: PocketId, tmp_path: Path, fault: dict[str, object]
) -> None:
    for name, value in fault.items():
        setattr(pocket_id, name, value)
    asked = _start(browser)

    r = _come_back(browser, asked["state"])

    assert r.status_code == 302
    assert r.headers["location"] == "/login?error=auth_failed"
    assert COOKIE_NAME not in browser.cookies
    assert "login_failed ip=testclient account='' detail='auth_failed'" in _security_log(tmp_path)
    assert "one-time-code" not in _security_log(tmp_path)


def test_the_login_code_stays_out_of_the_security_log(browser: TestClient, tmp_path: Path) -> None:
    _come_back(browser, _start(browser)["state"])

    assert "one-time-code" not in _security_log(tmp_path)


def _cookies(r: httpx.Response) -> dict[str, set[str]]:
    """Each cookie a response sets to a value, with its attributes in lower case."""
    found = {}
    for header in r.headers.get_list("set-cookie"):
        pair, *attributes = header.split("; ")
        name, _, value = pair.partition("=")
        if value.strip('"'):
            found[name] = {a.lower() for a in attributes}
    return found


@pytest.mark.parametrize("scheme", ["http", "https"])
def test_no_script_and_no_other_site_can_use_the_login_cookies(
    browser: TestClient, scheme: str
) -> None:
    browser.base_url = httpx.URL(f"{scheme}://testserver")
    start = browser.get("/login")
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    done = _come_back(browser, state)

    cookies = _cookies(start) | _cookies(done)

    assert set(cookies) == TEMP_COOKIES | {COOKIE_NAME, "hv_user"}
    for name, attributes in cookies.items():
        assert "samesite=lax" in attributes, name
        assert ("secure" in attributes) == (scheme == "https"), name
        # `hv_user` is for display only: the page reads it, and it opens nothing.
        assert ("httponly" in attributes) == (name != "hv_user"), name


def test_a_state_that_the_browser_made_itself_is_refused(
    browser: TestClient, pocket_id: PocketId
) -> None:
    payload = json.dumps({"s": "mine", "cv": "verifier", "ts": int(time.time())})
    forged = base64.urlsafe_b64encode(f"{payload}|{'0' * 64}".encode()).decode()
    browser.cookies.set("oidc_state", forged)

    assert _come_back(browser, "mine").headers["location"] == "/login?error=invalid_state"
    assert pocket_id.token_request == {}


def test_a_login_that_took_too_long_is_refused(
    browser: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server keeps the limit itself: a browser may keep a cookie past its end."""
    asked = _start(browser)
    kept = browser.cookies["oidc_state"]
    later = time.time() + STATE_MAX_AGE + 1
    monkeypatch.setattr("odas.access.auth.time.time", lambda: later)
    browser.cookies.clear()
    browser.cookies.set("oidc_state", kept)

    r = _come_back(browser, asked["state"])

    assert r.headers["location"] == "/login?error=invalid_state"
    assert COOKIE_NAME not in browser.cookies


def test_the_login_page_shows_an_error_and_starts_nothing(browser: TestClient) -> None:
    r = browser.get("/login?error=auth_failed")

    assert r.status_code == 200
    assert "auth_failed" in r.text
    assert not TEMP_COOKIES & set(browser.cookies)


def test_a_code_from_a_login_this_browser_did_not_start_is_refused(
    browser: TestClient, pocket_id: PocketId
) -> None:
    """Without this, a link could sign a person in as somebody else."""
    assert _come_back(browser, "guess").headers["location"] == "/login?error=missing_state"
    _start(browser)
    assert _come_back(browser, "guess").headers["location"] == "/login?error=invalid_state"

    assert pocket_id.token_request == {}  # the code was never used
    assert COOKIE_NAME not in browser.cookies


def test_a_logout_ends_the_session_here_and_at_pocket_id(browser: TestClient) -> None:
    _come_back(browser, _start(browser)["state"])
    assert COOKIE_NAME in browser.cookies

    r = browser.get("/logout")

    assert r.status_code == 303
    assert r.headers["location"] == (
        f"{ISSUER}/end_session?post_logout_redirect_uri=http%3A%2F%2Ftestserver%2Flogin"
    )
    assert not {COOKIE_NAME, "hv_user"} & set(browser.cookies)


def test_a_logout_works_while_pocket_id_is_down(browser: TestClient, pocket_id: PocketId) -> None:
    _come_back(browser, _start(browser)["state"])
    pocket_id.is_down = True

    r = browser.get("/logout")

    assert (r.status_code, r.headers["location"]) == (303, "/login")
    assert COOKIE_NAME not in browser.cookies
