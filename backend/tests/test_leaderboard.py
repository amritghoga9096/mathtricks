"""Student leaderboard endpoint (Phase 14, D-049/D-050)."""

from datetime import datetime, timedelta, timezone

from app.core.security import hash_password
from app.db.models.gamification import XpLedger
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Stud3nt-Secure-Pass!"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(email: str) -> str:
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, email)
        if user is None:
            user = repo.create_user(
                db,
                email=email,
                password_hash=hash_password(PW),
                display_name=email.split("@")[0],
                email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key="student")
            db.commit()
        return str(user.id)
    finally:
        db.close()


def _api_headers(client, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PW}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _seed_xp(user_id: str, delta: int, *, days_ago: int = 0) -> None:
    db = SessionLocal()
    try:
        db.add(
            XpLedger(
                user_id=user_id,
                delta=delta,
                balance_after=delta,
                reason="practice",
                source_type="session",
                created_at=datetime.now(timezone.utc)
                - timedelta(days=days_ago),
            )
        )
        db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_leaderboard_orders_by_recent_xp_and_hides_old_entries(client):
    # Session-scoped DB: other tests may seed XP too — use dominating
    # deltas so our users are the top entries, and assert relatively.
    a, b, c = (
        _make_user("lb_a@example.com"),
        _make_user("lb_b@example.com"),
        _make_user("lb_c@example.com"),
    )
    _seed_xp(a, 50_000)
    _seed_xp(b, 120_000)
    _seed_xp(c, 999_000, days_ago=10)  # outside the 7-day window

    resp = client.get(
        "/api/v1/leaderboard", headers=_api_headers(client, "lb_a@example.com")
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["days"] == 7
    entries = body["entries"]
    names = [e["name"] for e in entries]
    assert "lb_c" not in names  # old XP outside the window
    by_name = {e["name"]: e for e in entries}
    assert by_name["lb_b"]["xp"] == 120_000
    assert by_name["lb_a"]["xp"] == 50_000
    assert by_name["lb_b"]["rank"] < by_name["lb_a"]["rank"]
    assert names[:2] == ["lb_b", "lb_a"]  # both at the very top
    # privacy: no emails or ids in the payload (D-050)
    for entry in entries:
        assert set(entry) == {"rank", "name", "xp"}


def test_leaderboard_requires_auth(client):
    resp = client.get("/api/v1/leaderboard")
    assert resp.status_code == 401


def test_leaderboard_clamps_days_and_limit(client):
    _make_user("lb_clamp@example.com")
    headers = _api_headers(client, "lb_clamp@example.com")

    resp = client.get("/api/v1/leaderboard?days=999&limit=999", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["days"] == 30  # clamped

    resp = client.get("/api/v1/leaderboard?days=0&limit=0", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["days"] == 1
    assert isinstance(body["entries"], list)


def test_new_user_without_xp_is_not_listed(client):
    # Session-scoped DB may hold other tests' entries — assert THIS user
    # (zero XP) never appears.
    _make_user("lb_empty@example.com")
    resp = client.get(
        "/api/v1/leaderboard", headers=_api_headers(client, "lb_empty@example.com")
    )
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["entries"], list)
    assert all(e["name"] != "lb_empty" for e in body["entries"])
