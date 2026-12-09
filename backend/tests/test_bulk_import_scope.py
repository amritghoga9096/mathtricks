"""Phase 26 (D-122): the bulk importer was the last unscoped write path.

`import_questions` resolves each row's `node_path` through
`_resolve_node_path`, which walked the content tree with
`get_node_by_slug(db, parent_id, slug)` -- no tenant argument at all. A path is
just words a teacher types, so any school admin could name another school's
topic and have questions written into it.

And the import built its own `Question(...)` rows, so it did not inherit
D-121's owner-stamping either: those questions were stored as platform
content, i.e. handed to every school. Two defects stacked, and the second
republished whatever the first misplaced.
"""

import uuid

from sqlalchemy import select

from app.db.models.content import ContentNode, Question
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _topic(org, tag: str) -> uuid.UUID:
    node = ContentNode(
        id=uuid.uuid4(),
        parent_id=None,
        type="category",
        slug=f"topic-{tag}",
        title=f"Topic {tag}",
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


def _ctx(org):
    from app.modules.auth.deps import RequestContext

    return RequestContext(
        ip="127.0.0.1", request_id="test", user_agent="pytest", organization_id=org
    )


def _import_as(email: str, org, node_path: str, statement: str) -> dict:
    from app.modules.auth import repositories as auth_repo
    from app.modules.content import service

    db = SessionLocal()
    try:
        admin = auth_repo.get_user_by_email(db, email)
        assert admin is not None
        return service.import_questions(
            db,
            admin,
            [
                {
                    "node_path": node_path,
                    "type": "numeric",
                    "statement": statement,
                    "answer": "42",
                }
            ],
            _ctx(org),
        )
    finally:
        db.close()


def _questions_in(node_id) -> list[Question]:
    db = SessionLocal()
    try:
        return list(
            db.execute(select(Question).where(Question.node_id == node_id))
            .scalars()
            .all()
        )
    finally:
        db.close()


def test_a_school_cannot_import_into_another_schools_topic(client):
    """A path is typed by hand, so guessing another tenant's is trivial."""
    from tests.test_org_admin_scope import _org_member
    from tests.test_tenant_isolation import _make_org

    org_a, org_b = _make_org(), _make_org()
    tag = uuid.uuid4().hex[:8]
    a_topic = _topic(org_a, tag)
    _, email_b = _org_member(org_b, role="org_admin")

    _import_as(email_b, org_b, f"Topic {tag}", "INJECTED BY B")

    assert _questions_in(a_topic) == [], (
        "another school's import wrote into this school's topic"
    )


def test_an_imported_question_belongs_to_the_importing_school(client):
    """D-121 fixed `create_question`; the importer built its own rows and missed it."""
    from tests.test_org_admin_scope import _org_member
    from tests.test_tenant_isolation import _make_org

    org_b = _make_org()
    tag = uuid.uuid4().hex[:8]
    b_topic = _topic(org_b, tag)
    _, email_b = _org_member(org_b, role="org_admin")

    result = _import_as(email_b, org_b, f"Topic {tag}", "B's own import")
    assert result["inserted"] == 1, result["errors"]

    rows = _questions_in(b_topic)
    assert len(rows) == 1
    assert rows[0].organization_id == org_b, (
        "an imported question was stored as platform-wide content"
    )


def test_a_school_can_still_import_into_its_own_topic(client):
    """The guard against over-correction: importing still works."""
    from tests.test_org_admin_scope import _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    tag = uuid.uuid4().hex[:8]
    own_topic = _topic(org, tag)
    _, email = _org_member(org, role="org_admin")

    result = _import_as(email, org, f"Topic {tag}", "Own import")
    assert result["inserted"] == 1, result["errors"]
    assert len(_questions_in(own_topic)) == 1


def test_platform_staff_can_still_import_into_platform_topics(client):
    """Platform staff act with no tenant; their tree must remain writable."""
    from app.modules.content import service
    from tests.test_org_admin_scope import _platform_admin

    tag = uuid.uuid4().hex[:8]
    platform_topic = _topic(None, tag)
    _, email = _platform_admin()

    from app.modules.auth import repositories as auth_repo

    db = SessionLocal()
    try:
        admin = auth_repo.get_user_by_email(db, email)
        result = service.import_questions(
            db,
            admin,
            [
                {
                    "node_path": f"Topic {tag}",
                    "type": "numeric",
                    "statement": "Platform import",
                    "answer": "42",
                }
            ],
            _ctx(None),
        )
    finally:
        db.close()

    assert result["inserted"] == 1, result["errors"]
    assert len(_questions_in(platform_topic)) == 1
