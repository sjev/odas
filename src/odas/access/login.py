"""Sign in and out with pocket-id. The routes start and finish a login; each step is here.

Between the two calls the browser carries the state: a signed cookie proves that the
same browser started this login, and a second one remembers the page it asked for.
"""

from __future__ import annotations

import logging
import secrets
from typing import Any
from urllib.parse import urlencode, urlsplit, urlunsplit

from fastapi import Request
from fastapi.responses import RedirectResponse, Response

from odas import config
from odas.access import oidc
from odas.access.auth import (
    COOKIE_NAME,
    NEXT_COOKIE_NAME,
    PROFILE_COOKIE_NAME,
    STATE_COOKIE_NAME,
    STATE_MAX_AGE,
    create_state_cookie,
    set_session_cookies,
    verify_state_cookie,
)
from odas.access.security_log import record
from odas.config import Config, get_config

log = logging.getLogger(__name__)

TEST_USER = {"name": "Test User", "email": "test@example.com", "picture": ""}


class LoginFailed(Exception):
    """Nobody signed in. The text is a code for the login page, such as `auth_failed`."""


async def start_login(request: Request, next_url: str) -> Response:
    """Send the browser to pocket-id. In test mode the test user is in at once."""
    page = _own_page(next_url)
    if Config().test_mode:
        response = RedirectResponse(url=page, status_code=303)
        set_session_cookies(response, TEST_USER, _is_https(request))
        return response
    settings = get_config().oidc
    endpoints = await oidc.get_oidc_config(settings.issuer)
    state = secrets.token_urlsafe(32)
    verifier, challenge = oidc.pkce_pair()
    auth_url = oidc.build_auth_url(
        endpoints["authorization_endpoint"],
        settings.client_id,
        settings.redirect_uri,
        state,
        challenge,
    )
    log.info(f"Login initiated: next={page!r}")
    response = RedirectResponse(url=auth_url, status_code=302)
    _set_temp_cookie(request, response, STATE_COOKIE_NAME, create_state_cookie(state, verifier))
    _set_temp_cookie(request, response, NEXT_COOKIE_NAME, page)
    return response


async def finish_login(request: Request, code: str, state: str, error: str = "") -> Response:
    """Sign the browser in and open the page it asked for. Raises `LoginFailed`.

    `error` is what pocket-id itself says went wrong. The security log gets a line
    either way.
    """
    if error:
        raise _failed(request, error)
    state_cookie = request.cookies.get(STATE_COOKIE_NAME)
    if not state_cookie:
        raise _failed(request, "missing_state")
    verifier = verify_state_cookie(state_cookie, state)
    if not verifier:
        raise _failed(request, "invalid_state")
    page = _own_page(request.cookies.get(NEXT_COOKIE_NAME, ""))
    try:
        claims = await _claims_for(code, verifier)
    except Exception as e:
        log.exception("OIDC callback failed")
        raise _failed(request, "auth_failed") from e

    _record_login(request, claims)
    response = RedirectResponse(url=page, status_code=303)
    set_session_cookies(response, claims, _is_https(request))
    response.delete_cookie(STATE_COOKIE_NAME)
    response.delete_cookie(NEXT_COOKIE_NAME)
    return response


async def log_out(request: Request) -> Response:
    """End the session here, then at pocket-id. When that is out of reach, only here."""
    url = "/login"
    if not Config().test_mode:
        try:
            endpoints = await oidc.get_oidc_config(get_config().oidc.issuer)
            url = _end_session_url(request, endpoints)
        except Exception:
            log.warning("Could not fetch end_session_endpoint; falling back to /login")
    record(request, "logout")
    response = RedirectResponse(url=url, status_code=303)
    response.delete_cookie(COOKIE_NAME)
    response.delete_cookie(PROFILE_COOKIE_NAME)
    return response


def _failed(request: Request, reason: str) -> LoginFailed:
    record(request, "login_failed", detail=reason)
    return LoginFailed(reason)


async def _claims_for(code: str, verifier: str) -> dict[str, Any]:
    """Trade the one-time code for what pocket-id says about this person. Raises when the answer
    cannot be trusted."""
    settings = get_config().oidc
    endpoints = await oidc.get_oidc_config(settings.issuer)
    tokens = await oidc.exchange_code(
        endpoints["token_endpoint"],
        settings.client_id,
        config.require("oidc_client_secret"),
        code,
        settings.redirect_uri,
        verifier,
    )
    jwks = await oidc.get_jwks(endpoints["jwks_uri"])
    return oidc.verify_id_token(tokens["id_token"], jwks, settings.client_id, settings.issuer)


def _record_login(request: Request, claims: dict[str, Any]) -> None:
    """Recorded, never stored: access is resolved from the directory on every request,
    so this line only says what pocket-id claimed at sign-in."""
    groups = claims.get("groups") or []
    group_team = get_config().oidc.group_team
    team = oidc.is_team_member(groups if isinstance(groups, list) else [], group_team)
    log.info(f"Login success: sub={claims.get('sub')} email={claims.get('email')} team={team}")
    record(request, "login", account=claims.get("email", ""))


def _end_session_url(request: Request, endpoints: dict[str, Any]) -> str:
    end_session = endpoints.get("end_session_endpoint")
    if not end_session:
        return "/login"
    base = str(request.base_url).rstrip("/")
    return f"{end_session}?{urlencode({'post_logout_redirect_uri': f'{base}/login'})}"


def _own_page(next_url: str) -> str:
    """The page to open after a login, and the case list for anything outside this site."""
    try:
        parts = urlsplit(next_url.strip())
    except ValueError:  # such as `//[`
        return "/zaken"
    if parts.scheme or parts.netloc:
        return "/zaken"
    # A browser reads a path that starts with `//` as the name of another site.
    if not parts.path.startswith("/") or parts.path.startswith("//") or "\\" in parts.path:
        return "/zaken"
    return urlunsplit(("", "", parts.path, parts.query, parts.fragment))


def _is_https(request: Request) -> bool:
    return request.url.scheme == "https"


def _set_temp_cookie(request: Request, response: Response, name: str, value: str) -> None:
    response.set_cookie(
        name,
        value,
        max_age=STATE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_is_https(request),
    )
