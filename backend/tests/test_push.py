"""Device token registration — D-172 (FCM)."""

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
