"""Google Sign-In server-side verification (spec §10).

Verifies RS256 ID tokens against Google's JWKS with aud/iss/exp checks.
The JWKS fetcher is injectable for tests (real crypto, test keys).
"""

import json
import logging
import time

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm

from app.core.config import get_settings
from app.core.exceptions import AppError

logger = logging.getLogger("app.google_auth")

JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}
_JWKS_TTL_SECONDS = 300

_cache: dict = {"keys": {}, "fetched_at": 0.0}


def _default_fetcher() -> dict:
    response = httpx.get(JWKS_URL, timeout=10.0)
    response.raise_for_status()
    return response.json()


_fetcher = _default_fetcher


def set_jwks_fetcher(fn) -> None:  # test injection point
    global _fetcher
    _fetcher = fn


def _get_keys(force_refresh: bool = False) -> dict[str, object]:
    now = time.monotonic()
    if force_refresh or now - _cache["fetched_at"] > _JWKS_TTL_SECONDS:
        jwks = _fetcher()
        _cache["keys"] = {
            jwk["kid"]: RSAAlgorithm.from_jwk(json.dumps(jwk))
            for jwk in jwks.get("keys", [])
        }
        _cache["fetched_at"] = now
    return _cache["keys"]


def clear_cache() -> None:
    _cache["keys"] = {}
    _cache["fetched_at"] = 0.0


def verify_google_id_token(id_token: str) -> dict:
    """Returns the verified claims payload or raises AppError(401)."""
    settings = get_settings()
    client_ids = [c.strip() for c in settings.google_client_ids.split(",") if c.strip()]
    if not client_ids:
        raise AppError(
            503, "google_auth_not_configured", "Google sign-in is not configured"
        )

    try:
        header = jwt.get_unverified_header(id_token)
    except jwt.PyJWTError:
        raise AppError(401, "unauthorized", "Invalid Google token") from None

    kid = header.get("kid")
    keys = _get_keys()
    key = keys.get(kid)
    if key is None:
        keys = _get_keys(force_refresh=True)
        key = keys.get(kid)
    if key is None:
        raise AppError(401, "unauthorized", "Invalid Google token")

    try:
        claims = jwt.decode(
            id_token,
            key,
            algorithms=["RS256"],
            audience=client_ids if len(client_ids) > 1 else client_ids[0],
            options={"require": ["exp", "iat", "sub", "iss", "aud", "email"]},
        )
    except jwt.PyJWTError:
        raise AppError(401, "unauthorized", "Invalid Google token") from None

    if claims["iss"] not in GOOGLE_ISSUERS:
        raise AppError(401, "unauthorized", "Invalid Google token")
    return claims
