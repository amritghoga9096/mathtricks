"""Device token registration — D-172 (FCM)."""

import json

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Push-Register-Pass!"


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


def test_register_requires_auth(client) -> None:
    r = client.post(
        "/api/v1/push/register", json={"token": "t1", "platform": "android"}
    )
    assert r.status_code in (401, 403)


def test_register_upserts_by_token(client) -> None:
    email = "push-reg@example.com"
    _make_user(email)
    h = _api_headers(client, email)
    # first registration creates
    r = client.post(
        "/api/v1/push/register",
        json={"token": "dev-token-1", "platform": "android"},
        headers=h,
    )
    assert r.status_code == 200, r.text
    # same token again = idempotent upsert (no unique violation)
    r2 = client.post(
        "/api/v1/push/register",
        json={"token": "dev-token-1", "platform": "android"},
        headers=h,
    )
    assert r2.status_code == 200, r2.text
    # empty token rejected
    r3 = client.post("/api/v1/push/register", json={"token": ""}, headers=h)
    assert r3.status_code == 400


# ---------------------------------------------------------------------------
# Test-push endpoint + sender posture (D-172b)
# ---------------------------------------------------------------------------


def test_push_test_disabled_without_key(client) -> None:
    """Default settings = push disabled, no network, clean 503."""
    email = "push-test-off@example.com"
    _make_user(email)
    h = _api_headers(client, email)
    r = client.post("/api/v1/push/test", headers=h)
    assert r.status_code == 503, r.text
    assert r.json()["error"]["code"] == "push_disabled"


def test_push_test_sends_when_configured(client, monkeypatch) -> None:
    import base64

    from app.core.config import get_settings
    from app.modules.notifications import fcm

    creds = base64.b64encode(
        json.dumps(
            {
                "client_email": "fake@demo.iam.gserviceaccount.com",
                "private_key": "not-a-real-key",
            }
        ).encode()
    ).decode()
    monkeypatch.setenv("FCM_PROJECT_ID", "demo-project")
    monkeypatch.setenv("FCM_SERVICE_ACCOUNT_B64", creds)
    get_settings.cache_clear()

    # register a device for this user
    email = "push-test-on@example.com"
    _make_user(email)
    h = _api_headers(client, email)
    r = client.post(
        "/api/v1/push/register",
        json={"token": "test-device-token", "platform": "android"},
        headers=h,
    )
    assert r.status_code == 200, r.text

    # the real sender never runs: no OAuth, no FCM, no network
    seen: list[str] = []
    seen_data: list = []

    def _fake_send(creds_arg, token, title, body, data=None):
        seen.append(token)
        seen_data.append(data)
        return "ok"

    monkeypatch.setattr(fcm, "send_to_token", _fake_send)
    try:
        r = client.post("/api/v1/push/test", headers=h)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["sent"] == 1
        assert body["devices"] == 1
        assert seen == ["test-device-token"]
        # D-175: the test push carries its tap destination
        assert seen_data and seen_data[0]["route"] == "/" 
    finally:
        monkeypatch.delenv("FCM_PROJECT_ID", raising=False)
        monkeypatch.delenv("FCM_SERVICE_ACCOUNT_B64", raising=False)
        get_settings.cache_clear()
