"""Phase 8 — Core Rewards / Gamification (D-032, D-033).

Ledger integrity + duplicate-reward gate (phase gate), level reward
crediting, streaks (server date), badge/achievement evaluation,
admin CRUD + gating. Real PostgreSQL.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import func, select

from app.core.security import hash_password
from app.db.models.auth import AuditLog
from app.db.models.gamification import (
    Badge,
    CoinLedger,
    UserBadge,
    UserStreak,
    XpLedger,
)
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from app.modules.gamification import service as gam
from tests.conftest import requires_db

pytestmark = requires_db

TEACHER_PW = "Teach3r-Secure-Pass!"
MANAGER_PW = "Manage3r-Secure-Pass!"
STUDENT_PW = "Stud3nt-Secure-Pass!"

_CTX = SimpleNamespace(ip="test", user_agent="pytest", request_id="phase8")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(email: str, password: str, role: str) -> None:
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            user = repo.create_user(
                db, email=email, password_hash=hash_password(password),
                display_name=email.split("@")[0], email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key=role)
            db.commit()
    finally:
        db.close()


def _ui_login(client, email: str, password: str):
    return client.post(
        "/admin/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def _teacher_login(client) -> None:
    _make_user("gteacher@example.com", TEACHER_PW, "teacher")
    resp = _ui_login(client, "gteacher@example.com", TEACHER_PW)
    assert resp.status_code == 303, resp.text


def _api_headers(client, email: str, password: str) -> dict:
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _mk_node(client, title: str, slug: str) -> str:
    resp = client.post(
        "/admin/content/new",
        data={"title": title, "slug": slug},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    return resp.headers["location"].rsplit("/", 1)[-1]


def _mk_question(client, node_id: str, statement: str, answer: str) -> str:
    resp = client.post(
        "/admin/questions/new",
        data={"node_id": node_id, "qtype": "numeric",
              "statement": statement, "answer": answer,
              "options": "", "marks": "1"},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    loc = resp.headers["location"]
    assert "error=" not in loc, loc
    return loc.rsplit("/", 1)[-1]


def _publish(client, path: str) -> None:
    assert client.post(path, follow_redirects=False).status_code == 303


def _seed_node(client, title: str, slug: str, count: int) -> tuple[str, list]:
    node_id = _mk_node(client, title, slug)
    qids = [
        _mk_question(client, node_id, f"What is {i}+{i}?", str(i + i))
        for i in range(1, count + 1)
    ]
    _publish(client, f"/admin/content/{node_id}/publish")
    for qid in qids:
        _publish(client, f"/admin/questions/{qid}/publish")
    return node_id, qids


def _mk_level(client, node_id: str, name: str, **fields) -> str:
    data: dict = {
        "node_id": node_id, "name": name, "question_count": "2",
        "min_accuracy_pct": "50", "min_passing_score": "1",
        "required_attempts": "1", "unlock_mode": "always",
        "availability": "always", "display_order": "0",
        "xp_reward": "0", "coin_reward": "0",
    }
    data.update(fields)
    resp = client.post(
        "/admin/levels/new", data=data, follow_redirects=False
    )
    assert resp.status_code == 303, resp.text
    loc = resp.headers["location"]
    assert "error=" not in loc, loc
    return loc.rsplit("/", 1)[-1]


def _play_level(client, headers, level_id: str, qids: list,
                correct: int = 99) -> dict:
    """Start, answer all (first `correct` right), complete."""
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": level_id}, headers=headers,
    )
    assert resp.status_code == 201, resp.text
    sid = resp.json()["id"]
    for i, qid in enumerate(qids):
        value = str(2 * (i + 1)) if i < correct else "999"
        r = client.post(
            f"/api/v1/progress/sessions/{sid}/answer",
            json={"question_id": qid, "answer": value,
                  "event_id": str(uuid.uuid4())},
            headers=headers,
        )
        assert r.status_code == 200, r.text
    done = client.post(
        f"/api/v1/progress/sessions/{sid}/complete", headers=headers
    )
    assert done.status_code == 200, done.text
    return done.json()


def _ledger_rows(model, user_email: str):
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, user_email)
        rows = list(
            db.execute(
                select(model).where(model.user_id == user.id)
                .order_by(model.created_at)
            ).scalars().all()
        )
        return rows
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Level rewards — credited once, ledger integrity (duplicate-reward gate)
# ---------------------------------------------------------------------------


def test_level_rewards_credited_exactly_once(client):
    _teacher_login(client)
    node_id, qids = _seed_node(client, "Rew", "rew-node", 2)
    level_id = _mk_level(client, node_id, "Reward Level",
                         question_count="2", xp_reward="50",
                         coin_reward="10")
    _publish(client, f"/admin/levels/{level_id}/publish")

    _make_user("gstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "gstudent@example.com", STUDENT_PW)

    done = _play_level(client, headers, level_id, qids, correct=2)
    assert done["rewards"]["xp_awarded"] == 50
    assert done["rewards"]["coin_awarded"] == 10
    assert done["rewards"]["duplicate"] is False

    xp_rows = _ledger_rows(XpLedger, "gstudent@example.com")
    coin_rows = _ledger_rows(CoinLedger, "gstudent@example.com")
    assert len(xp_rows) == 1 and len(coin_rows) == 1
    assert xp_rows[0].reason == "level_complete"
    assert xp_rows[0].source_type == "session"
    assert xp_rows[0].delta == 50 and xp_rows[0].balance_after == 50
    assert coin_rows[0].delta == 10 and coin_rows[0].balance_after == 10
    assert xp_rows[0].event_id is not None

    # idempotent replay of the reward function → no double credit
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "gstudent@example.com")
        from app.db.models.progress import Level, PracticeSession

        level = db.get(Level, uuid.UUID(level_id))
        session = db.execute(
            select(PracticeSession).where(
                PracticeSession.user_id == user.id
            )
        ).scalars().first()
        again = gam.award_level_rewards(db, level, session)
        assert again["duplicate"] is True
        db.commit()
    finally:
        db.close()

    assert len(_ledger_rows(XpLedger, "gstudent@example.com")) == 1
    assert len(_ledger_rows(CoinLedger, "gstudent@example.com")) == 1

    # balances via app API
    resp = client.get("/api/v1/me/rewards", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["xp_balance"] == 50
    assert body["coin_balance"] == 10

    # ledger integrity: sum(delta) == balance_after
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "gstudent@example.com")
        total = db.execute(
            select(func.coalesce(func.sum(XpLedger.delta), 0)).where(
                XpLedger.user_id == user.id
            )
        ).scalar()
        assert total == 50
    finally:
        db.close()


def test_award_service_idempotency_and_validation():
    _make_user("gsvc@example.com", STUDENT_PW, "student")
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "gsvc@example.com")
        event = uuid.uuid4()

        first = gam.award_xp(
            db, user.id, 25, reason="practice", source_type="session",
            event_id=event,
        )
        db.commit()
        assert first is not None and first.balance_after == 25

        # same event_id → None (no row)
        dup = gam.award_xp(
            db, user.id, 25, reason="practice", source_type="session",
            event_id=event,
        )
        db.commit()
        assert dup is None

        # XP must be positive; unknown reason rejected
        import pytest as _pytest

        from app.core.exceptions import AppError

        with _pytest.raises(AppError):
            gam.award_xp(db, user.id, -5, reason="practice",
                         source_type="session", event_id=uuid.uuid4())
        db.rollback()
        with _pytest.raises(AppError):
            gam.award_xp(db, user.id, 5, reason="bogus",
                         source_type="session", event_id=uuid.uuid4())
        db.rollback()

        # coin spend path exists (purchase) and lowers balance
        spend = gam.award_coins(
            db, user.id, -4, reason="purchase", source_type="admin",
            event_id=uuid.uuid4(),
        )
        assert spend is not None and spend.balance_after == -4
        db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Streaks (server UTC date only)
# ---------------------------------------------------------------------------


def _iso_weeks_between(start, end) -> int:
    """ISO week boundaries crossed from [start] to [end] (Monday-anchored)."""
    def week_start(day):
        year, week, _ = day.isocalendar()
        return datetime.fromisocalendar(year, week, 1).date()

    return (week_start(end) - week_start(start)).days // 7


def test_streaks_update_on_session_completion(client):
    _teacher_login(client)
    node_id, qids = _seed_node(client, "Strk", "strk-node", 1)

    _make_user("gstreak@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "gstreak@example.com", STUDENT_PW)

    # first session ever → daily 1, weekly 1
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "free", "node_id": node_id}, headers=headers,
    )
    sid = resp.json()["id"]
    client.post(
        f"/api/v1/progress/sessions/{sid}/answer",
        json={"question_id": qids[0], "answer": "2",
              "event_id": str(uuid.uuid4())},
        headers=headers,
    )
    client.post(f"/api/v1/progress/sessions/{sid}/complete", headers=headers)

    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "gstreak@example.com")
        streak = db.execute(
            select(UserStreak).where(UserStreak.user_id == user.id)
        ).scalar_one()
        assert streak.current_daily == 1
        assert streak.longest_daily == 1
        assert streak.current_weekly == 1
        assert streak.last_activity_date == datetime.now(
            timezone.utc
        ).date()

        # simulate yesterday → next session continues the daily streak
        today = datetime.now(timezone.utc).date()
        streak.last_activity_date = today - timedelta(days=1)
        streak.current_daily = 3
        streak.current_weekly = 2
        db.commit()
    finally:
        db.close()

    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "free", "node_id": node_id}, headers=headers,
    )
    sid = resp.json()["id"]
    client.post(
        f"/api/v1/progress/sessions/{sid}/answer",
        json={"question_id": qids[0], "answer": "2",
              "event_id": str(uuid.uuid4())},
        headers=headers,
    )
    client.post(f"/api/v1/progress/sessions/{sid}/complete", headers=headers)

    db = SessionLocal()
    try:
        streak = db.execute(
            select(UserStreak).where(UserStreak.user_id == user.id)
        ).scalar_one()
        assert streak.current_daily == 4
        assert streak.longest_daily == 4
        # weekly: yesterday is either same ISO week (unchanged) or the
        # previous ISO week (consecutive → +1)
        prev = today - timedelta(days=1)
        if prev.isocalendar()[:2] == today.isocalendar()[:2]:
            assert streak.current_weekly == 2
        else:
            assert streak.current_weekly == 3

        # gap of 3+ days resets daily (weekly depends on week distance)
        gap_start = today - timedelta(days=10)
        streak.last_activity_date = gap_start
        streak.current_daily = 6
        streak.longest_daily = 6
        db.commit()
    finally:
        db.close()

    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "free", "node_id": node_id}, headers=headers,
    )
    sid = resp.json()["id"]
    client.post(
        f"/api/v1/progress/sessions/{sid}/answer",
        json={"question_id": qids[0], "answer": "2",
              "event_id": str(uuid.uuid4())},
        headers=headers,
    )
    client.post(f"/api/v1/progress/sessions/{sid}/complete", headers=headers)

    db = SessionLocal()
    try:
        streak = db.execute(
            select(UserStreak).where(UserStreak.user_id == user.id)
        ).scalar_one()
        assert streak.current_daily == 1
        assert streak.longest_daily == 6  # history kept
        # D-139: the weekly counter is ISO-week based, so whether a 10-day gap
        # resets it or increments it depends on which day of the week the suite
        # happens to run. `today - 10` crosses two week boundaries when `today`
        # is Mon/Tue/Wed and one when it is Thu-Sun, so a hardcoded `== 1` was
        # green eleven weeks in a row and red on the twelfth -- and the code was
        # right every time. State the expected value from the calendar instead.
        weeks_crossed = _iso_weeks_between(gap_start, today)
        expected_weekly = 1 if weeks_crossed >= 2 else 3
        assert streak.current_weekly == expected_weekly, (
            f"{weeks_crossed} ISO week(s) crossed between {gap_start} and "
            f"{today}; expected {expected_weekly}"
        )
        # same-day repeat does not double count
        streak.last_activity_date = today
        streak.current_daily = 2
        db.commit()
    finally:
        db.close()

    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "free", "node_id": node_id}, headers=headers,
    )
    sid = resp.json()["id"]
    client.post(
        f"/api/v1/progress/sessions/{sid}/answer",
        json={"question_id": qids[0], "answer": "2",
              "event_id": str(uuid.uuid4())},
        headers=headers,
    )
    client.post(f"/api/v1/progress/sessions/{sid}/complete", headers=headers)

    db = SessionLocal()
    try:
        streak = db.execute(
            select(UserStreak).where(UserStreak.user_id == user.id)
        ).scalar_one()
        assert streak.current_daily == 2  # unchanged — same day
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Badges & achievements (server-side conditions, idempotent grants)
# ---------------------------------------------------------------------------


def test_badges_awarded_by_conditions(client):
    _teacher_login(client)
    node_id, qids = _seed_node(client, "Bdg", "bdg-node", 2)
    level_id = _mk_level(client, node_id, "Badge Level",
                         question_count="2", xp_reward="5")
    _publish(client, f"/admin/levels/{level_id}/publish")

    # definitions: live streak badge, live achievement, draft badge,
    # definition-only (empty condition) badge
    def create_badge(key: str, condition: str, status: str) -> None:
        resp = client.post(
            "/admin/badges/new",
            data={"key": key, "name": key, "condition": condition,
                  "status": status, "tier": "1", "display_order": "0"},
            follow_redirects=False,
        )
        assert resp.status_code == 303, resp.text
        assert "error=" not in resp.headers["location"], \
            resp.headers["location"]

    create_badge("streak_one",
                 '{"type": "streak_days", "value": 1}', "published")
    create_badge("rich",
                 '{"type": "xp_total", "value": 5}', "published")
    create_badge("draft_badge",
                 '{"type": "streak_days", "value": 1}', "draft")
    create_badge("definition_only", "{}", "published")

    resp = client.post(
        "/admin/achievements/new",
        data={"key": "first_level", "name": "First level",
              "condition": '{"type": "levels_completed", "value": 1}',
              "status": "published", "tier": "1", "display_order": "0"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "error=" not in resp.headers["location"]

    _make_user("gbadge@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "gbadge@example.com", STUDENT_PW)

    done = _play_level(client, headers, level_id, qids, correct=2)
    new_badges = done["new_badges"]
    # streak=1 ✓, xp 5 ✓, achievement levels_completed=1 ✓
    assert "badge:streak_one" in new_badges
    assert "badge:rich" in new_badges
    assert "achievement:first_level" in new_badges
    assert "badge:draft_badge" not in new_badges       # draft never awards
    assert "badge:definition_only" not in new_badges  # empty condition

    # evaluation is idempotent
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "gbadge@example.com")
        again = gam.evaluate_rewards(db, user.id)
        db.commit()
        assert again == []

        owned = list(
            db.execute(
                select(UserBadge).where(UserBadge.user_id == user.id)
            ).scalars().all()
        )
        assert len(owned) == 2  # streak_one + rich (not draft/empty)
    finally:
        db.close()

    # API shows granted rewards
    resp = client.get("/api/v1/me/rewards", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    keys = {b["key"] for b in body["badges"]}
    assert keys == {"streak_one", "rich"}
    assert body["achievements"][0]["key"] == "first_level"
    assert body["xp_balance"] == 5

    # delete refused once users own the badge
    db = SessionLocal()
    try:
        badge = db.execute(
            select(Badge).where(Badge.key == "streak_one")
        ).scalar_one()
        badge_id = str(badge.id)
    finally:
        db.close()
    resp = client.post(
        f"/admin/badges/{badge_id}/delete", follow_redirects=False
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]


def test_admin_rewards_crud_validation_and_gates(client):
    _teacher_login(client)

    # invalid condition JSON rejected
    resp = client.post(
        "/admin/badges/new",
        data={"key": "bad", "name": "Bad", "condition": "{not json",
              "status": "draft"},
        follow_redirects=False,
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # unknown condition type rejected
    resp = client.post(
        "/admin/badges/new",
        data={"key": "bad2", "name": "Bad2",
              "condition": '{"type": "moon_phase", "value": 1}',
              "status": "draft"},
        follow_redirects=False,
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # valid create + duplicate key rejected
    resp = client.post(
        "/admin/badges/new",
        data={"key": "dup_key", "name": "First",
              "condition": '{"type": "streak_days", "value": 3}',
              "status": "draft"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    loc = resp.headers["location"]
    assert "error=" not in loc and "/admin/badges/" in loc
    badge_id = loc.rsplit("/", 1)[-1].split("?")[0]

    resp = client.post(
        "/admin/badges/new",
        data={"key": "dup_key", "name": "Second",
              "condition": '{"type": "streak_days", "value": 3}',
              "status": "draft"},
        follow_redirects=False,
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # edit + audit trail
    resp = client.post(
        f"/admin/badges/{badge_id}",
        data={"key": "dup_key", "name": "First edited",
              "condition": '{"type": "streak_days", "value": 5}',
              "status": "published"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    db = SessionLocal()
    try:
        badge = db.get(Badge, uuid.UUID(badge_id))
        assert badge.name == "First edited"
        assert badge.condition == {"type": "streak_days", "value": 5}
        assert badge.status == "published"

        actions = [
            row.action
            for row in db.execute(
                select(AuditLog)
                .where(AuditLog.action.like("gamification.%"))
                .order_by(AuditLog.created_at.desc())
                .limit(10)
            ).scalars().all()
        ]
    finally:
        db.close()
    assert "gamification.badge_created" in actions
    assert "gamification.badge_updated" in actions

    # permission gate
    client.cookies.clear()
    _make_user("gmanager@example.com", MANAGER_PW, "manager")
    assert _ui_login(client, "gmanager@example.com", MANAGER_PW).status_code == 303
    resp = client.get("/admin/badges")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"

    # API requires auth
    resp = client.get("/api/v1/me/rewards")
    assert resp.status_code == 401


def test_condition_evaluation_unknown_type_never_awards():
    from app.modules.gamification.validators import (
        evaluate_condition,
        validate_condition,
    )

    # admin input validation
    ok, err = validate_condition('{"type": "streak_days", "value": 7}')
    assert ok == {"type": "streak_days", "value": 7} and err is None
    ok, err = validate_condition('{"type": "moon", "value": 7}')
    assert ok is None and err
    ok, err = validate_condition("{}")
    assert ok == {} and err is None

    # evaluator: unknown type is False even if it slips through
    assert evaluate_condition(
        {"type": "moon_phase", "value": 1},
        streak_daily=99, xp_total=9999, levels_completed=99,
    ) is False
    assert evaluate_condition(
        {"type": "streak_days", "value": 7},
        streak_daily=7, xp_total=0, levels_completed=0,
    ) is True
    assert evaluate_condition(
        {"type": "xp_total", "value": 100},
        streak_daily=0, xp_total=99, levels_completed=0,
    ) is False
    assert evaluate_condition(
        {"type": "levels_completed", "value": 2},
        streak_daily=0, xp_total=0, levels_completed=2,
    ) is True
    assert evaluate_condition(
        None, streak_daily=5, xp_total=5, levels_completed=5,
    ) is False
