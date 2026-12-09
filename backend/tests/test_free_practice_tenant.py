"""Phase 23 (D-106): free practice on a school's own topic.

**The defect**, found by following D-105 one branch further. `start_session` has
two branches; the level branch was scoped to the caller's tenant and the free
branch was not:

```python
# level branch
level = repo.get_level(db, level_id, getattr(ctx, "organization_id", None))

# free branch
if get_node(db, node_id) is None:          # no tenant -> platform-only
    raise AppError(404, "not_found", "Topic not found")
```

`get_node(None)` means *platform content only*, which is the correct
fail-closed default, so this was never a leak. It meant a member of a school
could not practise a topic the school had published:

    FREE practice on an ORG topic (online, member): 404 not_found

Every other read path (`/progress/levels`, the content browser) is tenant-scoped
and listed the topic, so the UI offered it and then refused it. With D-105's
context threading, the sync free-practice path would have inherited the same
refusal.

**Fixed** by passing the active tenant, mirroring the level branch directly
above it. The two branches of one function disagreeing about tenancy is the
whole bug; they now read the same.

**What is asserted:** a member can start free practice on their school's topic;
a non-member cannot (the fix must not open topics to everyone); a sibling
school's topic stays `not_found`; and platform content still works for a member
who belongs to a school — the case that must not regress when a tenant is added
to the lookup.
"""

from __future__ import annotations

import uuid

from app.core.security import hash_password
from app.db.models.content import ContentNode, Question
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Stud-Pass-1"


def _topic(org, *, title: str = "School Topic") -> dict:
    """A published topic under `org` (or platform when org is None) with a question."""
    db = SessionLocal()
    try:
        node = ContentNode(
            organization_id=org,
            type="topic",
            title=title,
            slug=f"topic-{uuid.uuid4().hex[:8]}",
            status="published",
            content_version=1,
        )
        db.add(node)
        db.flush()
        db.add(
            Question(
                organization_id=org,
                node_id=node.id,
                type="mcq",
                difficulty="beginner",
                statement="1 + 1 = ?",
                answer={"value": "2"},
                status="published",
                content_version=1,
            )
        )
        db.commit()
        return {"node_id": node.id, "org": org}
    finally:
        db.close()


def _student(*, member_of=None) -> tuple[uuid.UUID, str]:
    from tests.test_tenant_isolation import _grant, _make_org, _make_user

    if member_of is None:
        org = _make_org()
    else:
        org = member_of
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
    finally:
        db.close()
    _grant(user_id, "student", org)
    return user_id, email, org


def _login(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PW})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _start_free(client, headers, node_id):
    return client.post(
        "/api/v1/progress/sessions",
        json={"mode": "free", "node_id": str(node_id)},
        headers=headers,
    )


def _abandon(user_id) -> None:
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


def test_a_member_can_practise_their_schools_topic(client):
    """The reproduction: 404 not_found even though the member may see it."""
    user_id, email, org = _student()
    topic = _topic(org)
    headers = _login(client, email)
    _abandon(user_id)

    resp = _start_free(client, headers, topic["node_id"])
    assert resp.status_code == 201, resp.text


def test_a_non_member_still_cannot(client):
    """The fix must not make school topics world-readable."""
    _, _, org = _student()
    topic = _topic(org)

    outsider_id, outsider_email, _ = _student()
    headers = _login(client, outsider_email)
    _abandon(outsider_id)

    resp = _start_free(client, headers, topic["node_id"])
    assert resp.status_code == 404, resp.text


def test_a_sibling_schools_topic_stays_hidden(client):
    """Two schools, one member: only their own topic is startable."""
    user_id, email, own_org = _student()
    other_org = _student()[2]
    own_topic = _topic(own_org)
    other_topic = _topic(other_org)

    headers = _login(client, email)
    _abandon(user_id)
    assert _start_free(client, headers, own_topic["node_id"]).status_code == 201

    _abandon(user_id)
    assert _start_free(client, headers, other_topic["node_id"]).status_code == 404


def test_platform_content_still_works_for_a_school_member(client):
    """Adding a tenant to the lookup must not remove platform content."""
    user_id, email, _ = _student()
    platform_topic = _topic(None)
    headers = _login(client, email)
    _abandon(user_id)

    assert _start_free(client, headers, platform_topic["node_id"]).status_code == 201


def test_offline_free_practice_matches_the_online_path(client):
    """D-105 threaded the context; D-106 makes the free branch use it.

    Asserted together so a future change cannot fix one path and leave the
    other — which is exactly how both defects in this area came about.
    """
    user_id, email, org = _student()
    topic = _topic(org)
    headers = _login(client, email)

    _abandon(user_id)
    online = _start_free(client, headers, topic["node_id"])
    assert online.status_code == 201

    _abandon(user_id)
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
                        "mode": "free",
                        "level_id": None,
                        "node_id": str(topic["node_id"]),
                        "complete": False,
                    },
                    "question_id": str(
                        SessionLocal()
                        .query(Question)
                        .filter(Question.node_id == topic["node_id"])
                        .one()
                        .id
                    ),
                    "answer_raw": "2",
                    "time_spent_ms": 900,
                },
            }
        ],
    }
    resp = client.post("/api/v1/sync/events", json=body, headers=headers)
    assert resp.status_code == 200, resp.text
    result = resp.json()["results"][0]
    assert result["status"] == "processed", result
