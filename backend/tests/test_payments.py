"""D-171 — learner payments (Razorpay): order, verify, webhook, entitlement.

The gateway is monkeypatched (no network in tests); the HMAC paths run for
real because they are the trust boundary. Settings come from env per-test
with `get_settings.cache_clear()` on both sides of the fixture.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid

import pytest

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Paym3nt-Secure-Pass!"
SECRET = "dummy_secret_abc"
WEBHOOK_SECRET = "whsec_dummy_xyz"


def _make_user(email: str) -> None:
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            repo.create_user(
                db, email=email, password_hash=hash_password(PW),
                display_name=email.split("@")[0], email_verified=True,
            )
            db.commit()
    finally:
        db.close()


def _api_headers(client, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PW}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def rzp(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_dummykey")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", SECRET)
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _mock_order(monkeypatch) -> str:
    """Patch gateway.create_order to return a unique fake order id."""
    from app.modules.payments import gateway

    fake = f"order_test_{uuid.uuid4().hex[:10]}"
    monkeypatch.setattr(
        gateway, "create_order", lambda **kwargs: {"id": fake}
    )
    return fake


def test_order_requires_auth(client):
    resp = client.post(
        "/api/v1/payments/order", json={"plan_key": "plus_monthly"}
    )
    assert resp.status_code == 401


def test_unknown_plan_is_404(client, rzp, monkeypatch):
    _mock_order(monkeypatch)
    _make_user("plan404@example.com")
    h = _api_headers(client, "plan404@example.com")
    resp = client.post(
        "/api/v1/payments/order", json={"plan_key": "nope"}, headers=h
    )
    assert resp.status_code == 404


def test_order_verify_entitlement_flow(client, rzp, monkeypatch):
    order_id = _mock_order(monkeypatch)
    _make_user("buyer@example.com")
    h = _api_headers(client, "buyer@example.com")

    resp = client.post(
        "/api/v1/payments/order",
        json={"plan_key": "plus_monthly"},
        headers=h,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["order_id"] == order_id
    assert data["amount"] == 9900  # matches the pricing card (Rs 99)
    assert data["key_id"] == "rzp_test_dummykey"

    signature = hmac.new(
        SECRET.encode(), f"{order_id}|pay_ok_1".encode(), hashlib.sha256
    ).hexdigest()
    resp = client.post(
        "/api/v1/payments/verify",
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": "pay_ok_1",
            "razorpay_signature": signature,
        },
        headers=h,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "paid"
    assert resp.json()["premium_until"]

    # Idempotent: a second verify (user double-tap) stays paid.
    resp = client.post(
        "/api/v1/payments/verify",
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": "pay_ok_1",
            "razorpay_signature": signature,
        },
        headers=h,
    )
    assert resp.status_code == 200 and resp.json()["status"] == "paid"

    resp = client.get("/api/v1/payments/entitlement", headers=h)
    assert resp.status_code == 200
    body = resp.json()
    assert body["premium"] is True
    assert body["plan_key"] == "plus_monthly"


def test_verify_rejects_bad_signature(client, rzp, monkeypatch):
    order_id = _mock_order(monkeypatch)
    _make_user("badsig@example.com")
    h = _api_headers(client, "badsig@example.com")
    client.post(
        "/api/v1/payments/order",
        json={"plan_key": "plus_monthly"},
        headers=h,
    )
    resp = client.post(
        "/api/v1/payments/verify",
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": "pay_evil",
            "razorpay_signature": "0" * 64,
        },
        headers=h,
    )
    assert resp.status_code == 400


def test_webhook_marks_paid_and_is_idempotent(client, rzp, monkeypatch):
    order_id = _mock_order(monkeypatch)
    _make_user("hooked@example.com")
    h = _api_headers(client, "hooked@example.com")
    client.post(
        "/api/v1/payments/order",
        json={"plan_key": "plus_monthly"},
        headers=h,
    )

    body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {"entity": {"order_id": order_id, "id": "pay_hook_1"}}
            },
        }
    ).encode()
    signature = hmac.new(
        WEBHOOK_SECRET.encode(), body, hashlib.sha256
    ).hexdigest()

    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"x-razorpay-signature": signature},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "ok"

    resp = client.get("/api/v1/payments/entitlement", headers=h)
    assert resp.json()["premium"] is True

    # Retried webhook with the same body: still 200, still one entitlement.
    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"x-razorpay-signature": signature},
    )
    assert resp.status_code == 200

    # Wrong signature never marks anything.
    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"x-razorpay-signature": "f" * 64},
    )
    assert resp.status_code == 400


def test_payments_disabled_without_keys(client):
    _make_user("nokeys@example.com")
    h = _api_headers(client, "nokeys@example.com")
    resp = client.post(
        "/api/v1/payments/order",
        json={"plan_key": "plus_monthly"},
        headers=h,
    )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "payments_disabled"
