"""Phase 24 (D-110): a queued event must be drained under the tenant it was made in.

**The defect, and why the backend had to change for it.** The client's queue row
(`app/lib/core/database/tables/sync_queue.dart`) stores `event_id`, `type`,
`payload`, `seq`, `status`, `attempts`, `lastError`, `clientTimestamp` — and
**no tenant**. The tenant only exists on the wire, as the
`X-Organization-Id` header that `AuthInterceptor.onRequest` attaches at send
time.

So this is what a user with two schools does, entirely by following the UI:

1. offline, in school A, practise a level and answer questions (events queued);
2. reopen the app, switch the active tenant to school B (D-076);
3. the next drain posts A's events with `X-Organization-Id: B`.

The server resolved them against B and got `not_found`:

```
drain while active tenant = A : ('processed', None)
drain while active tenant = B : ('rejected', 'not_found')   <- A's level
```

The sync engine treats `rejected` as quarantine — "never blindly retried"
(`sync_engine.dart`, and OFFLINE_SYNC_DESIGN §5) — so the student's completed
practice was silently discarded and the only surface is a
"couldn't sync" count. D-105 made this *reachable* by giving the sync path a
tenant at all; before that every level failed the same way, which hid the
interaction.

**Fixed in two places, and both are needed:**

* client (Dart): the tenant is captured on the queue row when the event is
  enqueued, and `SyncBatchIn` carries it as `organization_id`;
* server (this file): the batch's declared tenant becomes the ingest context,
  **after** checking the caller is a member of it.

Client-only would move the bug, not fix it — an old build would keep posting
under the active header. Server-only would be impossible as well: without the
declaration the server cannot know what the client meant.

**What is deliberately preserved:** the header still decides when the batch says
nothing (older clients), and a batch naming a tenant the user does not belong to
is refused outright with `forbidden` rather than quietly processed under the
header — otherwise the field becomes a way to aim content resolution at someone
else's school.
"""

from __future__ import annotations

import uuid

from app.core.security import hash_password
from app.db.models.content import ContentNode, Question
from app.db.models.progress import Level, PracticeSession
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Stud-Pass-1"


def _school() -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """A school with one published level+question. Returns (org, level, question)."""
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    db = SessionLocal()
    try:
        node = ContentNode(
            organization_id=org,
            type="topic",
            title="Topic",
            slug=f"t-{uuid.uuid4().hex[:8]}",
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
            statement="1 + 1?",
            answer={"value": "2"},
            status="published",
            content_version=1,
        )
        db.add(question)
        db.flush()
        level = Level(
            organization_id=org,
            node_id=node.id,
            name="Level",
            question_count=1,
            status="published",
            content_version=1,
        )
        db.add(level)
        db.commit()
        return org, level.id, question.id
    finally:
        db.close()


def _student_in(*orgs) -> tuple[uuid.UUID, str]:
    from tests.test_tenant_isolation import _make_user

    user_id, email = _make_user(member_of=orgs[0])
    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        for org in orgs:
            org_service.add_member(
                db,
                org_id=org,
                user_id=user_id,
                role_key="student",
                invited_by=None,
                status="active",
            )
        db.commit()
    finally:
        db.close()
    return user_id, email


def _login(client, email: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PW})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _abandon(user_id) -> None:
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


def _drain(client, token, *, level_id, question_id, active_org, declared_org):
    headers = {"Authorization": f"Bearer {token}"}
    if active_org is not None:
        headers["X-Organization-Id"] = str(active_org)
    body = {
        "device_id": "dev-1",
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
                    "answer_raw": "2",
                    "time_spent_ms": 500,
                },
            }
        ],
    }
    if declared_org is not None:
        body["organization_id"] = str(declared_org)
    resp = client.post("/api/v1/sync/events", json=body, headers=headers)
    return resp


def test_an_event_drains_under_its_own_tenant_after_a_switch(client):
    """The reproduction: queued in A, drained while the active tenant is B."""
    org_a, level_a, question_a = _school()
    org_b, _, _ = _school()
    user_id, email = _student_in(org_a, org_b)
    token = _login(client, email)
    _abandon(user_id)

    resp = _drain(
        client,
        token,
        level_id=level_a,
        question_id=question_a,
        active_org=org_b,      # user switched to school B
        declared_org=org_a,    # ...but the event was produced in school A
    )
    result = resp.json()["results"][0]
    assert result["status"] == "processed", result


def test_without_the_declaration_the_header_still_decides(client):
    """Older clients send no `organization_id`; behaviour must not change.

    Pinned so the fix cannot silently become "the header is ignored", which
    would break every client that predates it.
    """
    org_a, level_a, question_a = _school()
    org_b, _, _ = _school()
    user_id, email = _student_in(org_a, org_b)
    token = _login(client, email)
    _abandon(user_id)

    resp = _drain(
        client,
        token,
        level_id=level_a,
        question_id=question_a,
        active_org=org_b,
        declared_org=None,
    )
    assert resp.json()["results"][0]["status"] == "rejected"


def test_a_batch_cannot_name_a_tenant_the_caller_does_not_belong_to(client):
    """The declaration must not become an arbitrary tenant selector."""
    org_a, level_a, question_a = _school()
    org_b, _, _ = _school()
    outsider_org, _, _ = _school()
    user_id, email = _student_in(org_a, org_b)
    token = _login(client, email)
    _abandon(user_id)

    resp = _drain(
        client,
        token,
        level_id=level_a,
        question_id=question_a,
        active_org=org_b,
        declared_org=outsider_org,  # not a member
    )
    assert resp.status_code == 403, resp.text
    assert resp.json()["error"]["code"] == "forbidden"


def test_the_declaration_does_not_bypass_tenant_scoping(client):
    """Naming A must not let a member of A answer a *third* school's level."""
    org_a, _, _ = _school()
    org_b, level_b, question_b = _school()
    user_id, email = _student_in(org_a, org_b)
    token = _login(client, email)
    _abandon(user_id)

    resp = _drain(
        client,
        token,
        level_id=level_b,
        question_id=question_b,
        active_org=org_a,
        declared_org=org_a,   # A's context, B's level
    )
    result = resp.json()["results"][0]
    assert result["status"] == "rejected"
    assert result["reason"] == "not_found"


def test_a_platform_batch_is_still_allowed(client):
    """No tenant means platform content; the field must not break that case."""
    from tests.test_tenant_isolation import _make_user

    db = SessionLocal()
    try:
        node = ContentNode(
            organization_id=None,
            type="topic",
            title="Platform",
            slug=f"p-{uuid.uuid4().hex[:8]}",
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
            statement="2 + 2?",
            answer={"value": "4"},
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

    user_id, email = _make_user(member_of=None)
    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
    finally:
        db.close()

    token = _login(client, email)
    _abandon(user_id)
    resp = _drain(
        client,
        token,
        level_id=level_id,
        question_id=question_id,
        active_org=None,
        declared_org=None,
    )
    assert resp.json()["results"][0]["status"] == "processed"
