"""Organization lifecycle — /admin/orgs (Phase 17, D-068 §3–4).

Covers the two invariants the service exists to protect: roster and grants
move together, and an organization can never be left without an owner.
"""

import uuid

from app.core.security import hash_password
from app.db.models.auth import UserRole
from app.db.models.organization import Organization
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from app.modules.orgs import repositories as org_repo
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Adm1n-Secure-Pass!"
ADMIN_EMAIL = "org-admin@example.com"


def _uniq(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _make_user(email: str | None = None) -> tuple[uuid.UUID, str]:
    db = SessionLocal()
    try:
        address = email or f"{_uniq('member')}@example.com"
        user = repo.create_user(
            db,
            email=address,
            password_hash=hash_password(PW),
            display_name=address.split("@")[0],
            email_verified=True,
        )
        db.commit()
        return user.id, address
    finally:
        db.close()


def _make_platform_admin() -> str:
    """Reuse one admin so the per-IP login limiter is not tripped."""
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, ADMIN_EMAIL)
        if user is None:
            user = repo.create_user(
                db,
                email=ADMIN_EMAIL,
                password_hash=hash_password(PW),
                display_name="Org Admin",
                email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key="platform_admin")
            db.commit()
        return ADMIN_EMAIL
    finally:
        db.close()


