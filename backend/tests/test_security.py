"""Security primitives: passwords, JWT, opaque tokens, AES-GCM."""

import time
import uuid
from datetime import datetime, timezone

import jwt
import pytest

from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    create_mfa_pending_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    hash_opaque_token,
    hash_password,
    verify_password,
)


def test_password_hash_and_verify():
    h = hash_password("Correct-Horse-9!")
    assert h != "Correct-Horse-9!"
    assert verify_password(h, "Correct-Horse-9!")
    assert not verify_password(h, "wrong-password")


def test_password_verify_rejects_garbage_hash():
    assert verify_password("not-a-hash", "anything") is False


def test_access_token_roundtrip():
    uid = str(uuid.uuid4())
    sid = str(uuid.uuid4())
    token = create_access_token(uid, sid)
    claims = decode_token(token, expected_type="access")
    assert claims["sub"] == uid
    assert claims["sid"] == sid


def test_token_type_mismatch_rejected():
    mfa = create_mfa_pending_token(str(uuid.uuid4()))
    with pytest.raises(AppError) as exc:
        decode_token(mfa, expected_type="access")
    assert exc.value.status_code == 401


def test_expired_token_rejected():
    settings_claims = {
        "sub": str(uuid.uuid4()),
        "typ": "access",
        "iss": "mathtricks",
        "aud": "mathtricks",
        "iat": int(time.time()) - 7200,
        "exp": int(time.time()) - 3600,
    }
    import app.core.security as sec

    token = jwt.encode(settings_claims, sec.get_settings().secret_key, algorithm="HS256")
    with pytest.raises(AppError):
        decode_token(token, expected_type="access")


def test_tampered_token_rejected():
    token = create_access_token(str(uuid.uuid4()), str(uuid.uuid4()))
    tampered = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    with pytest.raises(AppError):
        decode_token(tampered, expected_type="access")


def test_opaque_token_hashing_is_one_way():
    raw = "raw-refresh-token-value"
    h = hash_opaque_token(raw)
    assert h != raw
    assert h == hash_opaque_token(raw)  # deterministic
    assert len(h) == 64


def test_aes_gcm_roundtrip():
    ct, nonce = encrypt_secret("TOTP-SECRET-BASE32")
    assert decrypt_secret(ct, nonce) == "TOTP-SECRET-BASE32"


def test_aes_gcm_tamper_fails():
    ct, nonce = encrypt_secret("secret")
    tampered = bytes([ct[0] ^ 0xFF]) + ct[1:]
    with pytest.raises(AppError):
        decrypt_secret(tampered, nonce)


def test_uuidv7_timestamp_component():
    from app.core.ids import uuid7

    a = uuid7()
    time.sleep(0.005)
    b = uuid7()
    ts_a = int(a.int >> 80)
    ts_b = int(b.int >> 80)
    assert ts_b >= ts_a
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    assert abs(ts_a - now_ms) < 10_000
