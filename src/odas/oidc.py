"""The OIDC login with pocket-id: discovery, PKCE, code exchange and token checks."""

from __future__ import annotations

import base64
import hashlib
import secrets
from typing import Any
from urllib.parse import urlencode

import httpx2 as httpx
from joserfc import jwt as joserfc_jwt
from joserfc.jwk import KeySet


def is_team_member(groups: list[str], group_team: str) -> bool:
    """Is this OIDC groups claim the team group? Everyone else gets in per zaak."""
    return group_team in groups


def pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) for PKCE S256."""
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    return verifier, challenge


async def get_oidc_config(issuer: str) -> dict[str, Any]:
    """Read once per login. Held state would survive a key rotation and break it."""
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{issuer}/.well-known/openid-configuration")
        r.raise_for_status()
        return dict(r.json())


async def get_jwks(jwks_uri: str) -> dict[str, Any]:
    async with httpx.AsyncClient() as client:
        r = await client.get(jwks_uri)
        r.raise_for_status()
        return dict(r.json())


def build_auth_url(
    authorization_endpoint: str,
    client_id: str,
    redirect_uri: str,
    state: str,
    code_challenge: str,
) -> str:
    params = urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": "openid profile email groups",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
    )
    return f"{authorization_endpoint}?{params}"


async def exchange_code(
    token_endpoint: str,
    client_id: str,
    client_secret: str,
    code: str,
    redirect_uri: str,
    code_verifier: str,
) -> dict[str, Any]:
    async with httpx.AsyncClient() as client:
        r = await client.post(
            token_endpoint,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": client_id,
                "client_secret": client_secret,
                "code_verifier": code_verifier,
            },
        )
        r.raise_for_status()
        return r.json()  # type: ignore[no-any-return]


def verify_id_token(
    id_token: str,
    jwks_data: dict[str, Any],
    client_id: str,
    issuer: str,
) -> dict[str, Any]:
    """Decode and verify the OIDC ID token; return the claims dict."""
    key_set = KeySet.import_key_set(jwks_data)  # type: ignore[arg-type]
    token = joserfc_jwt.decode(id_token, key_set)
    claims = token.claims
    if claims.get("iss") != issuer:
        raise ValueError(f"Invalid issuer: {claims.get('iss')!r}")
    aud = claims.get("aud")
    if isinstance(aud, list):
        if client_id not in aud:
            raise ValueError("client_id not in audience")
    elif aud != client_id:
        raise ValueError(f"Invalid audience: {aud!r}")
    return dict(claims)