def _ui_login(client) -> None:
    resp = client.post(
        "/admin/login",
        data={"email": _make_platform_admin(), "password": PW},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert client.cookies.get("admin_session")


def _create_org(client, *, name: str, slug: str, owner_email: str | None = None):
    data = {"name": name, "slug": slug, "plan_key": "", "owner_email": owner_email or ""}
    return client.post("/admin/orgs", data=data, follow_redirects=False)


def _org_by_slug(slug: str) -> Organization:
    db = SessionLocal()
    try:
        org = org_repo.get_organization_by_slug(db, slug)
        assert org is not None, f"org {slug} missing"
        db.expunge(org)
        return org
    finally:
        db.close()


def test_orgs_page_requires_permission(client):
    _make_user()
    # Not logged in at all → login redirect.
    assert client.get("/admin/orgs", follow_redirects=False).status_code == 303


def test_create_org_and_see_it_listed(client):
    _ui_login(client)
    slug = _uniq("school")
    resp = _create_org(client, name="Springfield High", slug=slug)
    assert resp.status_code == 303
    org = _org_by_slug(slug)

    page = client.get("/admin/orgs")
    assert page.status_code == 200
    assert "Springfield High" in page.text
    assert slug in page.text

    detail = client.get(f"/admin/orgs/{org.id}")
    assert detail.status_code == 200
    assert "Add member" in detail.text


def test_seeded_plans_are_catalogue_only(client):
    _ui_login(client)
    db = SessionLocal()
    try:
        plans = org_repo.list_plans(db)
        keys = {p.key for p in plans}
        assert {"free", "school"} <= keys
        # Nothing may claim to charge before a provider exists (D-068 §4).
        assert all(p.price_cents == 0 for p in plans)
    finally:
        db.close()


def test_duplicate_slug_is_refused(client):
    _ui_login(client)
    slug = _uniq("dup")
    assert _create_org(client, name="First", slug=slug).status_code == 303
    again = _create_org(client, name="Second", slug=slug)
    assert again.status_code == 409
    assert "already in use" in again.text


def test_bad_slug_is_refused(client):
    _ui_login(client)
    resp = _create_org(client, name="Bad Slug Org", slug="Not A Slug!")
    assert resp.status_code == 400
    assert "lower-case" in resp.text


def test_owner_added_with_roster_and_grant_together(client):
    _ui_login(client)
    owner_id, owner_email = _make_user()
    slug = _uniq("owner-org")
    _create_org(client, name="Owner Org", slug=slug, owner_email=owner_email)
    org = _org_by_slug(slug)

    db = SessionLocal()
    try:
        member = org_repo.get_member(db, org.id, owner_id)
        assert member is not None
        assert member.role_key == "org_owner"
        assert member.status == "active"
        assert member.joined_at is not None
        # ...and the authorization row exists in that tenant only.
        roles = repo.get_user_role_keys(db, owner_id, org.id)
        assert "org_owner" in roles
        assert repo.get_user_role_keys(db, owner_id, None) == []
    finally:
        db.close()


def test_add_and_remove_member_keeps_grants_in_sync(client):
    _ui_login(client)
    slug = _uniq("member-org")
    _create_org(client, name="Member Org", slug=slug)
    org = _org_by_slug(slug)
    user_id, email = _make_user()

    resp = client.post(
        f"/admin/orgs/{org.id}/members",
        data={"email": email, "role_key": "teacher"},
        follow_redirects=False,
    )
    assert resp.status_code == 303

    db = SessionLocal()
    try:
        member = org_repo.get_member(db, org.id, user_id)
        assert member is not None and member.role_key == "teacher"
        assert "content.manage" in repo.get_user_permission_keys(db, user_id, org.id)
    finally:
        db.close()

    removed = client.post(
        f"/admin/orgs/{org.id}/members/{user_id}/remove", follow_redirects=False
    )
    assert removed.status_code == 303

    db = SessionLocal()
    try:
        member = org_repo.get_member(db, org.id, user_id)
        assert member.status == "removed"
        # Removed means no grants at all in that tenant.
        assert repo.get_user_permission_keys(db, user_id, org.id) == []
        rows = db.query(UserRole).filter_by(user_id=user_id, organization_id=org.id).all()
        assert rows == []
    finally:
        db.close()


def test_last_owner_cannot_be_removed(client):
    _ui_login(client)
    owner_id, owner_email = _make_user()
    slug = _uniq("solo-owner")
    _create_org(client, name="Solo Owner", slug=slug, owner_email=owner_email)
    org = _org_by_slug(slug)

    resp = client.post(
        f"/admin/orgs/{org.id}/members/{owner_id}/remove", follow_redirects=False
    )
    assert resp.status_code == 303
    location = resp.headers["location"]
    # The guard fires before any write: the owner is still active below.
    assert "error=" in location
    assert "at%20least%20one%20owner" in location

    db = SessionLocal()
    try:
        member = org_repo.get_member(db, org.id, owner_id)
        assert member.status == "active"
    finally:
        db.close()


def test_owner_can_be_removed_when_another_remains(client):
    _ui_login(client)
    first_id, first_email = _make_user()
    second_id, second_email = _make_user()
    slug = _uniq("two-owners")
    _create_org(client, name="Two Owners", slug=slug, owner_email=first_email)
    org = _org_by_slug(slug)
    client.post(
        f"/admin/orgs/{org.id}/members",
        data={"email": second_email, "role_key": "org_owner"},
        follow_redirects=False,
    )

    client.post(f"/admin/orgs/{org.id}/members/{first_id}/remove", follow_redirects=False)
    db = SessionLocal()
    try:
        assert org_repo.get_member(db, org.id, first_id).status == "removed"
        assert org_repo.get_member(db, org.id, second_id).status == "active"
    finally:
        db.close()


def test_suspending_an_org_locks_its_members_out(client):
    _ui_login(client)
    user_id, email = _make_user()
    slug = _uniq("suspend-me")
    _create_org(client, name="Suspendable", slug=slug)
    org = _org_by_slug(slug)
    client.post(
        f"/admin/orgs/{org.id}/members",
        data={"email": email, "role_key": "student"},
        follow_redirects=False,
    )

    body = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PW}
    )
    assert body.status_code == 200, body.text
    token = body.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    client.post(
        f"/admin/orgs/{org.id}/status",
        data={"status": "suspended"},
        follow_redirects=False,
    )

    # Existing token stops working immediately — not after it expires.
    blocked = client.get("/api/v1/auth/me", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "org_suspended"

    client.post(
        f"/admin/orgs/{org.id}/status",
        data={"status": "active"},
        follow_redirects=False,
    )
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


def test_plan_assignment_and_clearing(client):
    _ui_login(client)
    slug = _uniq("plan-org")
    _create_org(client, name="Plan Org", slug=slug)
    org = _org_by_slug(slug)

    client.post(
        f"/admin/orgs/{org.id}/plan", data={"plan_key": "school"}, follow_redirects=False
    )
    db = SessionLocal()
    try:
        refreshed = org_repo.get_organization(db, org.id)
        plan = org_repo.get_plan_by_key(db, "school")
        assert refreshed.plan_id == plan.id
    finally:
        db.close()

    client.post(
        f"/admin/orgs/{org.id}/plan", data={"plan_key": ""}, follow_redirects=False
    )
    db = SessionLocal()
    try:
        assert org_repo.get_organization(db, org.id).plan_id is None
    finally:
        db.close()


def test_unknown_plan_is_rejected(client):
    _ui_login(client)
    slug = _uniq("bad-plan")
    resp = client.post(
        "/admin/orgs",
        data={"name": "Bad Plan", "slug": slug, "plan_key": "enterprise-unlimited"},
        follow_redirects=False,
    )
    assert resp.status_code == 400
    assert "Unknown plan" in resp.text


# ---------------------------------------------------------------------------
# Self-service creation (D-075) — /api/v1/orgs
# ---------------------------------------------------------------------------

def _api_login(client, email: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PW})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_self_service_creates_a_trial_org_with_me_as_owner(client):
    _, email = _make_user()
    token = _api_login(client, email)
    slug = _uniq("myschool")

    resp = client.post(
        "/api/v1/orgs",
        json={"name": "My School", "slug": slug},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "trial"   # honest: nothing is being billed
    assert body["role"] == "org_owner"

    # The creator can immediately act inside it — no admin step required.
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}", "X-Organization-Id": body["id"]},
    ).json()
    assert me["organization_id"] == body["id"]
    assert "content.manage" in me["permissions"]

    listed = client.get(
        "/api/v1/orgs", headers={"Authorization": f"Bearer {token}"}
    ).json()["organizations"]
    assert [o["slug"] for o in listed] == [slug]


