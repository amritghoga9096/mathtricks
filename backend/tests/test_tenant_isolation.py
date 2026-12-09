"""Tenant isolation (Phase 17, D-068) — the promise TESTING_GUIDE.md makes.

Two organizations, two teachers, two private content trees. What must hold:
platform grants work everywhere, an org grant works **only** inside its
tenant, and no student can read another school's content.
"""

import uuid

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models.content import ContentNode
from app.db.models.organization import Organization
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from tests.conftest import requires_db

pytestmark = requires_db

STRONG_PW = "Adm1n-Secure-Pass!"


def _uniq(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _make_org(*, status: str = "active") -> uuid.UUID:
    db = SessionLocal()
    try:
        slug = _uniq("org")
        org = Organization(id=uuid.uuid4(), name=slug.title(), slug=slug, status=status)
        db.add(org)
        db.commit()
        return org.id
    finally:
        db.close()


def _make_user(*, member_of: uuid.UUID | None = None) -> tuple[uuid.UUID, str]:
    db = SessionLocal()
    try:
        email = f"{_uniq('tenant')}@example.com"
        user = repo.create_user(
            db,
            email=email,
            password_hash=hash_password(STRONG_PW),
            # Unique per user: the leaderboard keys on display name, so
            # shared names would make isolation assertions meaningless.
            display_name=f"learner-{email.split('@')[0][-6:]}",
            email_verified=True,
        )
        if member_of is not None:
            user.organization_id = member_of
        db.commit()
        return user.id, email
    finally:
        db.close()


def _grant(user_id: uuid.UUID, role_key: str, org: uuid.UUID | None) -> None:
    db = SessionLocal()
    try:
        repo.assign_role(db, user_id=user_id, role_key=role_key, organization_id=org)
        db.commit()
    finally:
        db.close()


def _login(client, email: str) -> str:
    """Admin login — only privileged roles may use it (D-018)."""
    resp = client.post(
        "/api/v1/auth/admin/login", json={"email": email, "password": STRONG_PW}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _question(node_id, *, prompt: str, org: uuid.UUID | None = None) -> uuid.UUID:
    from app.db.models.content import Question

    db = SessionLocal()
    try:
        q = Question(
            id=uuid.uuid4(),
            node_id=node_id,
            type="mcq",
            statement=prompt,
            answer={"value": 4},
            options=[{"key": "a", "text": "3"}, {"key": "b", "text": "4"}],
            difficulty="beginner",
            marks=1,
            scoring={"mode": "exact"},
            status="published",
            language="en",
            content_version=1,
            organization_id=org,
            source="platform",
            meta={},
        )
        db.add(q)
        db.commit()
        return q.id
    finally:
        db.close()


def _level(*, org: uuid.UUID | None, title: str, node_id: uuid.UUID | None = None, status: str = "published") -> uuid.UUID:
    from app.db.models.progress import Level

    if node_id is None:
        node_id = _node(org=org, title=f"level host {title}")
    db = SessionLocal()
    try:
        lv = Level(
            id=uuid.uuid4(),
            node_id=node_id,
            name=title,
            display_order=0,
            question_count=1,
            min_accuracy_pct=0,
            status=status,
            organization_id=org,
        )
        db.add(lv)
        db.commit()
        return lv.id
    finally:
        db.close()


def _admin_ui_login(client, email: str) -> None:
    """HTML form login — this is what sets the `admin_session` cookie."""
    resp = client.post(
        "/admin/login",
        data={"email": email, "password": STRONG_PW},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text


def _student_login(client, email: str) -> str:
    """Regular login — the student path; sets no admin cookie."""
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": STRONG_PW}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token: str, org: uuid.UUID | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if org is not None:
        headers["X-Organization-Id"] = str(org)
    return headers


# ---------------------------------------------------------------------------
# Permission scoping
# ---------------------------------------------------------------------------

def test_org_grant_does_not_leak_outside_its_tenant():
    org_a = _make_org()
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)

    db = SessionLocal()
    try:
        # Inside the tenant the grant applies.
        assert "content.manage" in repo.get_user_permission_keys(db, user_id, org_a)
        # Without a tenant context it must NOT — this was the defect (D-067).
        assert repo.get_user_permission_keys(db, user_id, None) == []
        # In a different tenant it must NOT either.
        assert repo.get_user_permission_keys(db, user_id, _make_org()) == []
    finally:
        db.close()


def test_platform_grant_applies_everywhere():
    org_a = _make_org()
    user_id, _ = _make_user(member_of=org_a)
    _grant(user_id, "platform_admin", None)

    db = SessionLocal()
    try:
        platform = set(repo.get_user_permission_keys(db, user_id, None))
        # platform_admin holds everything except secrets.manage (D-018).
        assert "content.manage" in platform
        assert "secrets.manage" not in platform
        # ...and still holds them while acting inside a tenant.
        inside = set(repo.get_user_permission_keys(db, user_id, org_a))
        assert "content.manage" in inside
    finally:
        db.close()


def test_member_header_is_enforced_over_http(client):
    org_a = _make_org()
    org_b = _make_org()
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    token = _login(client, email)

    # Own tenant: reported back, permissions visible.
    me = client.get("/api/v1/auth/me", headers=_auth(token, org_a))
    assert me.status_code == 200, me.text
    assert me.json()["organization_id"] == str(org_a)
    assert "content.manage" in me.json()["permissions"]

    # Another tenant: refused outright rather than silently downgraded.
    other = client.get("/api/v1/auth/me", headers=_auth(token, org_b))
    assert other.status_code == 403

    # No header, single membership: auto-selected (no need for the app to
    # know its org id on day one).
    auto = client.get("/api/v1/auth/me", headers=_auth(token))
    assert auto.json()["organization_id"] == str(org_a)

    # Malformed header is a 400, not a crash or a silent platform fallback.
    bad = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}", "X-Organization-Id": "nope"},
    )
    assert bad.status_code == 400


