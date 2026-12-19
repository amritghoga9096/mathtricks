"""FCM HTTP v1 sender (D-172b).

Disabled by default: empty settings raise 503 before any network call,
exactly like the Razorpay gateway. The service-account key arrives
base64-encoded in one .env line and is decoded in memory only.

Flow: RS256-signed JWT → Google OAuth token (cached ~50 min) →
`projects/{id}/messages:send`. Tokens FCM reports as gone are deleted
from `device_tokens` so the table never accumulates corpses.
"""
import base64
import json
import time

import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.db.models.device import DeviceToken

_TOKEN_URL = "https://oauth2.googleapis.com/token"
_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"

# module-level OAuth cache: (access_token, expires_at_epoch)
_token_cache: tuple[str, float] = ("", 0.0)


def is_configured() -> bool:
    settings = get_settings()
    return bool(settings.fcm_project_id and settings.fcm_service_account_b64)


def _credentials() -> dict:
    settings = get_settings()
    if not settings.fcm_project_id or not settings.fcm_service_account_b64:
        raise AppError(
            503,
            "push_disabled",
            "Push notifications are not configured on this server",
        )
    try:
        raw = base64.b64decode(settings.fcm_service_account_b64)
        creds = json.loads(raw)
        if "client_email" not in creds or "private_key" not in creds:
            raise ValueError("missing keys in service account")
        return {
            "client_email": creds["client_email"],
            "private_key": creds["private_key"],
            "token_uri": creds.get("token_uri", _TOKEN_URL),
            "project_id": settings.fcm_project_id,
        }
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 — any bad key = not configured
        raise AppError(
            503,
            "push_disabled",
            "Push notifications are not configured on this server",
        ) from exc


def _access_token(creds: dict) -> str:
    global _token_cache
    token, expires_at = _token_cache
    if token and time.time() < expires_at - 60:
        return token
    now = int(time.time())
    assertion = jwt.encode(
        {
            "iss": creds["client_email"],
            "scope": _SCOPE,
            "aud": creds["token_uri"],
            "iat": now,
            "exp": now + 3600,
        },
        creds["private_key"],
        algorithm="RS256",
    )
    resp = httpx.post(
        creds["token_uri"],
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        },
        timeout=10.0,
    )
    resp.raise_for_status()
    payload = resp.json()
    _token_cache = (
        payload["access_token"],
        time.time() + float(payload.get("expires_in", 3600)),
    )
    return _token_cache[0]


def send_to_token(
    creds: dict, token: str, title: str, body: str, data: dict | None = None
) -> str:
    """Send one message. Returns 'ok' | 'unregistered' | 'invalid' | 'error'."""
    access = _access_token(creds)
    message: dict = {
        "token": token,
        "notification": {"title": title, "body": body},
        "android": {"priority": "high"},
    }
    if data:
        message["data"] = {str(k): str(v) for k, v in data.items()}
    try:
        resp = httpx.post(
            f"https://fcm.googleapis.com/v1/projects/{creds['project_id']}"
            "/messages:send",
            headers={"Authorization": f"Bearer {access}"},
            json={"message": message},
            timeout=10.0,
        )
    except httpx.HTTPError:
        return "error"
    if resp.status_code == 200:
        return "ok"
    code = ""
    try:
        code = resp.json().get("error", {}).get("status", "")
    except Exception:  # noqa: BLE001
        pass
    if resp.status_code == 404 or code == "NOT_FOUND":
        return "unregistered"
    if resp.status_code == 400:
        return "invalid"
    return "error"


def send_to_user(
    db: Session,
    user_id,
    title: str,
    body: str,
    data: dict | None = None,
) -> dict:
    """Send to every device of one user; prune tokens FCM reports gone."""
    creds = _credentials()
    tokens = db.execute(
        select(DeviceToken).where(DeviceToken.user_id == user_id)
    ).scalars().all()
    sent = failed = pruned = 0
    for row in tokens:
        status = send_to_token(creds, row.token, title, body, data)
        if status == "ok":
            sent += 1
        elif status == "unregistered":
            db.delete(row)
            pruned += 1
        else:
            failed += 1
    db.commit()
    return {"sent": sent, "failed": failed, "pruned": pruned}
