"""The session and its cookies, signed with the data dir's secret key."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from odas.config import Config

COOKIE_NAME = "hv_session"
COOKIE_MAX_AGE = 30 * 24 * 3600  # 30 days
TOKEN_MAX_AGE = COOKIE_MAX_AGE
SECRET_KEY_FILE_MODE = 0o600

STATE_COOKIE_NAME = "oidc_state"
NEXT_COOKIE_NAME = "oidc_next"
STATE_MAX_AGE = 600  # 10 minutes

PROFILE_COOKIE_NAME = "hv_user"


def _secret_key_path() -> str:
    config = Config()
    config.ensure_dirs()
    return str(config.data_dir / ".secret_key")


def _get_secret_key() -> bytes:
    """Read or create the HMAC secret key file (used to sign session cookies)."""
    path = _secret_key_path()
    try:
        with open(path, encoding="utf8") as f:
            key = bytes.fromhex(f.read().strip())
        os.chmod(path, SECRET_KEY_FILE_MODE)
        return key
    except FileNotFoundError:
        key = secrets.token_bytes(32)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, SECRET_KEY_FILE_MODE)
        except FileExistsError:
            with open(path, encoding="utf8") as f:
                return bytes.fromhex(f.read().strip())
        with os.fdopen(fd, "w", encoding="utf8") as f:
            f.write(key.hex())
        return key


def create_session_token(email: str) -> str:
    """Sign one fact: which account this browser proved it holds.

    Membership of the team group is deliberately *not* in here. It is a grant,
    it changes in pocket-id, and a copy in a 30-day cookie would go on opening
    every zaak long after the directory withdrew it.
    """
    payload = json.dumps({"ts": int(time.time()), "email": email})
    payload_b64 = base64.urlsafe_b64encode(payload.encode()).decode()
    sig = hmac.new(_get_secret_key(), payload_b64.encode(), hashlib.sha256).hexdigest()
    return f"{payload_b64}:{sig}"


def verify_session_token(token: str) -> dict[str, Any] | None:
    """Verify the signed session token; return {email} or None."""
    try:
        payload_b64, sig = token.split(":", 1)
    except (ValueError, AttributeError):
        return None

    expected = hmac.new(_get_secret_key(), payload_b64.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None

    try:
        data = json.loads(base64.urlsafe_b64decode(payload_b64.encode()).decode())
        if time.time() - int(data["ts"]) > TOKEN_MAX_AGE:
            return None
        return {"email": str(data.get("email", ""))}
    except Exception:
        return None


def create_state_cookie(state: str, code_verifier: str) -> str:
    """Return a signed cookie value encoding OIDC state + PKCE verifier."""
    payload = json.dumps({"s": state, "cv": code_verifier, "ts": int(time.time())})
    sig = hmac.new(_get_secret_key(), payload.encode(), hashlib.sha256).hexdigest()
    combined = f"{payload}|{sig}"
    return base64.urlsafe_b64encode(combined.encode()).decode()


def verify_state_cookie(cookie_value: str, state: str) -> str | None:
    """Verify signed state cookie; return the PKCE code_verifier or None if invalid."""
    try:
        decoded = base64.urlsafe_b64decode(cookie_value.encode()).decode()
        payload_str, sig = decoded.rsplit("|", 1)
        expected = hmac.new(_get_secret_key(), payload_str.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        data = json.loads(payload_str)
        if time.time() - data["ts"] > STATE_MAX_AGE:
            return None
        if data["s"] != state:
            return None
        return str(data["cv"])
    except Exception:
        return None


def create_profile_cookie(claims: dict[str, Any]) -> str:
    """Base64url-encode display fields from OIDC claims (unsigned, display-only)."""
    payload = {
        "name": claims.get("name", ""),
        "email": claims.get("email", ""),
        "picture": claims.get("picture", ""),
    }
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()


def set_session_cookies(response: Any, claims: dict[str, Any], secure: bool) -> None:
    """Attach session + profile cookies to an existing response."""
    response.set_cookie(
        COOKIE_NAME,
        create_session_token(claims.get("email", "")),
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=secure,
    )
    response.set_cookie(
        PROFILE_COOKIE_NAME,
        create_profile_cookie(claims),
        max_age=COOKIE_MAX_AGE,
        httponly=False,
        samesite="lax",
        secure=secure,
    )


def read_profile_cookie(value: str) -> dict[str, Any] | None:
    """Decode the profile cookie; return a dict or None on error."""
    try:
        return dict(json.loads(base64.urlsafe_b64decode(value.encode()).decode()))
    except Exception:
        return None
