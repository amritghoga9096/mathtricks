"""Phase 24 (D-115): rewards were read across tenants.

**The defect.** Every table `rewards_payload` reads carries
`organization_id` — `xp_ledger`, `coin_ledger`, `badges`, `achievements` — and
none of the queries used it. `last_balance` filtered on `user_id` alone and
ordered by `created_at DESC`, so the **globally newest** ledger row won.

What a student saw, having earned 100 XP in school A and 7 in school B:

    active tenant A : xp=7   coins=3
    active tenant B : xp=7   coins=3
    no tenant       : xp=7   coins=3

Their own balance — from the wrong school. It is not another user's data, so it
is not a cross-user leak; it is the user's own rewards, mis-attributed, with the
school they were earned in silently replaced by whichever row was written last.
School A's badge also appeared inside school B.

**Why this is separate from D-114.** D-114 disclosed other schools' *titles*.
This shows the user a *number* that is wrong and unlabelled — nothing on screen
says "this is school B's XP". A wrong balance is worse for the person than a
foreign level name, and it survives every test that only checks "did I get a
number back".

**The pattern, seventh time.** `leaderboard` in the same module already scoped
its XP query by tenant; `rewards_payload` three functions above it did not. The
rule was understood and applied to one half of a pair.
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.db.models.gamification import (
    Achievement,
    Badge,
    CoinLedger,
    UserAchievement,
    UserBadge,
    XpLedger,
)
from app.db.session import SessionLocal
from app.main import create_app
from tests.conftest import requires_db
from tests.test_sync_batch_tenant import _login, _school, _student_in

pytestmark = requires_db


def _seed(org, user_id, *, xp: int, coins: int) -> None:
    db = SessionLocal()
    try:
        db.add(
            XpLedger(
                user_id=user_id,
                organization_id=org,
                delta=xp,
                balance_after=xp,
                reason="practice",
                source_type="session",
            )
        )
        db.add(
            CoinLedger(
                user_id=user_id,
                organization_id=org,
                delta=coins,
                balance_after=coins,
                reason="practice",
                source_type="session",
            )
        )
        db.commit()
    finally:
        db.close()


def _badge(org, user_id, name: str) -> str:
    db = SessionLocal()
    try:
        badge = Badge(
            key=f"b-{uuid.uuid4().hex[:8]}",
            name=name,
            description="test",
            tier=1,
            organization_id=org,
        )
        db.add(badge)
        db.flush()
        db.add(UserBadge(user_id=user_id, badge_id=badge.id))
        db.commit()
        return badge.key
    finally:
        db.close()


def _rewards(client, token, org=None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if org is not None:
        headers["X-Organization-Id"] = str(org)
    resp = client.get("/api/v1/me/rewards", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_balance_is_the_one_earned_in_the_active_tenant():
    """The decisive case: A holds 100, B holds 7, and B's row is newer."""
    org_a, _, _ = _school()
    org_b, _, _ = _school()
    user_id, email = _student_in(org_a, org_b)

    _seed(org_a, user_id, xp=100, coins=50)
    _seed(org_b, user_id, xp=7, coins=3)  # written last on purpose

    client = TestClient(create_app())
    token = _login(client, email)

    as_a = _rewards(client, token, org_a)
    assert as_a["xp_balance"] == 100, (
        "acting as A must show A's balance, not the newest row overall"
    )
    assert as_a["coin_balance"] == 50

    as_b = _rewards(client, token, org_b)
    assert as_b["xp_balance"] == 7
    assert as_b["coin_balance"] == 3


def test_a_badge_from_one_school_does_not_appear_in_another():
    org_a, _, _ = _school()
    org_b, _, _ = _school()
    user_id, email = _student_in(org_a, org_b)

    a_badge = _badge(org_a, user_id, "A-only")
    platform_badge = _badge(None, user_id, "Platform")

    client = TestClient(create_app())
    token = _login(client, email)

    keys_a = {b["key"] for b in _rewards(client, token, org_a)["badges"]}
    keys_b = {b["key"] for b in _rewards(client, token, org_b)["badges"]}

    assert a_badge in keys_a
    assert a_badge not in keys_b, "school A's badge leaked into school B"
    assert platform_badge in keys_a and platform_badge in keys_b, (
        "platform badges are everyone's and must stay visible in every tenant"
    )


def test_platform_view_shows_platform_rewards_only():
    """Two memberships, no header -> platform view (see D-114 note)."""
    org_a, _, _ = _school()
    org_other, _, _ = _school()
    user_id, email = _student_in(org_a, org_other)
    # Platform row seeded FIRST, school row second, so that a
    # "newest row wins" implementation returns 100 and fails. Seeding them the
    # other way round made this test pass either way — an assertion the setup
    # satisfied, which is the exact mistake this phase keeps finding.
    _seed(None, user_id, xp=5, coins=1)
    _seed(org_a, user_id, xp=100, coins=50)

    client = TestClient(create_app())
    token = _login(client, email)

    body = _rewards(client, token, None)
    assert body["xp_balance"] == 5
    assert body["coin_balance"] == 1


def test_sync_changes_reports_the_same_tenant_scoped_rewards():
    """The other endpoint that serves rewards; it must not disagree."""
    org_a, _, _ = _school()
    org_b, _, _ = _school()
    user_id, email = _student_in(org_a, org_b)
    _seed(org_a, user_id, xp=100, coins=50)
    _seed(org_b, user_id, xp=7, coins=3)

    client = TestClient(create_app())
    token = _login(client, email)

    resp = client.get(
        "/api/v1/sync/changes",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Organization-Id": str(org_a),
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["rewards"]["xp_balance"] == 100

    direct = _rewards(client, token, org_a)
    assert resp.json()["rewards"] == direct, (
        "the two endpoints must agree; a client that reads only one would be lied to"
    )


def test_achievements_are_scoped_like_badges():
    org_a, _, _ = _school()
    org_b, _, _ = _school()
    user_id, email = _student_in(org_a, org_b)

    db = SessionLocal()
    try:
        ach = Achievement(
            key=f"a-{uuid.uuid4().hex[:8]}",
            name="A achievement",
            description="test",
            tier=1,
            organization_id=org_a,
        )
        db.add(ach)
        db.flush()
        db.add(UserAchievement(user_id=user_id, achievement_id=ach.id))
        db.commit()
        key = ach.key
    finally:
        db.close()

    client = TestClient(create_app())
    token = _login(client, email)

    keys_a = {a["key"] for a in _rewards(client, token, org_a)["achievements"]}
    keys_b = {a["key"] for a in _rewards(client, token, org_b)["achievements"]}
    assert key in keys_a
    assert key not in keys_b