def test_me_without_membership_is_platform_scoped(client):
    _, email = _make_user()
    token = _student_login(client, email)
    me = client.get("/api/v1/auth/me", headers=_auth(token))
    assert me.status_code == 200
    assert me.json()["organization_id"] is None


# ---------------------------------------------------------------------------
# Content visibility
# ---------------------------------------------------------------------------

def _node(*, org: uuid.UUID | None, title: str) -> uuid.UUID:
    db = SessionLocal()
    try:
        parent = ContentNode(
            id=uuid.uuid4(),
            parent_id=None,
            type="category",
            slug=_uniq("cat"),
            title=title,
            display_order=0,
            status="published",
            organization_id=org,
        )
        db.add(parent)
        db.commit()
        return parent.id
    finally:
        db.close()


def test_student_cannot_read_another_tenants_content(client):
    org_a = _make_org()
    org_b = _make_org()
    own_node = _node(org=org_a, title="A private")
    foreign_node = _node(org=org_b, title="B private")
    platform_node = _node(org=None, title="Platform public")

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "student", org_a)
    token = _student_login(client, email)
    headers = _auth(token, org_a)

    # Visible: platform + own tenant.
    assert client.get(f"/api/v1/math/nodes/{own_node}", headers=headers).status_code == 200
    assert (
        client.get(f"/api/v1/math/nodes/{platform_node}", headers=headers).status_code
        == 200
    )
    # Hidden: the other tenant's node looks exactly like a missing one.
    foreign = client.get(f"/api/v1/math/nodes/{foreign_node}", headers=headers)
    assert foreign.status_code == 404
    assert (
        client.get(f"/api/v1/math/nodes/{foreign_node}/questions", headers=headers)
        .status_code
        == 404
    )


