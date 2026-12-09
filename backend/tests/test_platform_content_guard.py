"""Phase 25 (D-120): a tenant admin must not write to, or kill, platform content.

**The defect.** `get_node(db, node_id, organization_id)` scopes a lookup to
"platform rows **or** this org's rows" — which is correct for *reading* (a
school legitimately sees the shared curriculum) and wrong for *writing*. Called
as `get_node(db, id, org)`, the second branch still matches
`organization_id IS NULL`, so every tenant admin could edit, publish and
delete **platform** content — the curriculum the whole product shares.

`create_node` had the mirror-image half: it never set `organization_id` at
all. A school's teacher (who holds `content.manage`) created a node, it was
stored as platform-wide, and from then on it was deletable by every other
school — including the platform's own content by the same route.

Both are the same shape: **"visible" was used where "mine" was meant.**
"""

import uuid

from sqlalchemy import select

from app.db.models.content import ContentNode
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _platform_node(title: str) -> ContentNode:
    """A real platform node, created the way the deployment creates one."""
    from app.modules.auth.deps import RequestContext
    from app.modules.auth.repositories import get_user_by_email
    from app.modules.content import service
    from tests.test_org_admin_scope import _platform_admin

    _, email = _platform_admin()
    db = SessionLocal()
    try:
        admin = get_user_by_email(db, email)
        assert admin is not None
        node = service.create_node(
            db,
            admin,
            parent_id=None,
            node_type="category",
            title=title,
            slug=f"plat-{uuid.uuid4().hex[:8]}",
            description=None,
            difficulty=None,
            estimated_minutes=None,
            display_order=0,
            ctx=RequestContext(
                ip="127.0.0.1",
                request_id="test",
                user_agent="pytest",
                organization_id=None,
            ),
        )
        assert node.organization_id is None  # platform-owned by construction
        return node
    finally:
        db.close()


def test_a_school_admin_cannot_delete_platform_content(client):
    """Deleting shared curriculum takes the textbook away from every school."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    node = _platform_node("Platform: shared curriculum")
    node_id = node.id

    org = _make_org()
    _, email = _org_member(org, role="org_admin")
    _admin_login(client, email, org)

    resp = client.post(f"/admin/content/{node_id}/delete", follow_redirects=False)
    assert resp.status_code in (303, 403)

    db = SessionLocal()
    try:
        still = db.execute(
            select(ContentNode).where(ContentNode.id == node_id)
        ).scalar_one_or_none()
        assert still is not None, "a school admin deleted platform content"
    finally:
        db.close()


def test_a_school_admin_cannot_unpublish_platform_content(client):
    """Unpublishing is quieter than deleting and just as damaging."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    node = _platform_node("Platform: published leaf")
    node_id = node.id

    db = SessionLocal()
    try:
        row = db.execute(select(ContentNode).where(ContentNode.id == node_id)).scalar_one()
        row.status = "published"
        db.commit()
    finally:
        db.close()

    org = _make_org()
    _, email = _org_member(org, role="org_admin")
    _admin_login(client, email, org)

    client.post(f"/admin/content/{node_id}/unpublish", follow_redirects=False)

    db = SessionLocal()
    try:
        row = db.execute(select(ContentNode).where(ContentNode.id == node_id)).scalar_one()
        assert row.status == "published", "a school admin unpublished platform content"
    finally:
        db.close()


def test_a_school_admin_cannot_rename_platform_content(client):
    """An edit is a write. The tree is shared, not copied per tenant."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    node = _platform_node("Platform: original title")
    node_id = node.id
    slug = f"plat-{uuid.uuid4().hex[:8]}"

    org = _make_org()
    _, email = _org_member(org, role="org_admin")
    _admin_login(client, email, org)

    client.post(
        f"/admin/content/{node_id}",
        data={"title": "HIJACKED BY A SCHOOL", "slug": slug, "display_order": "0"},
        follow_redirects=False,
    )

    db = SessionLocal()
    try:
        row = db.execute(select(ContentNode).where(ContentNode.id == node_id)).scalar_one()
        assert row.title != "HIJACKED BY A SCHOOL", "a school admin renamed platform content"
    finally:
        db.close()


def test_content_a_school_creates_belongs_to_that_school(client):
    """The other half: what a tenant admin creates must not become platform-wide.

    A teacher holds `content.manage`, so this is reachable by a normal school
    user, not only by an owner. Before the fix the node landed with
    `organization_id = NULL` and was therefore visible to (and editable by)
    every other school.
    """
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role="teacher")
    _admin_login(client, email, org)

    slug = f"school-{uuid.uuid4().hex[:8]}"
    client.post(
        "/admin/content/new",
        data={
            "node_type": "category",
            "title": "School-only node",
            "slug": slug,
            "display_order": "0",
        },
        follow_redirects=False,
    )

    db = SessionLocal()
    try:
        node = db.execute(select(ContentNode).where(ContentNode.slug == slug)).scalar_one_or_none()
        assert node is not None, "the create was silently refused"
        assert node.organization_id == org, "a school's node was stored as platform-wide content"
    finally:
        db.close()


def test_a_schools_own_node_stays_editable_by_that_school(client):
    """The fix must not lock a tenant out of its own tree."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role="org_admin")
    _admin_login(client, email, org)

    slug = f"own-{uuid.uuid4().hex[:8]}"
    client.post(
        "/admin/content/new",
        data={
            "node_type": "category",
            "title": "Our own topic",
            "slug": slug,
            "display_order": "0",
        },
        follow_redirects=False,
    )

    db = SessionLocal()
    try:
        node = db.execute(select(ContentNode).where(ContentNode.slug == slug)).scalar_one()
        node_id = node.id
    finally:
        db.close()

    client.post(f"/admin/content/{node_id}/delete", follow_redirects=False)

    db = SessionLocal()
    try:
        gone = db.execute(select(ContentNode).where(ContentNode.id == node_id)).scalar_one_or_none()
        assert gone is None, "a school cannot delete its own node"
    finally:
        db.close()
