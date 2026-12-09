"""Phase 32 (D-132): the admin pages showed every school the platform's content
and hid each school's own.

The write paths were fixed first (D-120 … D-131), so a school admin *can* create
its own content — and then could not see it. The two defects are mirror images:

| page                     | before                                    |
|--------------------------|-------------------------------------------|
| /admin/content           | scoped correctly, but `scope=platform` was a one-way door |
| /admin/levels            | `list_levels(db)` — platform rows only     |
| /admin/levels/new        | `list_all_nodes(db)` — platform nodes only |
| /admin/questions/new     | `list_all_nodes(db)` — platform nodes only |

The consequence was not a cosmetic one. `/admin/questions/new` offered *only*
platform nodes; posting a question against one returns "Node not found",
because D-120 correctly refuses to write into platform content. So a school
admin's question form had no node it could actually use — the UI path for
creating a question did not work at all, and the school's own node was not even
listed.

These pages are read paths, so the tenant predicate is `organization_id=` (the
platform-or-mine read set), not `writable_by=`. The write guard in
`test_tenant_scope_discipline.py` deliberately does not cover them; this file
does.
"""

import uuid

from sqlalchemy import select

from app.db.models.content import ContentNode
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db



def _school_admin_logged_in(client):
    from tests.test_create_ownership import _school_admin
    from tests.test_org_admin_scope import _admin_login

    org, (email, login_org) = _school_admin()
    _admin_login(client, email, login_org)
    return org


