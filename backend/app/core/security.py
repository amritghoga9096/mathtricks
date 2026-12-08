"""Security primitives: Argon2id passwords, JWT tokens, opaque token hashing,
AES-256-GCM secret encryption (Secrets Vault pattern, spec §13)."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings
from app.core.exceptions import AppError

# --- Password hashing (Argon2id — spec §10, never plaintext) ---

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _ph.check_needs_rehash(password_hash)
    except (InvalidHashError, VerificationError):
        return True


# --- JWT access tokens ---

ISSUER = "mathtricks"
AUDIENCE = "mathtricks"


def _base_claims(user_id: str, typ: str, minutes: int) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "sub": user_id,
        "typ": typ,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }


def create_access_token(user_id: str, session_id: str) -> str:
    settings = get_settings()
    claims = _base_claims(user_id, "access", settings.access_token_expire_minutes)
    claims["sid"] = session_id
    return jwt.encode(claims, settings.secret_key, algorithm="HS256")


def create_mfa_pending_token(user_id: str) -> str:
    settings = get_settings()
    claims = _base_claims(user_id, "mfa_pending", settings.mfa_pending_expire_minutes)
    return jwt.encode(claims, settings.secret_key, algorithm="HS256")


def decode_token(token: str, expected_type: str) -> dict:
    """Decode + validate signature/issuer/audience/expiry/typ.

    Raises AppError(401) on any failure — never leaks why to clients.
    """
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp", "iat", "sub", "typ", "iss", "aud"]},
        )
    except jwt.PyJWTError:
        raise AppError(401, "unauthorized", "Invalid or expired token") from None
    if claims.get("typ") != expected_type:
        raise AppError(401, "unauthorized", "Invalid or expired token")
    return claims


# --- Opaque tokens (refresh tokens, email/reset tokens): hashed at rest ---

def generate_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# --- AES-256-GCM encryption for recoverable secrets (MFA seeds, vault) ---
# Master key = SHA-256(secret_key) from environment — never in the database.

def _encryption_key() -> bytes:
    return hashlib.sha256(get_settings().secret_key.encode("utf-8")).digest()


def encrypt_secret(plaintext: str) -> tuple[bytes, bytes]:
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(_encryption_key()).encrypt(nonce, plaintext.encode("utf-8"), None)
    return ciphertext, nonce


def decrypt_secret(ciphertext: bytes, nonce: bytes) -> str:
    try:
        return AESGCM(_encryption_key()).decrypt(nonce, ciphertext, None).decode("utf-8")
    except Exception:
        raise AppError(500, "internal_error", "An unexpected error occurred") from None
