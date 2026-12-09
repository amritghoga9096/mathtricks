"""Phase 23 (D-105): offline sync must resolve content in the caller's tenant.

**The defect.** `progress.start_session` scopes level and topic lookups by the
request's active tenant:

```python
level = repo.get_level(db, level_id, getattr(ctx, "organization_id", None))
```

`repo.get_level` with `organization_id=None` matches **only platform content**
(`Level.organization_id IS NULL`). That is the correct fail-closed default for a
tenant-aware function — and it was being handed `None` on the offline path,
because `sync._handle_attempt` called `start_session` without a context while
the online route passed `ctx=get_request_context(request)`. So:

    online  POST /api/v1/progress/sessions  {"mode":"level","level_id":<school level>}  -> 201
    offline same level via POST /api/v1/sync/events                                     -> rejected not_found

A student inside a school could start the level in the app and it worked; the
same level answered offline came back as a per-event `rejected`, which the app
renders as "couldn't sync". Platform levels were unaffected, which is why this
survived: every test and every manual check used platform content.

**Not a cross-tenant leak** — `None` narrows to platform-only, it does not widen
— so this is a functional gap rather than a security hole, and it is worth
saying so plainly instead of inflating it. It is still the same class of bug as
D-103: one caller of a scoped helper was updated and the other was not.

**Fixed** by threading the request context from the sync route through
`ingest_batch` → `_ingest_one` → `_handle_attempt` → `start_session`, exactly as
the online route already does.

The tests below assert the *symmetry* — the offline path must accept what the
online path accepts — rather than naming one expected status, because the
property that matters is that the two paths agree.
"""

from __future__ import annotations

import uuid

from app.core.security import hash_password
from app.db.models.content import ContentNode, Question
from app.db.models.progress import Level
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Stud-Pass-1"


def _school_with_level() -> dict:
    """An org-scoped teacher-visible level with one question, plus a student."""
    from tests.test_tenant_isolation import _grant, _make_org, _make_user

    org = _make_org()
    user_id, email = _make_user(member_of=org)

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        org_service.add_member(
            db,
            org_id=org,
            user_id=user_id,
            role_key="student",
            invited_by=None,
            status="active",
        )
        db.commit()

        node = ContentNode(
            organization_id=org,
            type="topic",
            title="School Topic",
            slug=f"school-topic-{uuid.uuid4().hex[:8]}",
            status="published",
            content_version=1,
        )
        db.add(node)
        db.flush()
        question = Question(
            organization_id=org,
            node_id=node.id,
            type="mcq",
            difficulty="beginner",
            statement="2 + 2 = ?",
            answer={"value": "4"},
            status="published",
            content_version=1,
        )
        db.add(question)
        db.flush()
        level = Level(
            organization_id=org,
            node_id=node.id,
            name="School Level",
            question_count=1,
            status="published",
            content_version=1,
        )
        db.add(level)
        db.commit()
        ids = {
            "org": org,
            "user_id": user_id,
            "email": email,
            "level_id": level.id,
            "question_id": question.id,
        }
    finally:
        db.close()
    _grant(user_id, "student", org)
    return ids


def _login(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PW})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _abandon_open_sessions(user_id) -> None:
    """The engine allows one in_progress session; tests must not inherit one."""
    from app.db.models.progress import PracticeSession

    db = SessionLocal()
    try:
        for row in (
            db.query(PracticeSession)
            .filter(
                PracticeSession.user_id == user_id,
                PracticeSession.status == "in_progress",
            )
            .all()
        ):
            row.status = "abandoned"
        db.commit()
    finally:
        db.close()