def test_tree_lists_platform_plus_own_tenant_only(client):
    org_a = _make_org()
    org_b = _make_org()
    _node(org=org_a, title="A tree")
    _node(org=org_b, title="B tree")
    _node(org=None, title="Platform tree")

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "student", org_a)
    token = _student_login(client, email)

    titles = {
        n["title"]
        for n in client.get("/api/v1/math/tree", headers=_auth(token, org_a)).json()
    }
    assert "A tree" in titles
    assert "Platform tree" in titles
    assert "B tree" not in titles


def test_platform_user_without_tenant_sees_only_platform_content(client):
    org_a = _make_org()
    _node(org=org_a, title="Org only")
    _node(org=None, title="Platform only")

    _, email = _make_user()
    token = _student_login(client, email)
    titles = {
        n["title"]
        for n in client.get("/api/v1/math/tree", headers=_auth(token)).json()
    }
    assert "Platform only" in titles
    assert "Org only" not in titles


# ---------------------------------------------------------------------------
# Admin surface
# ---------------------------------------------------------------------------

def test_tenant_admin_admin_page_is_scoped_to_its_content(client):
    org_a = _make_org()
    org_b = _make_org()
    _node(org=org_a, title="A admin tree")
    _node(org=org_b, title="B admin tree")

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    assert client.cookies.get("admin_session"), "form login must set the cookie"

    page = client.get("/admin/content")
    assert page.status_code == 200, page.text
    assert "A admin tree" in page.text
    assert "B admin tree" not in page.text


def test_admin_page_without_content_permission_is_refused(client):
    """`manager` is privileged (users.view/analytics.view) but has no content.manage."""
    org_a = _make_org()
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "manager", org_a)
    _admin_ui_login(client, email)

    resp = client.get("/admin/content")
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Tenant switcher (D-071)
# ---------------------------------------------------------------------------

def test_switcher_cookie_selects_a_member_tenant(client):
    org_a = _make_org()
    org_b = _make_org()
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _grant(user_id, "org_owner", org_b)
    _admin_ui_login(client, email)

    # Two memberships → a deterministic default tenant (not the platform
    # view, which would 403: an org_owner holds no platform grants).
    page = client.get("/admin/content")
    assert page.status_code == 200
    assert "Working in" in page.text
    default = client.get("/admin/orgs").text
    assert "Working in" in default

    switched = client.post(
        "/admin/switch-org",
        data={"org_id": str(org_b), "next": "/admin/content"},
        follow_redirects=False,
    )
    assert switched.status_code == 303
    assert switched.headers["location"] == "/admin/content"
    assert client.cookies.get("admin_org") == str(org_b)

    # ...and the choice actually reaches the pages.
    assert "Working in" in client.get("/admin/content").text


