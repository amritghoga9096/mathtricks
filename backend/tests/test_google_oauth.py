"""Google ID-token verification — real RS256 crypto with test keys."""

import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.modules.auth import google

TEST_CLIENT_ID = "test-client.apps.googleusercontent.com"


@pytest.fixture(scope="module")
def rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key


@pytest.fixture()
def jwks_env(rsa_keypair, monkeypatch):
    from jwt.algorithms import RSAAlgorithm

    pub_jwk = json.loads(RSAAlgorithm.to_jwk(rsa_keypair.public_key()))
    pub_jwk.update({"kid": "test-key-1", "alg": "RS256", "use": "sig"})
    monkeypatch.setattr(google, "_fetcher", lambda: {"keys": [pub_jwk]})
    google.clear_cache()
    monkeypatch.setenv("GOOGLE_CLIENT_IDS", TEST_CLIENT_ID)
    get_settings.cache_clear()
    yield rsa_keypair
    google.clear_cache()
    monkeypatch.delenv("GOOGLE_CLIENT_IDS", raising=False)
    get_settings.cache_clear()


def _mint(private_key, claims: dict, kid: str = "test-key-1") -> str:
    return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": kid})


def _claims(**overrides) -> dict:
    now = int(time.time())
    base = {
        "sub": "google-user-123",
        "email": "learner@example.com",
        "email_verified": True,
        "name": "Test Learner",
        "iss": "https://accounts.google.com",
        "aud": TEST_CLIENT_ID,
        "iat": now,
        "exp": now + 3600,
    }
    base.update(overrides)
    return base


def test_valid_token_accepted(jwks_env):
    token = _mint(jwks_env, _claims())
    claims = google.verify_google_id_token(token)
    assert claims["sub"] == "google-user-123"
    assert claims["email"] == "learner@example.com"


def test_wrong_audience_rejected(jwks_env):
    token = _mint(jwks_env, _claims(aud="someone-else.apps.googleusercontent.com"))
    with pytest.raises(AppError) as exc:
        google.verify_google_id_token(token)
    assert exc.value.status_code == 401


def test_wrong_issuer_rejected(jwks_env):
    token = _mint(jwks_env, _claims(iss="https://evil.example.com"))
    with pytest.raises(AppError):
        google.verify_google_id_token(token)


def test_expired_rejected(jwks_env):
    token = _mint(jwks_env, _claims(iat=int(time.time()) - 7200, exp=int(time.time()) - 3600))
    with pytest.raises(AppError):
        google.verify_google_id_token(token)


def test_unknown_kid_rejected(jwks_env):
    token = _mint(jwks_env, _claims(), kid="unknown-key")
    with pytest.raises(AppError):
        google.verify_google_id_token(token)


def test_garbage_token_rejected(jwks_env):
    with pytest.raises(AppError):
        google.verify_google_id_token("not-even-a-jwt")


def test_not_configured_returns_503(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_IDS", "")
    get_settings.cache_clear()
    try:
        token = jwt.encode(
            _claims(), rsa.generate_private_key(public_exponent=65537, key_size=2048),
            algorithm="RS256",
        )
        with pytest.raises(AppError) as exc:
            google.verify_google_id_token(token)
        assert exc.value.status_code == 503
    finally:
        get_settings.cache_clear()
