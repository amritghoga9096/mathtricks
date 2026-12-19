"""Razorpay REST wrapper (D-171).

Everything that talks to Razorpay lives here so the router stays thin and
tests can monkeypatch `create_order` without touching HMAC verification —
the signature paths are pure and must stay that way (they are the only
trust boundary the webhook has).

Empty settings = payments disabled: `_credentials` raises 503 before any
network call, which is how local and CI run with no keys at all.
"""

from __future__ import annotations

import hashlib
import hmac

import httpx

from app.core.config import get_settings
from app.core.exceptions import AppError

ORDERS_URL = "https://api.razorpay.com/v1/orders"


def _credentials() -> tuple[str, str]:
    settings = get_settings()
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise AppError(
            503, "payments_disabled", "Payments are not configured on this server"
        )
    return settings.razorpay_key_id, settings.razorpay_key_secret


def create_order(
    *, amount_paise: int, currency: str, receipt: str, notes: dict | None = None
) -> dict:
    """POST /v1/orders — returns the gateway payload (has `id`)."""
    key_id, key_secret = _credentials()
    try:
        resp = httpx.post(
            ORDERS_URL,
            auth=(key_id, key_secret),
            json={
                "amount": amount_paise,
                "currency": currency,
                "receipt": receipt,
                "notes": notes or {},
            },
            timeout=10.0,
        )
    except httpx.HTTPError as exc:  # network down — do not 500
        raise AppError(502, "gateway_unreachable", "Payment gateway unreachable") from exc
    if resp.status_code >= 400:
        raise AppError(502, "gateway_error", "Could not create the payment order")
    data = resp.json()
    if not data.get("id"):
        raise AppError(502, "gateway_error", "Payment gateway returned no order id")
    return data


def verify_signature(*, order_id: str, payment_id: str, signature: str) -> bool:
    """HMAC-SHA256(order_id|payment_id, key_secret) — Razorpay's checkout rule."""
    _, key_secret = _credentials()
    expected = hmac.new(
        key_secret.encode(),
        f"{order_id}|{payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def webhook_signature(*, body: bytes, signature: str) -> bool:
    """HMAC-SHA256(raw body, webhook secret). No secret configured = reject."""
    settings = get_settings()
    if not settings.razorpay_webhook_secret or not signature:
        return False
    expected = hmac.new(
        settings.razorpay_webhook_secret.encode(), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
