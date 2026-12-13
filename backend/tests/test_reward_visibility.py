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


# A *predicate*, not a mention. These spellings are all SQL expressions that
# narrow the query, checked against the source of the function's statements.
# Deliberately not "the text organization_id appears": that was satisfied by a
# local variable named `org_id`, and by post-filtering in Python, which is a
# different (and unverified) thing.
PREDICATE_PATTERNS = (
    r"\.organization_id\.is_\(None\)",
    r"\.organization_id\s*==",
    r"writable_by=",
    r"_(?:question_)?visible_to\(",
    r"_question_readable_by\(",
    r"tenant_scope\(",
    r"visible_org_ids\(",
    r"visible_user_ids\(",
)

AUTHORED_MODELS = {"ContentNode", "Question", "Level", "Badge", "Achievement"}


def _unscoped_authored_selects(tree, path: str = "<src>") -> list[str]:
    """Offending `select(<authored model>)` sites in one parsed module.

    Split out so the meta-test below drives the *same* detector the real check
    uses -- a meta-test with its own copy of the logic proves nothing.

    A call is accepted when the query it starts carries a predicate. In this
    codebase that is written two ways, and both are checked:

    - inline, in a chain: `select(X).where(X.organization_id == org_id)`
    - attached later, in the same function: `stmt = stmt.where(...)` /

    What is *not* accepted is a tenant-named variable appearing anywhere in the
    function, or a Python-side filter after the query. Both were true of the
    first version of this test, which therefore never failed.
    """
    import ast
    import re

    offenders = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        # A function that has already established ownership for its subject
        # (`get_level(..., writable_by=...)`, and refuses when it is None) is
        # operating inside a set it has narrowed, so later scans of the same
        # model are dependency checks rather than catalogue reads. Only the
        # *lookup* helpers and inline predicates count; a bare variable does not.
        owns_subject = bool(
            re.search(r"writable_by=", ast.unparse(fn))
            or re.search(r"_visible_to\(|_readable_by\(|_question_visible_to\(", ast.unparse(fn))
        )
        if owns_subject:
            continue
        # Statements that attach a predicate to a query built earlier.
        attachment = any(
            isinstance(stmt, ast.Assign)
            and isinstance(stmt.value, ast.Call)
            and getattr(stmt.value.func, "attr", None) == "where"
            for stmt in ast.walk(fn)
        )
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name != "select" or not node.args:
                continue
            if getattr(node.args[0], "id", None) not in AUTHORED_MODELS:
                continue
            # The whole expression the select belongs to: `select(X).where(...)`
            # chains onto it, and so does `db.execute(select(X)...)`. Walking up
            # is not available, so the largest enclosing *expression* inside the
            # function is taken by re-parsing the function and matching on the
            # select's source segment.
            text = ast.unparse(node)
            for expr in ast.walk(fn):
                if isinstance(expr, ast.Call) and any(
                    child is node for child in ast.walk(expr)
                ):
                    unparsed = ast.unparse(expr)
                    if len(unparsed) > len(text) and "select" in unparsed:
                        text = unparsed
            inline = any(re.search(pattern, text) for pattern in PREDICATE_PATTERNS)
            if inline or attachment:
                continue
            offenders.append(f"{path}:{node.lineno} in {fn.name}()")
    return offenders


def test_every_scoped_model_select_names_a_tenant_or_is_justified():
    """The generalised sweep (D-136 → D-135's instrument, widened again).

    Any `select(<author-owned model>)` in a function that carries no tenant
    predicate is a bug: the model is tenant-owned, so the default the query
    resolves to is "platform only", and whatever the result is used for — a page,
    or a decision to grant something — happens against the wrong set of rows.
    """
    import ast
    import pathlib

    app = pathlib.Path(__file__).resolve().parents[1] / "app"
    exempt_files = {"repositories.py", "scope.py", "deps.py", "rls.py"}

    offenders = []
    for path in sorted(app.rglob("*.py")):
        if path.name in exempt_files:
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        offenders += _unscoped_authored_selects(tree, str(path.relative_to(app.parent)))
    assert not offenders, (
        "these select from an author-owned model with no tenant predicate:\n  "
        + "\n  ".join(offenders)
    )


def test_the_generalised_sweep_can_actually_fail():
    """A guard nobody has seen fail is a guard nobody knows works."""
    import ast

    bad = """
def badges_home(db):
    return db.execute(select(Badge)).scalars().all()
"""
    found = _unscoped_authored_selects(ast.parse(bad))
    assert len(found) == 1 and "badges_home" in found[0], found

    good_inline = """
def badges_home(db, org_id):
    return db.execute(select(Badge).where(Badge.organization_id.is_(None)
                                          | (Badge.organization_id == org_id)))
"""
    assert not _unscoped_authored_selects(ast.parse(good_inline))

    # The shape that broke the first version of this test: the tenant is
    # passed to a named predicate, not written inline.
    good_helper = """
def node_questions(db, org_id):
    return db.execute(select(Question).where(_question_visible_to(org_id)))
"""
    assert not _unscoped_authored_selects(ast.parse(good_helper))

    # And the shape that fooled it: a tenant-named *variable* is not a predicate.
    fake = """
def node_questions(db, org_id):
    rows = db.execute(select(Question)).scalars().all()
    return [r for r in rows if r.organization_id == org_id]
"""
    assert _unscoped_authored_selects(ast.parse(fake)), (
        "a tenant variable in the function is not a tenant predicate on the query"
    )