def test_self_service_refuses_a_second_org(client):
    _, email = _make_user()
    token = _api_login(client, email)
    headers = {"Authorization": f"Bearer {token}"}
    first = client.post(
        "/api/v1/orgs", json={"name": "One", "slug": _uniq("one")}, headers=headers
    )
    assert first.status_code == 201
    second = client.post(
        "/api/v1/orgs", json={"name": "Two", "slug": _uniq("two")}, headers=headers
    )
    assert second.status_code == 409
    assert "already belongs" in second.json()["error"]["message"]


def test_self_service_rejects_a_taken_slug(client):
    _, email = _make_user()
    token = _api_login(client, email)
    slug = _uniq("taken")
    assert client.post(
        "/api/v1/orgs",
        json={"name": "First", "slug": slug},
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 201

    _, other_email = _make_user()
    other_token = _api_login(client, other_email)
    dup = client.post(
        "/api/v1/orgs",
        json={"name": "Second", "slug": slug},
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert dup.status_code == 409
    assert "already in use" in dup.json()["error"]["message"]


def test_self_service_requires_authentication(client):
    resp = client.post("/api/v1/orgs", json={"name": "Anon", "slug": _uniq("anon")})
    assert resp.status_code == 401


def test_self_service_validates_the_slug(client):
    _, email = _make_user()
    token = _api_login(client, email)
    resp = client.post(
        "/api/v1/orgs",
        json={"name": "Bad", "slug": "No Spaces Allowed"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400
    assert "lower-case" in resp.json()["error"]["message"]


def test_self_service_org_is_visible_to_a_platform_admin(client):
    """A trial must not be invisible to the people who have to convert it."""
    _ui_login(client)  # reuse the module-level platform admin session
    _, email = _make_user()
    token = _api_login(client, email)
    slug = _uniq("convert-me")
    client.post(
        "/api/v1/orgs",
        json={"name": "Convert Me", "slug": slug},
        headers={"Authorization": f"Bearer {token}"},
    )

    page = client.get("/admin/orgs")
    assert page.status_code == 200
    assert "Convert Me" in page.text
    assert "trial" in page.text
