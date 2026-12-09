"""Phase 30 (D-128): the level write paths had D-120's defect, one module over.

`progress/repositories.get_level(db, level_id, organization_id)` is the *read*
predicate: it returns platform levels **or** this tenant's. Every write path in
`progress/service.py` passed the caller's tenant to it and then acted on the
result:

    update_level, set_level_status, delete_level
        level = repo.get_level(db, level_id, getattr(ctx, "organization_id", None))

So a school's admin could unpublish and **hard-delete platform levels** — the
graded content every school shares. Verified through the admin UI:

    POST /admin/levels/<platform id>/unpublish  -> 303, level now `draft`
    POST /admin/levels/<platform id>/delete     -> 303, level gone

Why the D-123 guard did not catch this: that test knows three helper names
(`get_node`, `get_question`, `get_node_by_slug`). `get_level` was not in the set,
so the whole module was unchecked. That is the guard's stated limitation, and it
is exactly the hole it fell through — the fix here includes widening it.
"""

import uuid

from sqlalchemy import select

from app.db.models.content import ContentNode
from app.db.models.progress import Level
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _node(org) -> uuid.UUID:
    node = ContentNode(
        id=uuid.uuid4(),
        parent_id=None,
        type="category",
        slug=f"lv-{uuid.uuid4().hex[:8]}",
        title="Level scope topic",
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


def _level(node_id, org, status: str = "published") -> uuid.UUID:
    level = Level(
        id=uuid.uuid4(),
        node_id=node_id,
        name=f"Level {uuid.uuid4().hex[:6]}",
        status=status,
        organization_id=org,
    )
    db = SessionLocal()
    try:
        db.add(level)
        db.commit()
        return level.id
    finally:
        db.close()


def _row(level_id):
    db = SessionLocal()
    try:
        return db.execute(select(Level).where(Level.id == level_id)).scalar_one_or_none()
    finally:
        db.close()


def _school_admin(role: str = "org_admin"):
    from tests.test_org_admin_scope import _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role=role)
    return org, email


def test_a_school_admin_cannot_unpublish_a_platform_level(client):
    """One school removing shared graded content from every school."""
    from tests.test_org_admin_scope import _admin_login

    platform_node = _node(None)
    level_id = _level(platform_node, None, status="published")

    org, email = _school_admin()
    _admin_login(client, email, org)
    client.post(f"/admin/levels/{level_id}/unpublish", follow_redirects=False)

    row = _row(level_id)
    assert row is not None
    assert row.status == "published", "a school admin unpublished a platform level"


def test_a_school_admin_cannot_delete_a_platform_level(client):
    from tests.test_org_admin_scope import _admin_login

    platform_node = _node(None)
    level_id = _level(platform_node, None)

    org, email = _school_admin()
    _admin_login(client, email, org)
    client.post(f"/admin/levels/{level_id}/delete", follow_redirects=False)

    assert _row(level_id) is not None, "a school admin deleted a platform level"


def test_a_school_admin_cannot_edit_a_platform_level(client):
    from tests.test_org_admin_scope import _admin_login

    platform_node = _node(None)
    level_id = _level(platform_node, None)
    original = _row(level_id).name

    org, email = _school_admin()
    _admin_login(client, email, org)
    client.post(
        f"/admin/levels/{level_id}",
        data={"name": "HIJACKED BY A SCHOOL", "question_count": "10"},
        follow_redirects=False,
    )

    assert _row(level_id).name == original, "a school admin renamed a platform level"


def test_a_school_can_still_manage_its_own_levels(client):
    """The guard against over-correction: the owner keeps every verb."""
    from tests.test_org_admin_scope import _admin_login

    org, email = _school_admin()
    own_node = _node(org)
    level_id = _level(own_node, org)

    _admin_login(client, email, org)

    client.post(f"/admin/levels/{level_id}/unpublish", follow_redirects=False)
    assert _row(level_id).status == "draft", "a school cannot unpublish its own level"

    client.post(f"/admin/levels/{level_id}/publish", follow_redirects=False)
    assert _row(level_id).status == "published", "a school cannot publish its own level"

    client.post(f"/admin/levels/{level_id}/delete", follow_redirects=False)
    assert _row(level_id) is None, "a school cannot delete its own level"
