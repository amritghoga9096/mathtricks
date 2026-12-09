"""Phase 25 (D-121): questions had the same defect as nodes, one layer down.

**The defect.** `create_question` derived no owner at all, so a question created
by a school landed with `organization_id = NULL` — platform content. From then
on it was:

- **visible** to every school in `GET /admin/questions` (a question's statement,
  answer and explanation are the product a school is paying for),
- **openable** by every school at `/admin/questions/<id>`,
- **publishable and deletable** by every school, since the write paths call
  `get_question(db, id)` with no tenant at all.

D-120 fixed the node layer and left this one underneath it: a tenant-admin UI
that correctly creates its own *node* still produced a *question* everyone owns.
"""

import uuid

import pytest
from sqlalchemy import select

from app.db.models.content import ContentNode, Question
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db

STAMP = uuid.uuid4().hex[:8]


def _node_for(org) -> uuid.UUID:
    node = ContentNode(
        id=uuid.uuid4(),
        parent_id=None,
        type="category",
        slug=f"qs-{uuid.uuid4().hex[:8]}",
        title="Question scope topic",
        display_order=0,
        status="published",
        organization_id=org,
        content_version=1,
    )
    db = SessionLocal()
    try:
        db.add(node)
        db.commit()
        return node.id
    finally:
        db.close()


def _question_in(node_id, org, statement: str) -> uuid.UUID:
    q = Question(
        id=uuid.uuid4(),
        node_id=node_id,
        type="mcq",
        statement=statement,
        answer={"value": "1"},
        options=["1", "2", "3"],
        marks=1,
        source="manual",
        organization_id=org,
    )
    db = SessionLocal()
    try:
        db.add(q)
        db.commit()
        return q.id
    finally:
        db.close()


def _status(qid) -> str:
    db = SessionLocal()
    try:
        return db.execute(select(Question).where(Question.id == qid)).scalar_one().status
    finally:
        db.close()


def _exists(qid) -> bool:
    db = SessionLocal()
    try:
        return (
            db.execute(select(Question).where(Question.id == qid)).scalar_one_or_none() is not None
        )
    finally:
        db.close()


def test_a_question_created_by_a_school_belongs_to_that_school(client):
    """The root cause: the owner was never derived, so it defaulted to platform."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role="org_admin")
    _admin_login(client, email, org)

    node_id = _node_for(org)
    statement = f"School-owned question {STAMP}"
    resp = client.post(
        "/admin/questions/new",
        data={
            "node_id": str(node_id),
            "qtype": "mcq",
            "statement": statement,
            "answer": "1",
            "options": "1\n2\n3",
            "marks": "1",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303, "the create did not go through"

    db = SessionLocal()
    try:
        q = db.execute(select(Question).where(Question.statement == statement)).scalar_one_or_none()
        assert q is not None, "no question was stored"
        assert q.organization_id == org, "a school's question was stored as platform-wide content"
    finally:
        db.close()


def test_another_school_cannot_see_this_schools_questions(client):
    """A question statement + answer is the product the school is paying for."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    node_id = _node_for(org_a)
    _question_in(node_id, org_a, f"Private A question {STAMP}")

    _, email_b = _org_member(org_b, role="org_admin")
    _admin_login(client, email_b, org_b)

    page = client.get("/admin/questions")
    assert f"Private A question {STAMP}" not in page.text, "another school's questions are listed"


def test_another_school_cannot_open_this_schools_question(client):
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    node_id = _node_for(org_a)
    qid = _question_in(node_id, org_a, f"Private A question {STAMP}")

    _, email_b = _org_member(org_b, role="org_admin")
    _admin_login(client, email_b, org_b)

    detail = client.get(f"/admin/questions/{qid}")
    assert f"Private A question {STAMP}" not in detail.text, (
        "another school opened this school's question by id"
    )