def _sync_attempt(client, headers, level_id, question_id) -> dict:
    body = {
        "device_id": "test-device",
        "events": [
            {
                "event_id": str(uuid.uuid4()),
                "seq": 1,
                "type": "ATTEMPT",
                "client_timestamp": "2026-12-08T10:00:00+00:00",
                "payload": {
                    "session": {
                        "id": str(uuid.uuid4()),
                        "mode": "level",
                        "level_id": str(level_id),
                        "node_id": None,
                        "complete": False,
                    },
                    "question_id": str(question_id),
                    "answer_raw": "4",
                    "time_spent_ms": 1200,
                },
            }
        ],
    }
    resp = client.post("/api/v1/sync/events", json=body, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()["results"][0]


def test_offline_accepts_the_level_the_online_path_accepts(client):
    """The reproduction: online 201, offline `rejected not_found`."""
    ctx = _school_with_level()
    headers = _login(client, ctx["email"])
    _abandon_open_sessions(ctx["user_id"])

    online = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": str(ctx["level_id"])},
        headers=headers,
    )
    assert online.status_code == 201, online.text

    _abandon_open_sessions(ctx["user_id"])
    offline = _sync_attempt(client, headers, ctx["level_id"], ctx["question_id"])
    assert offline["status"] == "processed", offline


def test_the_two_paths_agree_on_a_level_outside_the_tenant(client):
    """Symmetry cuts both ways: what online refuses, offline must refuse.

    Guards the fix from becoming "offline ignores tenancy". The level below
    belongs to a *different* school, so both paths must say not_found.
    """
    mine = _school_with_level()
    other = _school_with_level()
    headers = _login(client, mine["email"])
    _abandon_open_sessions(mine["user_id"])

    online = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": str(other["level_id"])},
        headers=headers,
    )
    assert online.status_code in (403, 404), online.text

    _abandon_open_sessions(mine["user_id"])
    offline = _sync_attempt(client, headers, other["level_id"], other["question_id"])
    assert offline["status"] == "rejected"
    assert offline["reason"] == "not_found"


def test_platform_content_still_works_offline(client):
    """The case that never broke must not break now."""
    from tests.test_tenant_isolation import _make_org, _make_user

    org = _make_org()
    user_id, email = _make_user(member_of=org)

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        org_service.add_member(
            db,
            org_id=org,
            user_id=user_id,
            role_key="student",
            invited_by=None,
            status="active",
        )
        db.commit()

        node = ContentNode(
            organization_id=None,
            type="topic",
            title="Platform Topic",
            slug=f"platform-topic-{uuid.uuid4().hex[:8]}",
            status="published",
            content_version=1,
        )
        db.add(node)
        db.flush()
        question = Question(
            organization_id=None,
            node_id=node.id,
            type="mcq",
            difficulty="beginner",
            statement="3 + 3 = ?",
            answer={"value": "6"},
            status="published",
            content_version=1,
        )
        db.add(question)
        db.flush()
        level = Level(
            organization_id=None,
            node_id=node.id,
            name="Platform Level",
            question_count=1,
            status="published",
            content_version=1,
        )
        db.add(level)
        db.commit()
        level_id, question_id = level.id, question.id
    finally:
        db.close()

    headers = _login(client, email)
    _abandon_open_sessions(user_id)
    result = _sync_attempt(client, headers, level_id, question_id)
    assert result["status"] == "processed", result


def test_a_locked_level_is_still_locked_offline(client):
    """Tenant scoping was the gap; unlock rules must not have loosened."""
    ctx = _school_with_level()

    db = SessionLocal()
    try:
        gate = Level(
            organization_id=ctx["org"],
            node_id=db.query(Level).filter(Level.id == ctx["level_id"]).one().node_id,
            name="Gated Level",
            question_count=1,
            status="published",
            content_version=1,
            required_attempts=1,
            # `_is_unlocked` reads the rule, not the edge table: an edge alone
            # means nothing (this is what made the first version of this test
            # pass the gate). Both are set, as the admin form does.
            unlock_rule={
                "mode": "prerequisites",
                "levels": [str(ctx["level_id"])],
            },
        )
        db.add(gate)
        db.flush()
        from app.db.models.progress import LevelPrerequisite

        db.add(
            LevelPrerequisite(level_id=gate.id, prereq_level_id=ctx["level_id"])
        )
        db.commit()
        gate_id = gate.id
    finally:
        db.close()

    headers = _login(client, ctx["email"])
    _abandon_open_sessions(ctx["user_id"])
    result = _sync_attempt(client, headers, gate_id, ctx["question_id"])
    assert result["status"] == "rejected"
    assert result["reason"] == "level_locked"
