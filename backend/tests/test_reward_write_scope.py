"""Phase 31 (D-129): the reward definitions had D-120's defect too.

`gamification/repositories.get_badge` / `get_achievement` take the same
positional read predicate. Three write paths passed the caller's tenant and then
deleted or edited the result:

    update_badge, update_achievement, delete_definition
        obj = repo.get_badge(db, badge_id, getattr(ctx, "organization_id", None))

So a school's admin could edit and **hard-delete platform badges and
achievements** — the reward definitions every school shares. Verified:

    POST /admin/badges/<platform id>/delete -> 303, badge gone

**How this was found is the point.** D-128's fix widened the D-123 guard from a
hardcoded list of three helper names to a discovery pass over `repositories.py`.
The moment the guard could see `get_level`, it could also see `get_badge` and
`get_achievement` — and reported both immediately. The guard was not written for
these; it was written for the *shape*, and the shape was here.

That is the difference between fixing findings and fixing the thing that
produces them.
"""

import uuid

import pytest
from sqlalchemy import select

from app.db.models.gamification import Achievement, Badge
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _badge(org, name: str = "Badge") -> uuid.UUID:
    row = Badge(
        id=uuid.uuid4(),
        key=f"b-{uuid.uuid4().hex[:10]}",
        name=name,
        description="scope probe",
        condition={},
        organization_id=org,
    )
    db = SessionLocal()
    try:
        db.add(row)
        db.commit()
        return row.id
    finally:
        db.close()


def _achievement(org, name: str = "Achievement") -> uuid.UUID:
    row = Achievement(
        id=uuid.uuid4(),
        key=f"a-{uuid.uuid4().hex[:10]}",
        name=name,
        description="scope probe",
        condition={},
        organization_id=org,
    )
    db = SessionLocal()
    try:
        db.add(row)
        db.commit()
        return row.id
    finally:
        db.close()


def _exists(model, row_id) -> bool:
    db = SessionLocal()
    try:
        return (
            db.execute(select(model).where(model.id == row_id)).scalar_one_or_none()
            is not None
        )
    finally:
        db.close()


def _name(model, row_id) -> str | None:
    db = SessionLocal()
    try:
        row = db.execute(select(model).where(model.id == row_id)).scalar_one_or_none()
        return row.name if row else None
    finally:
        db.close()


def _school_admin(role: str = "org_admin"):
    from tests.test_org_admin_scope import _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role=role)
    return org, email


def test_a_school_admin_cannot_delete_a_platform_badge(client):
    """Deleting a shared badge removes an earned reward from every school."""
    from tests.test_org_admin_scope import _admin_login

    badge_id = _badge(None, "Platform badge")
    org, email = _school_admin()
    _admin_login(client, email, org)

    client.post(f"/admin/badges/{badge_id}/delete", follow_redirects=False)
    assert _exists(Badge, badge_id), "a school admin deleted a platform badge"


def test_a_school_admin_cannot_delete_a_platform_achievement(client):
    from tests.test_org_admin_scope import _admin_login

    achievement_id = _achievement(None, "Platform achievement")
    org, email = _school_admin()
    _admin_login(client, email, org)

    client.post(f"/admin/achievements/{achievement_id}/delete", follow_redirects=False)
    assert _exists(Achievement, achievement_id), (
        "a school admin deleted a platform achievement"
    )


def test_a_school_admin_cannot_rename_a_platform_badge(client):
    from tests.test_org_admin_scope import _admin_login

    badge_id = _badge(None, "Original platform name")
    org, email = _school_admin()
    _admin_login(client, email, org)

    client.post(
        f"/admin/badges/{badge_id}",
        data={"name": "HIJACKED", "description": "", "condition": "{}"},
        follow_redirects=False,
    )
    assert _name(Badge, badge_id) != "HIJACKED", "a school admin renamed a platform badge"


@pytest.mark.parametrize("kind", ["badge", "achievement"])
def test_a_school_can_still_manage_its_own_definitions(client, kind):
    """Over-correction guard: the owner keeps every verb on its own rows."""
    from tests.test_org_admin_scope import _admin_login

    org, email = _school_admin()
    _admin_login(client, email, org)

    if kind == "badge":
        row_id = _badge(org, "School badge")
        client.post(f"/admin/badges/{row_id}/delete", follow_redirects=False)
        assert not _exists(Badge, row_id), "a school cannot delete its own badge"
    else:
        row_id = _achievement(org, "School achievement")
        client.post(f"/admin/achievements/{row_id}/delete", follow_redirects=False)
        assert not _exists(Achievement, row_id), (
            "a school cannot delete its own achievement"
        )
