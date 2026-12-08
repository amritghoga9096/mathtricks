"""Phase 9 — Offline Sync Foundation (D-036, D-037).

Contracts from OFFLINE_SYNC_DESIGN §4: idempotent batch ingest,
ATTEMPT replayed through the existing progress+gamification engines,
status watermarks, full-state changes snapshot. Real PostgreSQL.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models.gamification import XpLedger
from app.db.models.progress import (
    Attempt,
    PracticeSession,
    UserLevelProgress,
)
from app.db.models.sync import SyncEvent, SyncState
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from tests.conftest import requires_db

pytestmark = requires_db

TEACHER_PW = "Teach3r-Secure-Pass!"
STUDENT_PW = "Stud3nt-Secure-Pass!"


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


def _teacher_login(client) -> None:
    _make_user("sync_teacher@example.com", TEACHER_PW, "teacher")
    resp = client.post(
        "/admin/login",
        data={"email": "sync_teacher@example.com", "password": TEACHER_PW},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text


def _api_headers(client) -> dict:
    _make_user("sync_student@example.com", STUDENT_PW, "student")
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "sync_student@example.com", "password": STUDENT_PW},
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


def _event(event_id, seq: int, etype: str, payload: dict,
           device: str = "dev-1") -> dict:
    return {
        "event_id": str(event_id),
        "type": etype,
        "seq": seq,
        "client_timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }


def _attempt(session_id, mode: str, question_id: str, answer: str,
             *, level_id=None, node_id=None, complete=False) -> dict:
    return {
        "session": {
            "id": str(session_id),
            "mode": mode,
            "level_id": str(level_id) if level_id else None,
            "node_id": str(node_id) if node_id else None,
            "complete": complete,
        },
        "question_id": str(question_id),
        "answer_raw": answer,
        "time_spent_ms": 1200,
    }


def _sync(client, headers, events: list, device: str = "dev-1"):
    resp = client.post(
        "/api/v1/sync/events",
        json={"device_id": device, "events": events},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _rows(model, **filters):
    db = SessionLocal()
    try:
        stmt = select(model)
        for key, value in filters.items():
            stmt = stmt.where(getattr(model, key) == value)
        return list(db.execute(stmt).scalars().all())
    finally:
        db.close()


# ---------------------------------------------------------------------------
# ATTEMPT ingest: offline session, rewards, idempotency (the gate)
# ---------------------------------------------------------------------------


def test_attempt_ingest_creates_offline_session_and_rewards(client):
    _teacher_login(client)
    node_id, qids = _seed_node(client, "Syn", "syn-node", 2)
    level_id = _mk_level(client, node_id, "Sync Level",
                         question_count="2", xp_reward="20",
                         coin_reward="5")
    _publish(client, f"/admin/levels/{level_id}/publish")
    headers = _api_headers(client)

    session_id = uuid.uuid4()
    events = [
        _event(uuid.uuid4(), 1, "ATTEMPT",
               _attempt(session_id, "level", qids[0], "2",
                        level_id=level_id)),
        _event(uuid.uuid4(), 2, "ATTEMPT",
               _attempt(session_id, "level", qids[1], "4",
                        level_id=level_id, complete=True)),
    ]
    body = _sync(client, headers, events)
    first, second = body["results"]
    assert first["status"] == "processed"
    assert first["result"]["completed"] is False
    assert second["status"] == "processed"
    assert second["result"]["completed"] is True
    assert second["result"]["rewards"]["xp_awarded"] == 20
    assert second["result"]["rewards"]["coin_awarded"] == 5
    assert second["result"]["level_completed"] is True

    # server truth: offline session + attempts (source=offline), streak,
    # level completion — all through the SAME engines as online
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "sync_student@example.com")
        session = db.get(PracticeSession, uuid.UUID(str(first["result"]["session_id"])))
        assert session is not None
        assert session.source == "offline"
        assert session.status == "completed"
        attempts = list(
            db.execute(
                select(Attempt).where(Attempt.session_id == session.id)
            ).scalars().all()
        )
        assert len(attempts) == 2
        assert all(a.source == "offline" for a in attempts)
        assert all(a.is_correct for a in attempts)

        progress = db.execute(
            select(UserLevelProgress).where(
                UserLevelProgress.user_id == user.id
            )
        ).scalars().all()
        assert len(progress) == 1 and progress[0].status == "completed"
    finally:
        db.close()

    # duplicate submission → no double rewards (phase gate)
    body2 = _sync(client, headers, events)
    assert all(r["status"] == "duplicate" for r in body2["results"])
    assert body2["results"][0]["previous_status"] == "processed"
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "sync_student@example.com")
        attempts = db.execute(
            select(Attempt).where(Attempt.user_id == user.id)
        ).scalars().all()
        assert len(attempts) == 2
        xp = db.execute(
            select(XpLedger).where(XpLedger.user_id == user.id)
        ).scalars().all()
        assert len(xp) == 1 and xp[0].delta == 20
    finally:
        db.close()

    resp = client.get("/api/v1/me/rewards", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["xp_balance"] == 20
    assert resp.json()["coin_balance"] == 5


def test_duplicate_event_returns_original_result(client):
    _teacher_login(client)
    node_id, qids = _seed_node(client, "Dup", "dup-node", 1)
    headers = _api_headers(client)

    session_id = uuid.uuid4()
    event_id = uuid.uuid4()
    events = [
        _event(event_id, 1, "ATTEMPT",
               _attempt(session_id, "free", qids[0], "2",
                        node_id=node_id, complete=True)),
    ]
    body = _sync(client, headers, events)
    original = body["results"][0]
    assert original["status"] == "processed"
    assert original["result"]["completed"] is True

    # same event_id, DIFFERENT payload → still duplicate; first wins
    events[0]["payload"]["answer_raw"] = "999"
    body2 = _sync(client, headers, events)
    res = body2["results"][0]
    assert res["status"] == "duplicate"
    assert res["previous_status"] == "processed"
    assert res["result"]["attempt_id"] == original["result"]["attempt_id"]


# ---------------------------------------------------------------------------
# Completion criteria are server-authoritative
# ---------------------------------------------------------------------------


def test_complete_flag_rechecked_by_server(client):
    _teacher_login(client)
    node_id, qids = _seed_node(client, "Chk", "chk-node", 2)
    level_id = _mk_level(client, node_id, "Chk Level",
                         question_count="2")
    _publish(client, f"/admin/levels/{level_id}/publish")
    headers = _api_headers(client)

    session_id = uuid.uuid4()
    # claims complete after ONE of two answers → server refuses
    events = [
        _event(uuid.uuid4(), 1, "ATTEMPT",
               _attempt(session_id, "level", qids[0], "2",
                        level_id=level_id, complete=True)),
    ]
    body = _sync(client, headers, events)
    res = body["results"][0]
    assert res["status"] == "processed"
    assert res["result"]["completed"] is False
    assert res["result"]["completion_error"] == "not_all_answered"
    # the attempt itself was kept (valid history)
    assert res["result"]["attempt_id"]

    # finish properly → completes
    events = [
        _event(uuid.uuid4(), 2, "ATTEMPT",
               _attempt(session_id, "level", qids[1], "4",
                        level_id=level_id, complete=True)),
    ]
    body = _sync(client, headers, events)
    res = body["results"][0]
    assert res["status"] == "processed"
    assert res["result"]["completed"] is True

    # now a further event on the closed session → rejected
    events = [
        _event(uuid.uuid4(), 3, "ATTEMPT",
               _attempt(session_id, "level", qids[0], "2",
                        level_id=level_id)),
    ]
    body = _sync(client, headers, events)
    assert body["results"][0]["status"] == "rejected"
    assert body["results"][0]["reason"] == "session_closed"


# ---------------------------------------------------------------------------
# Per-event rejections (batch never fails as a whole)
# ---------------------------------------------------------------------------


def test_rejections_are_per_event(client):
    _teacher_login(client)
    node_a, qids_a = _seed_node(client, "Node A", "node-a", 1)
    node_b, qids_b = _seed_node(client, "Node B", "node-b", 1)
    draft_level = _mk_level(client, node_a, "Draft Level")
    headers = _api_headers(client)

    session_id = uuid.uuid4()
    events = [
        # unpublished level session (no active session yet → not_found)
        _event(uuid.uuid4(), 1, "ATTEMPT",
               _attempt(uuid.uuid4(), "level", qids_a[0], "2",
                        level_id=draft_level)),
        # valid create…
        _event(uuid.uuid4(), 2, "ATTEMPT",
               _attempt(session_id, "free", qids_a[0], "2",
                        node_id=node_a)),
        # …then a question outside the session subtree
        _event(uuid.uuid4(), 3, "ATTEMPT",
               _attempt(session_id, "free", qids_b[0], "2",
                        node_id=node_a)),
        # malformed payload
        _event(uuid.uuid4(), 4, "ATTEMPT", {}),
        # close session A (one-active-session rule for later tests)
        _event(uuid.uuid4(), 5, "ATTEMPT",
               _attempt(session_id, "free", qids_a[0], "2",
                        node_id=node_a, complete=True)),
    ]
    body = _sync(client, headers, events)
    results = body["results"]
    assert results[0]["status"] == "rejected"
    assert results[0]["reason"] == "not_found"
    assert results[1]["status"] == "processed"
    assert results[2]["status"] == "rejected"
    assert results[2]["reason"] == "out_of_scope"
    assert results[3]["status"] == "rejected"
    assert results[3]["reason"] == "invalid_payload"
    assert results[4]["status"] == "processed"

    # quarantine record exists for every event of this batch
    statuses = {r["event_id"]: r["status"] for r in results}
    ids = set(statuses)
    db = SessionLocal()
    try:
        rows = [
            r for r in db.execute(select(SyncEvent)).scalars().all()
            if str(r.event_id) in ids
        ]
        by_event = {str(r.event_id): r.status for r in rows}
        assert by_event == statuses
        rejected = [r for r in rows if r.status == "rejected"]
        assert all(r.result and r.result.get("reason") for r in rejected)
        assert all(r.processed_at is not None for r in rejected)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# PREFERENCE / ANALYTIC / PROGRESS
# ---------------------------------------------------------------------------


def test_preferences_applied_and_validated(client):
    headers = _api_headers(client)

    events = [
        _event(uuid.uuid4(), 1, "PREFERENCE",
               {"timezone": "Europe/Paris"}),
        _event(uuid.uuid4(), 2, "PREFERENCE",
               {"preferred_language": "hi"}),
        _event(uuid.uuid4(), 3, "PREFERENCE",
               {"settings": {"theme": "dark"}}),
        _event(uuid.uuid4(), 4, "PREFERENCE",
               {"timezone": "Mars/Olympus"}),
        _event(uuid.uuid4(), 5, "PREFERENCE", {}),
    ]
    body = _sync(client, headers, events)
    results = body["results"]
    assert results[0]["result"]["applied"] == ["timezone"]
    assert results[1]["result"]["applied"] == ["preferred_language"]
    assert results[2]["result"]["applied"] == ["settings"]
    assert results[3]["status"] == "rejected"
    assert results[3]["reason"] == "invalid_timezone"
    assert results[4]["status"] == "rejected"
    assert results[4]["reason"] == "invalid_payload"

    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "sync_student@example.com")
        assert user.timezone == "Europe/Paris"
        assert user.preferred_language == "hi"
        assert user.settings.get("theme") == "dark"
    finally:
        db.close()


def test_analytic_and_progress_events_stored(client):
    headers = _api_headers(client)
    events = [
        _event(uuid.uuid4(), 1, "ANALYTIC",
               {"event": "screen_view", "screen": "home"}),
        _event(uuid.uuid4(), 2, "PROGRESS",
               {"level_id": str(uuid.uuid4()), "best_score": 9}),
    ]
    body = _sync(client, headers, events)
    assert all(r["status"] == "processed" for r in body["results"])
    assert body["results"][0]["result"]["stored"] is True

    db = SessionLocal()
    try:
        rows = db.execute(
            select(SyncEvent).where(SyncEvent.type == "ANALYTIC")
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].payload["screen"] == "home"
        # PROGRESS never trusts client numbers — stored as history only
        prows = db.execute(
            select(SyncEvent).where(SyncEvent.type == "PROGRESS")
        ).scalars().all()
        assert prows[0].result == {"stored": True, "applied": []}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Status + changes
# ---------------------------------------------------------------------------


def test_status_and_changes_endpoints(client):
    _teacher_login(client)
    node_id, qids = _seed_node(client, "Chg", "chg-node", 2)
    level_id = _mk_level(client, node_id, "Change Level",
                         question_count="2", xp_reward="10")
    _publish(client, f"/admin/levels/{level_id}/publish")
    headers = _api_headers(client)

    session_id = uuid.uuid4()
    events = [
        _event(uuid.uuid4(), 1, "ATTEMPT",
               _attempt(session_id, "level", qids[0], "2",
                        level_id=level_id)),
        _event(uuid.uuid4(), 7, "ATTEMPT",
               _attempt(session_id, "level", qids[1], "4",
                        level_id=level_id, complete=True)),
        _event(uuid.uuid4(), 3, "ANALYTIC", {"event": "app_open"}),
    ]
    _sync(client, headers, events, device="phone-1")

    resp = client.get("/api/v1/sync/status", headers=headers)
    assert resp.status_code == 200
    status = resp.json()
    assert status["counts"]["processed"] >= 3
    device = next(
        d for d in status["devices"] if d["device_id"] == "phone-1"
    )
    assert device["last_seq"] == 7  # monotonic max, not last submitted
    assert device["server_watermark"]

    # params= dict so httpx percent-encodes '+' (raw '+' decodes to space)
    resp = client.get(
        "/api/v1/sync/changes",
        params={"since": "2026-01-01T00:00:00+00:00"},
        headers=headers,
    )
    assert resp.status_code == 200
    changes = resp.json()
    assert changes["since"] == "2026-01-01T00:00:00+00:00"
    assert changes["watermark"]
    # full state: levels (config + unlock/completion flags), rewards,
    # content versions
    assert any(lv["id"] == level_id for lv in changes["levels"])
    assert level_id in changes["unlocked_level_ids"]  # unlock=always
    assert changes["rewards"]["xp_balance"] >= 10  # cumulative user
    node_versions = changes["content_versions"]["nodes"]
    question_versions = changes["content_versions"]["questions"]
    assert any(n["id"] == node_id for n in node_versions)
    assert any(q["id"] == qids[0] for q in question_versions)


# ---------------------------------------------------------------------------
# Auth + contract limits
# ---------------------------------------------------------------------------


def test_auth_and_contract_limits(client):
    session_id = str(uuid.uuid4())
    qid = str(uuid.uuid4())
    payload = _attempt(session_id, "free", qid, "2",
                       node_id=str(uuid.uuid4()))

    # unauthenticated
    resp = client.post(
        "/api/v1/sync/events",
        json={"device_id": "d", "events": [
            _event(uuid.uuid4(), 1, "ATTEMPT", payload)
        ]},
    )
    assert resp.status_code == 401

    headers = _api_headers(client)

    # missing device_id
    resp = client.post(
        "/api/v1/sync/events",
        json={"events": [_event(uuid.uuid4(), 1, "ATTEMPT", payload)]},
        headers=headers,
    )
    assert resp.status_code == 422

    # negative seq
    bad = _event(uuid.uuid4(), -1, "ATTEMPT", payload)
    resp = client.post(
        "/api/v1/sync/events",
        json={"device_id": "d", "events": [bad]},
        headers=headers,
    )
    assert resp.status_code == 422

    # over the batch cap (101 events)
    many = [
        _event(uuid.uuid4(), i, "ANALYTIC", {"i": i}) for i in range(101)
    ]
    resp = client.post(
        "/api/v1/sync/events",
        json={"device_id": "d", "events": many},
        headers=headers,
    )
    assert resp.status_code == 422

    # unknown event type
    resp = client.post(
        "/api/v1/sync/events",
        json={"device_id": "d", "events": [
            {**_event(uuid.uuid4(), 1, "ANALYTIC", {}), "type": "MONEY"}
        ]},
        headers=headers,
    )
    assert resp.status_code == 422

    # sync_state never created for rejected/limit paths (no touch)
    states = _rows(SyncState)
    assert all(s.device_id != "d" for s in states)