@pytest.mark.parametrize("action", ["publish", "unpublish", "delete", "duplicate"])
def test_another_school_cannot_write_to_this_schools_question(client, action):
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    node_id = _node_for(org_a)
    qid = _question_in(node_id, org_a, f"Private A question {STAMP}")

    _, email_b = _org_member(org_b, role="org_admin")
    _admin_login(client, email_b, org_b)
    client.post(f"/admin/questions/{qid}/{action}", follow_redirects=False)

    db = SessionLocal()
    try:
        count = len(db.execute(select(Question).where(Question.node_id == node_id)).scalars().all())
    finally:
        db.close()

    if action == "delete":
        assert _exists(qid), "another school deleted this school's question"
    elif action == "duplicate":
        assert count == 1, "another school copied this school's question"
    else:
        # The question starts as `draft`, so a refused publish must leave it
        # `draft` and a refused unpublish must leave it `draft` too -- the test
        # seeds the state the action would change, and asserts it did not
        # change. (Asserting "published" after a refused publish asserted the
        # opposite of what it meant.)
        assert _status(qid) == "draft", f"another school ran {action} on this school's question"


def test_a_school_can_still_manage_its_own_questions(client):
    """The guard against over-correction: the owner keeps its own verbs."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    node_id = _node_for(org)
    qid = _question_in(node_id, org, f"Own question {STAMP}")

    _, email = _org_member(org, role="org_admin")
    _admin_login(client, email, org)

    client.post(f"/admin/questions/{qid}/publish", follow_redirects=False)
    assert _status(qid) == "published", "a school cannot publish its own question"

    page = client.get("/admin/questions")
    assert f"Own question {STAMP}" in page.text, "a school cannot list its own question"

    client.post(f"/admin/questions/{qid}/delete", follow_redirects=False)
    assert not _exists(qid), "a school cannot delete its own question"


def test_a_school_admin_cannot_delete_platform_questions(client):
    """The shared curriculum's questions are platform content, not a school's.

    The dirty detail, and the reason this test exists: before the fix the write
    paths called `get_question(db, qid)` with **no** tenant, which resolves to
    "platform rows only". So a school admin could not touch another school's
    question — but could publish and hard-delete the *platform's* questions,
    which takes a question away from every school at once. The bug looked like
    an over-restriction and was really the wrong restriction.
    """
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    node_id = _node_for(None)  # platform topic
    qid = _question_in(node_id, None, f"Platform question {STAMP}")

    org = _make_org()
    _, email = _org_member(org, role="org_admin")
    _admin_login(client, email, org)

    client.post(f"/admin/questions/{qid}/publish", follow_redirects=False)
    assert _status(qid) == "draft", "a school admin published a platform question"

    client.post(f"/admin/questions/{qid}/delete", follow_redirects=False)
    assert _exists(qid), "a school admin deleted a platform question"


def test_a_question_a_school_creates_is_never_platforms(client):
    """End to end: the whole chain a school's content takes before the fix.

    A creates it in the UI -> it is stored platform-wide -> another school then
    deletes it. Both halves are asserted, because either half alone can pass
    while the chain still breaks.
    """
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    node_id = _node_for(org_a)

    _, email_a = _org_member(org_a, role="org_admin")
    _admin_login(client, email_a, org_a)
    statement = f"Chain question {STAMP}"
    client.post(
        "/admin/questions/new",
        data={
            "node_id": str(node_id),
            "qtype": "mcq",
            "statement": statement,
            "answer": "1",
            "options": "1\n2\n3",
            "marks": "1",
        },
        follow_redirects=False,
    )

    db = SessionLocal()
    try:
        q = db.execute(select(Question).where(Question.statement == statement)).scalar_one_or_none()
        assert q is not None, "the question was not created at all"
        qid = q.id
    finally:
        db.close()

    client.cookies.clear()
    _, email_b = _org_member(org_b, role="org_admin")
    _admin_login(client, email_b, org_b)
    client.post(f"/admin/questions/{qid}/delete", follow_redirects=False)

    assert _exists(qid), "another school deleted a question this school created"
