"""Phase 32 (D-134): the question *content* leaked to every school.

D-121 fixed the admin question pages. The learner-facing path was not touched,
and it is the one that matters more, because it hands over the answer key:

```
student in school A, no membership of B
-> GET /api/v1/math/nodes/<public platform node>/questions
-> [{"statement": "B's private question", "answer": {"option_keys": ["A"]}}]
```

Three layers, all unscoped:

1. `node_questions` (content/api_router.py) scopes the **node** with
   `_visible_to(org_id)` and then selects the questions in it with no tenant at
   all. A public platform node — the normal case, the seeded curriculum — is
   therefore a doorway into the private questions every school put in it.
2. `published_questions_in` (progress/repositories.py) does the same for the
   session builder, so the questions a practice session can draw from include
   every school's.
3. `answer_question` selects the question by id with no tenant, so once an id
   (and its answer key) has been read from layer 1, it can be submitted — the
   attempt is accepted and scored.

D-080 wrote the rule down: a tenant may see platform content and its own; read
predicate `organization_id IS NULL OR = org`. Every path below now uses it.
"""

import uuid

import pytest
from sqlalchemy import select

from app.db.models.content import ContentNode, Question
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _node(org, *, status: str = "published") -> uuid.UUID:
    node = ContentNode(
        id=uuid.uuid4(),
        parent_id=None,
        type="category",
        slug=f"vis-{uuid.uuid4().hex[:8]}",
        title="Visibility topic",
        display_order=0,
        status=status,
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


def _question(node_id, org, *, statement: str, status: str = "published") -> uuid.UUID:
    from app.core.ids import uuid7

    question = Question(
        id=uuid7(),
        node_id=node_id,
        type="mcq",
        statement=statement,
        answer={"option_keys": ["A"]},
        options=[{"key": "A", "text": "right"}, {"key": "B", "text": "wrong"}],
        marks=1,
        status=status,
        language="en",
        content_version=1,
        organization_id=org,
        source="manual",
        scoring={},
    )
    db = SessionLocal()
    try:
        db.add(question)
        db.commit()
        return question.id
    finally:
        db.close()


def _student_of(org) -> dict:
    """An API token for a student who is a member of [org]."""
    from app.core.security import hash_password
    from app.modules.auth import repositories as auth_repo
    from app.modules.orgs import service as orgsvc
    from tests.test_org_admin_scope import PW
    from tests.test_tenant_isolation import _make_user

    user_id, email = _make_user(member_of=org)
    db = SessionLocal()
    try:
        orgsvc.add_member(
            db, org_id=org, user_id=user_id, role_key="student", invited_by=None, status="active"
        )
        auth_repo.set_password_hash(db, auth_repo.get_user_by_id(db, user_id), hash_password(PW))
        db.commit()
    finally:
        db.close()
    return {"user_id": user_id, "email": email, "password": PW}


def _login(client, student: dict, org) -> dict:
    resp = client.post(
        "/api/v1/auth/login", json={"email": student["email"], "password": student["password"]}
    )
    assert resp.status_code == 200, resp.text
    return {
        "Authorization": f"Bearer {resp.json()['access_token']}",
        "X-Organization-Id": str(org),
    }


def test_a_school_cannot_read_another_schools_questions(client):
    """The headline: the answer key of another school's question."""
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    headers = _login(client, _student_of(org_a), org_a)

    public_node = _node(None)
    secret = f"ORG-B SECRET {uuid.uuid4().hex[:8]}"
    _question(public_node, org_b, statement=secret)

    resp = client.get(f"/api/v1/math/nodes/{public_node}/questions", headers=headers)
    assert resp.status_code == 200, resp.text
    statements = [q["statement"] for q in resp.json()]
    assert secret not in statements, (
        "a student in another school can read this school's questions — and the "
        "payload includes `answer`, so the answer key leaks with them"
    )


def test_a_school_still_sees_platform_questions(client):
    """The guard against over-correction: the shared curriculum must remain."""
    from tests.test_tenant_isolation import _make_org

    org_a = _make_org()
    headers = _login(client, _student_of(org_a), org_a)

    public_node = _node(None)
    shared = f"PLATFORM QUESTION {uuid.uuid4().hex[:8]}"
    _question(public_node, None, statement=shared)

    resp = client.get(f"/api/v1/math/nodes/{public_node}/questions", headers=headers)
    assert resp.status_code == 200, resp.text
    assert shared in [q["statement"] for q in resp.json()], (
        "platform questions are the shared curriculum and must stay visible"
    )


def test_a_school_sees_its_own_questions_in_the_same_node(client):
    """A school's own questions, in a public node, are still its own to read."""
    from tests.test_tenant_isolation import _make_org

    org_a = _make_org()
    headers = _login(client, _student_of(org_a), org_a)

    public_node = _node(None)
    mine = f"MY SCHOOL {uuid.uuid4().hex[:8]}"
    _question(public_node, org_a, statement=mine)

    resp = client.get(f"/api/v1/math/nodes/{public_node}/questions", headers=headers)
    assert resp.status_code == 200, resp.text
    assert mine in [q["statement"] for q in resp.json()]


def test_a_school_cannot_answer_another_schools_question(client):
    """The write side of the same hole.

    Without this, the read leak is only an answer key: the id can be submitted
    to a session on the same public node and scored.
    """
    from app.modules.progress import service as prog
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    public_node = _node(None)
    # A platform question, so the session is legitimately startable at all.
    _question(public_node, None, statement=f"shared {uuid.uuid4().hex[:8]}")
    victim = _question(public_node, org_b, statement=f"B private {uuid.uuid4().hex[:8]}")

    student = _student_of(org_a)
    from app.modules.auth import repositories as auth_repo

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, student["user_id"])
        session = prog.start_session(db, user, mode="free", node_id=public_node, ctx=None)
        with pytest.raises(Exception) as exc:
            prog.answer_question(db, user, session.id, question_id=victim, given="A")
        message = str(exc.value)
        assert "not_found" in message or "Question not found" in message, (
            "another school's question was answerable: " + str(exc.value)
        )
    finally:
        db.close()


