"""Phase 33 (D-136): the rewards side of the same two mistakes.

D-132 fixed the *pages* that forgot the tenant. Rewards had that defect too
(`/admin/badges` listed every school's badge definitions), and one worse:
the **grant engine** had it.

`evaluate_rewards` runs after every completed session and walks
`list_badges(db, status="published")` — no tenant — then grants every badge whose
condition the user meets. A school's badge is tenant-owned (D-130), so:

```
school B creates a published badge      (org = B)
student of school A completes anything  -> evaluate_rewards
-> granted: ["badge:<B's key>"]          # A's student holds B's badge
```

That is not disclosure, it is one tenant's configuration being applied to another
tenant's users. It also runs in the other direction: a badly-written badge
(`{"type": "xp_total", "value": 0}`) minted by one school is granted to every
student on the platform.

The read predicate is D-080's, as everywhere: platform rewards plus your own.
"""

import uuid

from sqlalchemy import select

from app.db.models.gamification import Badge, UserBadge
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _school(role: str = "org_admin"):
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role=role)
    return org, email, _admin_login


def _create_badge(client, key: str, name: str, condition: str, status: str = "published"):
    return client.post(
        "/admin/badges/new",
        data={
            "key": key,
            "name": name,
            "description": "reward under test",
            "tier": "1",
            "status": status,
            "display_order": "0",
            "condition": condition,
        },
        follow_redirects=False,
    )


def _student_with_streak(org, days: int = 1) -> uuid.UUID:
    from app.db.models.gamification import UserStreak
    from tests.test_tenant_isolation import _make_user

    user_id, _ = _make_user(member_of=org)
    db = SessionLocal()
    try:
        db.add(UserStreak(user_id=user_id, current_daily=days))
        db.commit()
        return user_id
    finally:
        db.close()


EASY = '{"type": "streak_days", "value": 1}'


def test_badges_page_does_not_list_another_schools_badges(client):
    org_b, email_b, login = _school()
    key = f"b-{uuid.uuid4().hex[:8]}"
    login(client, email_b, org_b)
    assert _create_badge(client, key, f"B Badge {key}", EASY).status_code == 303

    org_a, email_a, login = _school()
    login(client, email_a, org_a)
    page = client.get("/admin/badges")
    assert page.status_code == 200
    assert f"B Badge {key}" not in page.text, "another school's badge is listed"


def test_awarded_badges_do_not_cross_tenants(client):
    """The one that matters: B's reward must not be granted to A's student."""
    from app.modules.gamification import service as gam

    org_b, email_b, login = _school()
    key = f"cross-{uuid.uuid4().hex[:8]}"
    login(client, email_b, org_b)
    created = _create_badge(client, key, f"B Reward {key}", EASY)
    assert created.status_code == 303
    assert "error" not in (created.headers.get("location") or "")

    db = SessionLocal()
    try:
        badge_id = db.execute(select(Badge.id).where(Badge.key == key)).scalar_one()
    finally:
        db.close()

    org_a = uuid.uuid4()
    from tests.test_tenant_isolation import _make_org

    org_a = _make_org()
    student = _student_with_streak(org_a)

    db = SessionLocal()
    try:
        gam.evaluate_rewards(db, student)
        held = (
            db.execute(
                select(UserBadge).where(
                    UserBadge.user_id == student, UserBadge.badge_id == badge_id
                )
            ).scalar_one_or_none()
            is not None
        )
        assert not held, "one school's badge was granted to another school's student"
    finally:
        db.close()


def test_a_student_still_gets_their_own_schools_badges(client):
    """The guard against over-correction."""
    from app.modules.gamification import service as gam

    org, email, login = _school()
    key = f"own-{uuid.uuid4().hex[:8]}"
    login(client, email, org)
    created = _create_badge(client, key, f"Own Reward {key}", EASY)
    assert created.status_code == 303

    db = SessionLocal()
    try:
        badge_id = db.execute(select(Badge.id).where(Badge.key == key)).scalar_one()
    finally:
        db.close()

    student = _student_with_streak(org)
    db = SessionLocal()
    try:
        gam.evaluate_rewards(db, student, org)
        assert (
            db.execute(
                select(UserBadge).where(
                    UserBadge.user_id == student, UserBadge.badge_id == badge_id
                )
            ).scalar_one_or_none()
            is not None
        ), "a school's own badge was not granted to its own student"
    finally:
        db.close()


def test_platform_rewards_still_apply_to_everyone(client):
    """Platform badges are the shared reward set and must keep working."""
    from app.core.ids import uuid7
    from app.modules.gamification import service as gam

    keep = f"plat-{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(
            Badge(
                id=uuid7(),
                key=keep,
                name=f"Platform {keep}",
                description="platform reward",
                tier=1,
                condition={"type": "streak_days", "value": 1},
                status="published",
                display_order=0,
                organization_id=None,
            )
        )
        db.commit()
        badge_id = db.execute(select(Badge.id).where(Badge.key == keep)).scalar_one()
    finally:
        db.close()

    from tests.test_tenant_isolation import _make_org

    student = _student_with_streak(_make_org())
    db = SessionLocal()
    try:
        gam.evaluate_rewards(db, student)
        assert (
            db.execute(
                select(UserBadge).where(
                    UserBadge.user_id == student, UserBadge.badge_id == badge_id
                )
            ).scalar_one_or_none()
            is not None
        ), "a platform badge stopped being granted"
    finally:
        db.close()


def test_no_reward_query_lists_definitions_without_a_tenant():
    """Sweep: `list_badges` / `list_achievements` must always name a tenant."""
    import ast
    import pathlib

    app = pathlib.Path(__file__).resolve().parents[1] / "app"
    targets = {"list_badges", "list_achievements"}
    offenders = []
    for path in sorted(app.rglob("*.py")):
        tree = ast.parse(path.read_text(), filename=str(path))
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for node in ast.walk(fn):
                if not isinstance(node, ast.Call):
                    continue
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name not in targets:
                    continue
                keywords = {kw.arg for kw in node.keywords}
                if "organization_id" in keywords or len(node.args) >= 3:
                    continue
                where = f"{path.relative_to(app.parent)}:{node.lineno} in {fn.name}()"
                offenders.append(f"{where}: {name}(...) with no tenant")
    assert not offenders, (
        "reward definitions are tenant-owned (D-130), so listing them without a "
        "tenant both leaks and over-grants:\n  " + "\n  ".join(offenders)
    )
