"""Phase 24 (D-116): practice sessions were never stamped with a tenant.

**The defect.** `start_session` created a `PracticeSession` without setting
`organization_id`, and `active_session(db, user_id)` filters on user and status
only. A student with two schools who left a session open in A could not start
anything in B:

    start a session in school A : 201
    start school B's level,      acting as B : 409 session_in_progress
      body: {"details": {"session_id": "<A's session>"}}

The 409 also handed over A's session id. Nothing leaked across users, and B's
work was not destroyed — it simply could not begin until the student went back
to A and finished or abandoned whatever was open there.

**Why it existed at all.** The tenant column was on `practice_sessions` from the
start; the insert never filled it. So every downstream tenant-aware query was
impossible by construction, including the one `complete_session` already
attempts (`get_level(db, session.level_id, session.organization_id)`), which
silently degraded to the platform view.

**Fixed by writing the tenant, not by filtering.** `start_session` stamps the
session; `attempts` and `user_level_progress` inherit it; `active_session` then
narrows like every other query in this phase (`IS NULL OR = org`, so a legacy
row stays reachable from any tenant rather than becoming orphaned).
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.db.models.progress import PracticeSession
from app.db.session import SessionLocal
from app.main import create_app
from tests.conftest import requires_db
from tests.test_sync_batch_tenant import _login, _school, _student_in

pytestmark = requires_db


def _start(client, token, org, level_id):
    return client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": str(level_id)},
        headers={
            "Authorization": f"Bearer {token}",
            "X-Organization-Id": str(org),
        },
    )


def _abandon(user_id) -> None:
    db = SessionLocal()
    try:
        for row in (
            db.query(PracticeSession)
            .filter(PracticeSession.user_id == user_id)
            .filter(PracticeSession.status == "in_progress")
            .all()
        ):
            row.status = "abandoned"
        db.commit()
    finally:
        db.close()


def test_a_session_is_created_with_the_tenant_it_started_in():
    """The write side — without this, no read-side filter can work."""
    org_a, level_a, _ = _school()
    user_id, email = _student_in(org_a)
    client = TestClient(create_app())
    token = _login(client, email)

    resp = _start(client, token, org_a, level_a)
    assert resp.status_code == 201, resp.text
    session_id = resp.json()["id"]

    db = SessionLocal()
    try:
        row = db.get(PracticeSession, session_id)
        assert row is not None
        assert row.organization_id == org_a, (
            "a session must record the school it was started in; this column "
            "was never written before D-116"
        )
    finally:
        db.close()


def test_an_open_session_in_one_school_does_not_block_another():
    """The defect itself, stated as the student experiences it."""
    org_a, level_a, _ = _school()
    org_b, level_b, _ = _school()
    user_id, email = _student_in(org_a, org_b)
    client = TestClient(create_app())
    token = _login(client, email)

    first = _start(client, token, org_a, level_a)
    assert first.status_code == 201, first.text
    session_a = first.json()["id"]

    second = _start(client, token, org_b, level_b)
    assert second.status_code == 201, (
        f"work in B was blocked by an open session in A: {second.text}"
    )
    assert second.json()["id"] != session_a

    _abandon(user_id)


def test_the_same_school_still_refuses_a_second_session():
    """The guard is narrowed, not removed — one session per school stays."""
    org_a, level_a, _ = _school()
    level_b_same_org, _, _ = _school()
    user_id, email = _student_in(org_a)
    client = TestClient(create_app())
    token = _login(client, email)

    first = _start(client, token, org_a, level_a)
    assert first.status_code == 201, first.text

    again = _start(client, token, org_a, level_a)
    assert again.status_code == 409, again.text
    assert again.json()["error"]["code"] == "session_in_progress"
    assert again.json()["error"]["details"]["session_id"] == first.json()["id"]

    _abandon(user_id)


def test_attempts_inherit_the_session_tenant():
    org_a, level_a, question_a = _school()
    user_id, email = _student_in(org_a)
    client = TestClient(create_app())
    token = _login(client, email)

    started = _start(client, token, org_a, level_a)
    assert started.status_code == 201, started.text
    session_id = started.json()["id"]

    import uuid as _uuid

    answered = client.post(
        f"/api/v1/progress/sessions/{session_id}/answer",
        json={
            "question_id": str(question_a),
            "answer": "1",
            "time_spent_ms": 10,
            "event_id": str(_uuid.uuid4()),
        },
        headers={
            "Authorization": f"Bearer {token}",
            "X-Organization-Id": str(org_a),
        },
    )
    assert answered.status_code == 200, answered.text

    from app.db.models.progress import Attempt

    db = SessionLocal()
    try:
        rows = (
            db.query(Attempt)
            .filter(Attempt.session_id == session_id)
            .all()
        )
        assert rows, "the answer should have produced an attempt"
        assert all(r.organization_id == org_a for r in rows), (
            "attempts must be attributed to the school they were answered in"
        )
    finally:
        db.close()

    _abandon(user_id)