def _school_node(client, org) -> tuple[uuid.UUID, str]:
    """A published node this school owns, created through the admin UI."""
    title = f"Own node {uuid.uuid4().hex[:8]}"
    resp = client.post(
        "/admin/content/new",
        data={
            "title": title,
            "slug": f"own-{uuid.uuid4().hex[:8]}",
            "status": "published",
            "display_order": "0",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    db = SessionLocal()
    try:
        node = db.execute(select(ContentNode).where(ContentNode.title == title)).scalar_one()
        assert node.organization_id == org
        return node.id, title
    finally:
        db.close()


def _platform_node() -> tuple[uuid.UUID, str]:
    """A node with no owner, created here.

    Not taken from the seed data: this file must not depend on which other test
    ran first and whether the platform tree happens to exist yet.
    """
    title = f"Platform node {uuid.uuid4().hex[:8]}"
    node = ContentNode(
        id=uuid.uuid4(),
        parent_id=None,
        type="category",
        slug=f"platform-{uuid.uuid4().hex[:8]}",
        title=title,
        display_order=0,
        status="published",
        organization_id=None,
        content_version=1,
    )
    db = SessionLocal()
    try:
        db.add(node)
        db.commit()
        return node.id, title
    finally:
        db.close()


def test_levels_page_lists_the_schools_own_levels(client):
    org = _school_admin_logged_in(client)
    node_id, _ = _school_node(client, org)

    name = f"Own level {uuid.uuid4().hex[:8]}"
    created = client.post(
        "/admin/levels/new",
        data={
            "node_id": str(node_id),
            "name": name,
            "question_count": "10",
            "min_accuracy_pct": "70",
            "min_passing_score": "1",
            "display_order": "0",
            "availability": "always",
            "unlock_mode": "always",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303, created.text
    assert "error" not in (created.headers.get("location") or ""), created.headers.get("location")

    page = client.get("/admin/levels")
    assert page.status_code == 200
    assert name in page.text, (
        "a school cannot see the level it just created: /admin/levels lists "
        "platform levels only"
    )


def test_level_form_offers_the_schools_own_nodes(client):
    org = _school_admin_logged_in(client)
    _, own_title = _school_node(client, org)

    page = client.get("/admin/levels/new")
    assert page.status_code == 200
    assert own_title in page.text, (
        "the level form does not offer the school's own node, so the only nodes "
        "it lists are ones the school is not allowed to attach a level to"
    )


def test_question_form_offers_a_node_the_school_can_actually_use(client):
    """The end-to-end failure, not just the missing option.

    Before the fix the form's only options were platform nodes, and every one of
    them is rejected by the create path — so "create a question" had no working
    route in the UI.
    """
    org = _school_admin_logged_in(client)
    _, own_title = _school_node(client, org)

    page = client.get("/admin/questions/new")
    assert page.status_code == 200
    assert own_title in page.text, "the question form does not list the school's own node"

    node_id, _ = _school_node(client, org)
    statement = f"Can this school ask this? {uuid.uuid4().hex[:8]}"
    resp = client.post(
        "/admin/questions/new",
        data={
            "node_id": str(node_id),
            "qtype": "mcq",
            "statement": statement,
            "answer": "a",
            "options": "a\nb",
            "marks": "1",
            "difficulty": "beginner",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "error" not in (resp.headers.get("location") or ""), (
        "the node the form offers is not a node the school may write to"
    )


def test_a_tenant_admin_can_still_ask_for_the_platform_view(client):
    """The narrowing must not become a wall.

    D-068 gave tenant admins `?scope=platform` so they can see what platform
    content exists. Fixing the default must not remove that escape hatch.
    """
    org = _school_admin_logged_in(client)
    _, own_title = _school_node(client, org)
    _, platform_title = _platform_node()

    page = client.get("/admin/content?scope=platform")
    assert page.status_code == 200
    assert platform_title in page.text
    assert own_title not in page.text, "scope=platform is supposed to narrow to platform"


def test_platform_staff_still_see_the_platform_tree(client):
    """The guard against over-correction: no tenant means platform, as before."""
    from tests.test_org_admin_scope import _admin_login, _platform_admin

    _, email = _platform_admin()
    _admin_login(client, email, None)
    _, platform_title = _platform_node()

    page = client.get("/admin/content")
    assert page.status_code == 200
    assert platform_title in page.text


def test_question_list_names_the_node_of_a_schools_own_question(client):
    """The row's node title, which came from an unscoped node map."""
    org = _school_admin_logged_in(client)
    node_id, own_title = _school_node(client, org)

    statement = f"Which node am I in? {uuid.uuid4().hex[:8]}"
    created = client.post(
        "/admin/questions/new",
        data={
            "node_id": str(node_id),
            "qtype": "mcq",
            "statement": statement,
            "answer": "a",
            "options": "a\nb",
            "marks": "1",
            "difficulty": "beginner",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303, created.text
    assert "error" not in (created.headers.get("location") or ""), created.headers.get("location")

    page = client.get("/admin/questions")
    assert page.status_code == 200
    assert statement in page.text, "the school's own question is not listed at all"
    assert own_title in page.text, (
        "the question list shows '—' for the node of a school's own question, "
        "because its node map was built from the platform view"
    )


def test_newly_unlocked_sees_the_tenant_levels(client):
    """A school's level can never be announced as unlocked.

    `_newly_unlocked` lists published levels with no tenant, which resolves to
    the platform view — so a level belonging to a school is invisible to the one
    check that tells a student what they just unlocked. The student's own level
    list (`levels_payload`) *is* tenant-scoped, so the two disagree.

    The setup has to be a real transition: `unlock_mode=always` is unlocked from
    the start, so only a prerequisite edge can flip.
    """
    from app.db.models.progress import Level, UserLevelProgress
    from app.modules.auth import repositories as auth_repo
    from app.modules.progress import service as prog
    from tests.test_create_ownership import _school_admin
    from tests.test_org_admin_scope import _admin_login

    org, (email, login_org) = _school_admin()
    _admin_login(client, email, login_org)
    node_id, _ = _school_node(client, org)
    m = uuid.uuid4().hex[:8]
    done_name, target_name = f"Done {m}", f"Target {m}"

    client.post(
        "/admin/levels/new",
        data={
            "node_id": str(node_id), "name": done_name, "question_count": "1",
            "min_accuracy_pct": "0", "min_passing_score": "0",
            "display_order": "0", "availability": "always", "unlock_mode": "always",
        },
        follow_redirects=False,
    )

    db = SessionLocal()
    try:
        done_level = db.execute(select(Level).where(Level.name == done_name)).scalar_one()
        done_id = done_level.id
    finally:
        db.close()

    created = client.post(
        "/admin/levels/new",
        data={
            "node_id": str(node_id),
            "name": target_name,
            "question_count": "1",
            "min_accuracy_pct": "0",
            "min_passing_score": "0",
            "display_order": "1",
            "availability": "always",
            "unlock_mode": "prerequisites",
            "prereq_levels": str(done_id),
        },
        follow_redirects=False,
    )
    assert created.status_code == 303, created.text
    assert "error" not in (created.headers.get("location") or ""), created.headers.get("location")

    db = SessionLocal()
    try:
        target_level = db.execute(select(Level).where(Level.name == target_name)).scalar_one()
        assert target_level.organization_id == org
        target_level.status = "published"
        done_level.status = "published"
        db.flush()

        student = auth_repo.create_user(
            db,
            email=f"student-{m}@example.com",
            password_hash="x",
            display_name="Student",
            email_verified=True,
        )
        db.flush()
        db.add(
            UserLevelProgress(
                user_id=student.id,
                level_id=done_id,
                status="completed",
                attempts_count=1,
                best_score=1,
                best_accuracy_pct=100,
                confirmed=True,
            )
        )
        db.flush()

        # The prerequisite is now met; the target must flip locked -> unlocked.
        assert prog._is_unlocked(
            target_level, {done_id: ("completed", 1)}, {target_level.id: [done_id]}
        ), "the fixture does not describe an unlockable level"

        # `complete_session` passes `session.organization_id` here; the direct
        # call keeps the test to the one function under test.
        unlocked = prog._newly_unlocked(db, student, done_id, prog._snap({}), org)
        assert str(target_level.id) in unlocked, (
            "a level the school owns is never reported as newly unlocked: "
            "_newly_unlocked lists platform levels only"
        )
    finally:
        db.close()


def _own_level(client, node_id: str, name: str, **extra) -> uuid.UUID:
    from app.db.models.progress import Level

    data = {
        "node_id": node_id,
        "name": name,
        "question_count": "1",
        "min_accuracy_pct": "0",
        "min_passing_score": "0",
        "display_order": "0",
        "availability": "always",
        "unlock_mode": "always",
        **extra,
    }
    created = client.post("/admin/levels/new", data=data, follow_redirects=False)
    assert created.status_code == 303, created.text
    location = created.headers.get("location") or ""
    assert "error" not in location, location
    db = SessionLocal()
    try:
        return db.execute(select(Level).where(Level.name == name)).scalar_one().id
    finally:
        db.close()


def test_a_school_can_make_its_own_level_a_prerequisite(client):
    """D-133: the one relation levels exist for was impossible to express.

    `_validate_unlock_rule` looked prerequisites up unscoped, which resolves to
    the platform view — so a school's own level came back as
    "Prerequisite level <id> not found" and the form rejected the save.
    """
    org = _school_admin_logged_in(client)
    node_id, _ = _school_node(client, org)
    m = uuid.uuid4().hex[:8]

    first = _own_level(client, str(node_id), f"First {m}")
    _own_level(
        client,
        str(node_id),
        f"Second {m}",
        unlock_mode="prerequisites",
        prereq_levels=str(first),
    )


def test_a_school_cannot_make_another_schools_level_a_prerequisite(client):
    """The guard against over-correction: widening must not become leakage.

    Another tenant's level id must still be rejected, now as "not found" for the
    right reason.
    """
    from app.db.models.content import ContentNode
    from app.db.models.progress import Level
    from tests.test_tenant_isolation import _make_org

    org = _school_admin_logged_in(client)
    node_id, _ = _school_node(client, org)

    other_org = _make_org()
    db = SessionLocal()
    try:
        foreign_node = ContentNode(
            id=uuid.uuid4(),
            parent_id=None,
            type="category",
            slug=f"foreign-{uuid.uuid4().hex[:8]}",
            title="Foreign node",
            display_order=0,
            status="published",
            organization_id=other_org,
            content_version=1,
        )
        db.add(foreign_node)
        db.flush()
        foreign_level = Level(
            id=uuid.uuid4(),
            node_id=foreign_node.id,
            name="Foreign level",
            organization_id=other_org,
            display_order=0,
            status="published",
            question_count=1,
            min_accuracy_pct=0,
            min_passing_score=0,
            required_attempts=1,
            availability="always",
            unlock_rule={},
        )
        db.add(foreign_level)
        db.commit()
        foreign_id = foreign_level.id
    finally:
        db.close()

    m = uuid.uuid4().hex[:8]
    resp = client.post(
        "/admin/levels/new",
        data={
            "node_id": str(node_id),
            "name": f"Leaky {m}",
            "question_count": "1",
            "min_accuracy_pct": "0",
            "min_passing_score": "0",
            "display_order": "0",
            "availability": "always",
            "unlock_mode": "prerequisites",
            "prereq_levels": str(foreign_id),
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "error=" in (resp.headers.get("location") or ""), (
        "another school's level was accepted as a prerequisite"
    )

    db = SessionLocal()
    try:
        assert (
            db.execute(select(Level).where(Level.name == f"Leaky {m}")).scalar_one_or_none()
            is None
        ), "the level was created despite the invalid prerequisite"
    finally:
        db.close()