def test_a_practice_session_does_not_draw_from_other_schools_questions():
    """`published_questions_in` is what a session is built from."""
    from app.modules.progress import repositories as prog_repo
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    public_node = _node(None)
    mine = _question(public_node, org_a, statement=f"mine {uuid.uuid4().hex[:8]}")
    theirs = _question(public_node, org_b, statement=f"theirs {uuid.uuid4().hex[:8]}")

    db = SessionLocal()
    try:
        ids = {q.id for q in prog_repo.published_questions_in(db, {public_node}, org_a)}
        assert mine in ids, "a school's own question must be drawable"
        assert theirs not in ids, "another school's question must never be drawn"
    finally:
        db.close()


def test_published_questions_in_keeps_the_old_signature():
    """No tenant means the platform view, as everywhere else (D-080)."""
    from app.modules.progress import repositories as prog_repo
    from tests.test_tenant_isolation import _make_org

    org_b = _make_org()
    public_node = _node(None)
    shared = _question(public_node, None, statement=f"shared {uuid.uuid4().hex[:8]}")
    theirs = _question(public_node, org_b, statement=f"theirs {uuid.uuid4().hex[:8]}")

    db = SessionLocal()
    try:
        ids = {q.id for q in prog_repo.published_questions_in(db, {public_node})}
        assert shared in ids
        assert theirs not in ids
    finally:
        db.close()


def test_the_question_query_sites_are_all_scoped():
    """A sweep, so the next `select(Question)` cannot forget the tenant.

    Checked rather than listed: every `select(Question)` outside the repository
    helpers must carry a tenant predicate, or be in `admin_router` (D-121's
    admin list, which has its own test).
    """
    import ast
    import pathlib

    app = pathlib.Path(__file__).resolve().parents[1] / "app"
    offenders = []
    for path in sorted(app.rglob("*.py")):
        if path.name in ("repositories.py", "admin_router.py"):
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for node in ast.walk(fn):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = getattr(func, "id", None) or getattr(func, "attr", None)
                if name != "select" or not node.args:
                    continue
                target = node.args[0]
                if getattr(target, "id", None) != "Question":
                    continue
                caller = ast.unparse(fn)
                # A tenant predicate is either inline or one of the small named
                # helpers that build it -- matching on the name keeps this from
                # becoming a list of the sites that already exist. The predicate
                # lives in a `where(...)` chained onto the select, which is not
                # part of the select call's own args, so read the whole function.
                if any(
                    marker in caller
                    for marker in (
                        "organization_id",
                        "writable_by",
                        "_visible_to(",
                        "_readable_by(",
                    )
                ):
                    continue
                offenders.append(f"{path.relative_to(app.parent)}:{node.lineno} in {fn.name}()")
    assert not offenders, "questions selected with no tenant predicate:\n  " + "\n  ".join(offenders)


def test_question_rows_are_still_tenant_owned():
    """Sanity: the fixtures really do create tenant-owned questions."""
    from tests.test_tenant_isolation import _make_org

    org_b = _make_org()
    public_node = _node(None)
    qid = _question(public_node, org_b, statement=f"owned {uuid.uuid4().hex[:8]}")
    db = SessionLocal()
    try:
        row = db.execute(select(Question).where(Question.id == qid)).scalar_one()
        assert row.organization_id == org_b
    finally:
        db.close()