def test_switcher_ignores_a_tenant_the_user_does_not_belong_to(client):
    org_a = _make_org()
    foreign = _make_org()
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    resp = client.post(
        "/admin/switch-org",
        data={"org_id": str(foreign), "next": "/admin/content"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    # Not a member ⇒ the cookie falls back to the platform view, never
    # widens access. The forged value is not echoed back.
    assert client.cookies.get("admin_org") == "platform"


def test_switcher_cookie_changes_what_the_content_page_shows(client):
    org_a = _make_org()
    org_b = _make_org()
    _node(org=org_a, title="A switcher tree")
    _node(org=org_b, title="B switcher tree")
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _grant(user_id, "org_owner", org_b)
    _admin_ui_login(client, email)

    client.post("/admin/switch-org", data={"org_id": str(org_a), "next": "/admin/content"})
    in_a = client.get("/admin/content").text
    assert "A switcher tree" in in_a
    assert "B switcher tree" not in in_a

    client.post("/admin/switch-org", data={"org_id": str(org_b), "next": "/admin/content"})
    in_b = client.get("/admin/content").text
    assert "B switcher tree" in in_b
    assert "A switcher tree" not in in_b


def test_switcher_rejects_open_redirects(client):
    org_a = _make_org()
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    for target in ("https://evil.example/", "//evil.example", "/api/v1/auth/me"):
        resp = client.post(
            "/admin/switch-org",
            data={"org_id": str(org_a), "next": target},
            follow_redirects=False,
        )
        assert resp.status_code == 303
        assert resp.headers["location"] == "/admin/"


def test_garbage_cookie_does_not_break_the_dashboard(client):
    org_a = _make_org()
    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    client.cookies.set("admin_org", "not-a-uuid", path="/admin")
    page = client.get("/admin/content")
    assert page.status_code == 200  # ignored entirely, falls back to membership

    # The page still knows which tenant it is in.
    assert "Working in" in page.text


def test_switcher_requires_an_admin_session(client):
    resp = client.post(
        "/admin/switch-org", data={"org_id": "platform"}, follow_redirects=False
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/login"


# ---------------------------------------------------------------------------
# Leaderboard (D-074)
# ---------------------------------------------------------------------------

def _award_xp(user_id: uuid.UUID, amount: int, organization_id=None) -> None:
    from app.core.ids import uuid7
    from app.db.models.gamification import XpLedger

    db = SessionLocal()
    try:
        db.add(
            XpLedger(
                id=uuid7(),
                user_id=user_id,
                delta=amount,
                balance_after=amount,
                reason="practice",
                source_type="attempt",
                organization_id=organization_id,
            )
        )
        db.commit()
    finally:
        db.close()


def test_leaderboard_shows_only_my_school(client):
    org_a = _make_org()
    org_b = _make_org()
    me_id, my_email = _make_user(member_of=org_a)
    mate_id, _ = _make_user(member_of=org_a)
    rival_id, _ = _make_user(member_of=org_b)
    # Membership in the org is what makes the header valid; the role itself
    # carries no permissions (the seed gives `student` none).
    for uid, org in ((me_id, org_a), (mate_id, org_a), (rival_id, org_b)):
        _grant(uid, "student", org)

    # XP carries the tenant it was earned in.
    _award_xp(mate_id, 500, org_a)   # same school
    _award_xp(rival_id, 900, org_b)  # other school, more XP
    _award_xp(me_id, 100, org_a)
    _award_xp(me_id, 50, None)       # platform XP must not leak in either

    token = _student_login(client, my_email)
    body = client.get("/api/v1/leaderboard", headers=_auth(token, org_a)).json()

    names = [row["name"] for row in body["entries"]]
    assert body["organization_id"] == str(org_a)
    assert _name_of(mate_id) in names
    assert _name_of(me_id) in names
    # The 900 XP learner from the other school is absent: this is my school's
    # ranking, not a cross-tenant one.
    assert _name_of(rival_id) not in names
    # And the platform-scoped grant does not smuggle extra XP in.
    xp_by_name = {row["name"]: row["xp"] for row in body["entries"]}
    assert xp_by_name[_name_of(me_id)] == 100


def _name_of(user_id: uuid.UUID) -> str:
    db = SessionLocal()
    try:
        return repo.get_user_by_id(db, user_id).display_name
    finally:
        db.close()


def test_leaderboard_without_membership_stays_platform_only(client):
    user_id, email = _make_user()
    _award_xp(user_id, 200, None)
    token = _student_login(client, email)
    body = client.get("/api/v1/leaderboard", headers=_auth(token)).json()
    assert body["organization_id"] is None
    assert _name_of(user_id) in [row["name"] for row in body["entries"]]


# ---------------------------------------------------------------------------
# Cross-tenant attack surface (Phase 18 gate, SYSTEM_ARCHITECTURE §9)
# ---------------------------------------------------------------------------

def _admin_ui_login(client, email: str) -> None:
    resp = client.post(
        "/admin/login",
        data={"email": email, "password": "Adm1n-Secure-Pass!"},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text


def test_tenant_admin_cannot_open_another_orgs_node_in_the_admin_ui(client):
    """The admin content pages took a raw node id with no tenant check."""
    org_a = _make_org()
    org_b = _make_org()
    foreign = _node(org=org_b, title="B secret admin node")

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    page = client.get(f"/admin/content/{foreign}", follow_redirects=False)
    # Redirected out, not rendered: knowing the uuid must not be enough.
    assert page.status_code == 303
    assert page.headers["location"].startswith("/admin/content")

    # And the page they land on does not leak the title either.
    listing = client.get("/admin/content")
    assert "B secret admin node" not in listing.text


def test_tenant_admin_cannot_edit_another_orgs_node(client):
    org_a = _make_org()
    org_b = _make_org()
    foreign = _node(org=org_b, title="B editable node")

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    resp = client.post(
        f"/admin/content/{foreign}",
        data={"title": "Hijacked by tenant A", "slug": "hijacked", "type": "category"},
        follow_redirects=False,
    )
    assert resp.status_code in (303, 404, 403)

    db = SessionLocal()
    try:
        node = db.execute(
            select(ContentNode).where(ContentNode.id == foreign)
        ).scalar_one()
        # The row is untouched: the write never reached it.
        assert node.title == "B editable node"
    finally:
        db.close()


def test_tenant_admin_cannot_delete_or_publish_another_orgs_node(client):
    org_a = _make_org()
    org_b = _make_org()
    foreign = _node(org=org_b, title="B durable node")

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    client.post(f"/admin/content/{foreign}/delete", follow_redirects=False)
    client.post(f"/admin/content/{foreign}/unpublish", follow_redirects=False)

    db = SessionLocal()
    try:
        node = db.execute(
            select(ContentNode).where(ContentNode.id == foreign)
        ).scalar_one()
        assert node.deleted_at is None
        assert node.status == "published"
    finally:
        db.close()


def test_student_cannot_read_another_orgs_practice_session(client):
    """Sessions are keyed by a uuid the client supplies on every call."""
    org_a = _make_org()
    org_b = _make_org()
    victim_id, _ = _make_user(member_of=org_b)
    attacker_id, attacker_email = _make_user(member_of=org_a)

    from app.core.ids import uuid7
    from app.db.models.progress import PracticeSession

    session_id = uuid7()
    db = SessionLocal()
    try:
        db.add(
            PracticeSession(
                id=session_id,
                user_id=victim_id,
                mode="free",
                organization_id=org_b,
                status="in_progress",
            )
        )
        db.commit()
    finally:
        db.close()

    _grant(attacker_id, "student", org_a)
    token = _student_login(client, attacker_email)
    headers = _auth(token, org_a)

    assert client.get(
        f"/api/v1/progress/sessions/{session_id}", headers=headers
    ).status_code == 404
    assert client.post(
        f"/api/v1/progress/sessions/{session_id}/complete", headers=headers
    ).status_code == 404


def test_tenant_admin_cannot_open_another_orgs_question_in_the_admin_ui(client):
    """Question/level/badge pages had the same raw-uuid fetch as nodes."""
    org_a = _make_org()
    org_b = _make_org()
    foreign_node = _node(org=org_b, title="B node holding a question")
    qid = _question(foreign_node, prompt="SECRET B QUESTION PROMPT", org=org_b)

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    page = client.get(f"/admin/questions/{qid}", follow_redirects=False)
    assert page.status_code == 303
    assert "SECRET B QUESTION PROMPT" not in page.text


def test_tenant_admin_cannot_open_another_orgs_level_in_the_admin_ui(client):
    org_a = _make_org()
    org_b = _make_org()
    lid = _level(org=org_b, title="SECRET B LEVEL")

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    page = client.get(f"/admin/levels/{lid}", follow_redirects=False)
    assert page.status_code == 303
    assert "SECRET B LEVEL" not in page.text


def test_tenant_admin_cannot_open_another_org_in_the_admin_ui(client):
    """`/admin/orgs/{uuid}` should not be an org-enumeration oracle."""
    org_a = _make_org()
    org_b = _make_org()

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    page = client.get(f"/admin/orgs/{org_b}", follow_redirects=False)
    assert page.status_code in (303, 403, 404)
    assert "SECRET B SCHOOL" not in page.text


def test_student_cannot_start_a_session_on_another_orgs_level(client):
    """start_session took a raw level_id and never checked the tenant."""
    org_a = _make_org()
    org_b = _make_org()
    foreign_level = _level(org=org_b, title="SECRET B LEVEL")

    student_id, email = _make_user(member_of=org_a)
    _grant(student_id, "student", org_a)
    token = _student_login(client, email)

    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": str(foreign_level)},
        headers=_auth(token, org_a),
    )
    # Must not hand out a session anchored on another school's level.
    # 404 specifically: `no_questions` (409) or a created session would both
    # mean the level was found and is being served.
    assert resp.status_code == 404, resp.text
    assert "no_questions" not in resp.text


def test_tenant_admin_cannot_open_another_orgs_badge_or_achievement(client):
    """Badge/achievement definitions are per-tenant since D-068."""
    from app.db.models.gamification import Achievement, Badge

    org_a = _make_org()
    org_b = _make_org()

    db = SessionLocal()
    try:
        badge = Badge(
            id=uuid.uuid4(),
            key=f"b-{uuid.uuid4().hex[:8]}",
            name="SECRET B BADGE",
            description="",
            tier=1,
            condition={},
            status="published",
            display_order=0,
            organization_id=org_b,
        )
        ach = Achievement(
            id=uuid.uuid4(),
            key=f"a-{uuid.uuid4().hex[:8]}",
            name="SECRET B ACHIEVEMENT",
            description="",
            tier=1,
            condition={},
            status="published",
            display_order=0,
            organization_id=org_b,
        )
        db.add_all([badge, ach])
        db.commit()
        bid, aid = badge.id, ach.id
    finally:
        db.close()

    user_id, email = _make_user(member_of=org_a)
    _grant(user_id, "org_owner", org_a)
    _admin_ui_login(client, email)

    page = client.get(f"/admin/badges/{bid}", follow_redirects=False)
    assert page.status_code in (303, 404, 403)
    assert "SECRET B BADGE" not in page.text

    page = client.get(f"/admin/achievements/{aid}", follow_redirects=False)
    assert page.status_code in (303, 404, 403)
    assert "SECRET B ACHIEVEMENT" not in page.text


def test_every_tenant_scoped_getter_takes_an_organization_argument():
    """Guard against the convention silently regressing (D-080/D-081).

    Every getter for a table with an `organization_id` column must accept an
    `organization_id` parameter. A new `get_x(db, id)` written the old way
    fails here instead of shipping a cross-tenant read.
    """
    import inspect

    from app.modules.auth import repositories as auth_repo
    from app.modules.content import repositories as content_repo
    from app.modules.gamification import repositories as gam_repo
    from app.modules.orgs import repositories as orgs_repo
    from app.modules.progress import repositories as progress_repo

    modules = [
        auth_repo,
        content_repo,
        gam_repo,
        orgs_repo,
        progress_repo,
    ]
    # Getters whose table carries organization_id.
    scoped_getters = {
        "get_node": content_repo,
        "get_question": content_repo,
        "get_level": progress_repo,
        "get_badge": gam_repo,
        "get_achievement": gam_repo,
    }

    problems = []
    for name, module in scoped_getters.items():
        fn = getattr(module, name, None)
        assert fn is not None, f"{module.__name__}.{name} disappeared"
        params = inspect.signature(fn).parameters
        if "organization_id" not in params:
            problems.append(f"{module.__name__}.{name}")

    # And no other getter in these modules looks like an id-only tenant read.
    for module in modules:
        for name, fn in vars(module).items():
            if not name.startswith("get_") or not callable(fn):
                continue
            if name in scoped_getters or name.startswith("get_user"):
                continue
            try:
                params = list(inspect.signature(fn).parameters)
            except (TypeError, ValueError):
                continue
            if params[:2] == ["db", "question_id"] or params[:2] == ["db", "node_id"]:
                problems.append(f"{module.__name__}.{name}")

    assert not problems, f"tenant getters without organization_id: {problems}"
