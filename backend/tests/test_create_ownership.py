"""Phase 32 (D-130): creating a thing did not say whose it was.

D-120 fixed `create_node`, D-121 fixed `create_question` and D-122 fixed the
import path: each was creating a row with **no owner**, so a school's content
became platform content — visible to, and writable by, every tenant.

`create_level` and the reward-definition save (`_admin_save`, behind
`create_badge` / `create_achievement`) do exactly the same thing. Verified:

    school org_admin -> POST /admin/levels/new
    level.organization_id == None        # platform-wide

So a school creating its own level publishes it to every school, and — as D-128
and D-129 showed — hands every other school the ability to edit and delete it,
because "platform" is the writable set for platform staff and the read-but-not-
write set for everyone else. The two defects compose: an unscoped *create* mints
exactly the rows the unscoped *write* paths were dangerous to.

This is the fourth module where the create path forgot the owner (node, question,
import, level), which is why the fix here is paired with a guard rather than
being three more one-line changes.
"""

import uuid

import pytest
from sqlalchemy import select

from app.db.models.content import ContentNode
from app.db.models.gamification import Achievement, Badge
from app.db.models.progress import Level
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _node(org) -> uuid.UUID:
    node = ContentNode(
        id=uuid.uuid4(),
        parent_id=None,
        type="category",
        slug=f"own-{uuid.uuid4().hex[:8]}",
        title="Ownership topic",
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


def _school_admin(role: str = "org_admin"):
    from tests.test_org_admin_scope import _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role=role)
    _admin_login_parts = (email, org)
    return org, _admin_login_parts


def test_a_level_a_school_creates_belongs_to_that_school(client):
    from tests.test_org_admin_scope import _admin_login

    org, (email, login_org) = _school_admin()
    _admin_login(client, email, login_org)
    node_id = _node(org)

    name = f"School level {uuid.uuid4().hex[:6]}"
    resp = client.post(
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
    assert resp.status_code == 303, resp.text

    db = SessionLocal()
    try:
        level = db.execute(select(Level).where(Level.name == name)).scalar_one_or_none()
        assert level is not None, "the level was not created"
        assert level.organization_id == org, "a school's level was stored as platform-wide content"
    finally:
        db.close()


@pytest.mark.parametrize(
    "kind, model, route, extra",
    [
        (
            "badge",
            Badge,
            "/admin/badges/new",
            {"tier": "1", "status": "draft", "display_order": "0"},
        ),
        (
            "achievement",
            Achievement,
            "/admin/achievements/new",
            {"tier": "1", "status": "draft", "display_order": "0"},
        ),
    ],
)
def test_a_reward_a_school_creates_belongs_to_that_school(client, kind, model, route, extra):
    from tests.test_org_admin_scope import _admin_login

    org, (email, login_org) = _school_admin()
    _admin_login(client, email, login_org)

    key = f"{kind}-{uuid.uuid4().hex[:8]}"
    data = {
        "key": key,
        "name": f"School {kind}",
        "description": "ownership probe",
        "condition": "{}",
        **extra,
    }
    resp = client.post(route, data=data, follow_redirects=False)
    assert resp.status_code in (303, 302), resp.text

    db = SessionLocal()
    try:
        row = db.execute(select(model).where(model.key == key)).scalar_one_or_none()
        assert row is not None, f"the {kind} was not created"
        assert row.organization_id == org, f"a school's {kind} was stored as platform-wide content"
    finally:
        db.close()


def test_platform_staff_still_create_platform_content(client):
    """The guard against over-correction: no tenant means platform, as before."""
    from app.modules.auth import repositories as auth_repo
    from app.modules.auth.deps import RequestContext
    from app.modules.progress import service as prog
    from tests.test_org_admin_scope import _platform_admin

    node_id = _node(None)
    _, email = _platform_admin()

    db = SessionLocal()
    try:
        admin = auth_repo.get_user_by_email(db, email)
        ctx = RequestContext(
            ip="127.0.0.1", request_id="t", user_agent="pytest", organization_id=None
        )
        level = prog.create_level(
            db,
            admin,
            ctx=ctx,
            name=f"Platform level {uuid.uuid4().hex[:6]}",
            node_id=node_id,
            question_count=10,
            display_order=0,
            status="draft",
            availability="always",
            min_accuracy_pct=70,
            min_passing_score=1,
            required_attempts=1,
            xp_reward=0,
            coin_reward=0,
            max_retries=None,
            time_limit_seconds=None,
            description="",
            unlock_rule={},
        )
        assert level.organization_id is None, "platform staff created a level owned by a tenant"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# The guard: no scoped model may be constructed without an owner
# ---------------------------------------------------------------------------
# D-130 and D-131 were found by hand, one module at a time. The pattern is
# always the same: a constructor call for a table that *has* an
# `organization_id` column simply leaves it out, and the column's NULL default
# silently means "platform". A static sweep over the constructors is the only
# version of this check that also catches the next module.

import ast  # noqa: E402
import pathlib  # noqa: E402

APP_ROOT = pathlib.Path(__file__).resolve().parents[1] / "app"

# Tables where `organization_id` says *who authored this row*.
AUTHORED = {"ContentNode", "Question", "Level", "Badge", "Achievement"}

# Tables where the same column means something else entirely: membership
# (OrgMember, UserRole), the user's current organization on the `User` row
# (set on join, orgs/service.py:140), or a ledger/session tally that carries the
# tenant for reporting. A NULL there is not "platform content".
NOT_AUTHORSHIP = {
    "User": "current organization pointer, set on join",
    "UserRole": "role grant, scoped by design",
    "OrgMember": "membership row",
    "AuthToken": "token row, inherits its user",
    "Attempt": "progress tally",
    "PracticeSession": "progress tally",
    "XpLedger": "reward ledger",
    "CoinLedger": "reward ledger",
}

MODEL_PARAMS = ("model", "model_cls", "entity_model")


def _scoped_models() -> set[str]:
    """Every mapped class whose table carries an organization_id column."""
    from app.db.base import Base

    return {
        mapper.class_.__name__
        for mapper in Base.registry.mappers
        if "organization_id" in mapper.class_.__table__.columns
    }


def test_every_scoped_table_has_been_classified():
    """A new tenant-scoped table must be classified, not silently skipped."""
    unclassified = _scoped_models() - AUTHORED - set(NOT_AUTHORSHIP)
    assert not unclassified, (
        "new table(s) with an organization_id column: decide whether the column "
        "means 'authored by' (add to AUTHORED) or something else (add to "
        f"NOT_AUTHORSHIP with a reason): {sorted(unclassified)}"
    )
    assert not (AUTHORED & set(NOT_AUTHORSHIP))


def _callee_name(node: ast.Call) -> str | None:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _functions(tree: ast.Module) -> dict[str, ast.AST]:
    return {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def _sets_owner(fn) -> bool:
    """Does this function ever pass organization_id= in a call?"""
    return any(
        kw.arg == "organization_id"
        for node in ast.walk(fn)
        if isinstance(node, ast.Call)
        for kw in node.keywords
    )


def _model_arg_index(fn) -> int | None:
    for idx, arg in enumerate(fn.args.args):
        if arg.arg in MODEL_PARAMS:
            return idx
    return None


def _model_passed(call: ast.Call, idx: int) -> str | None:
    if idx < len(call.args):
        arg = call.args[idx]
        if isinstance(arg, ast.Name):
            return arg.id
    for kw in call.keywords:
        if kw.arg in MODEL_PARAMS and isinstance(kw.value, ast.Name):
            return kw.value.id
    return None


def _suspicious_calls(tree: ast.Module) -> list[tuple[int, str, str]]:
    fns = _functions(tree)
    out: list[tuple[int, str, str]] = []

    # Pass 1: direct constructors of an authored model with no organization_id.
    for name, fn in fns.items():
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and _callee_name(node) in AUTHORED:
                if "organization_id" not in {kw.arg for kw in node.keywords}:
                    out.append((node.lineno, name, _callee_name(node)))

    # Pass 2: calls to a helper that receives an authored class as `model`, where
    # the helper itself never sets an owner. `_admin_save(model, ...)` hides the
    # constructor -- the call site reads `model(...)`, so a single pass misses it.
    for name, fn in fns.items():
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            callee = _callee_name(node)
            target = fns.get(callee)
            if target is None:
                continue
            idx = _model_arg_index(target)
            if idx is None:
                continue
            passed = _model_passed(node, idx)
            if passed in AUTHORED and not _sets_owner(target):
                out.append((node.lineno, name, f"{callee}() with {passed}"))
    return out


def test_no_authored_row_is_constructed_without_an_owner():
    offenders = []
    for path in sorted(APP_ROOT.rglob("*.py")):
        for lineno, fn_name, model in _suspicious_calls(ast.parse(path.read_text())):
            rel = path.relative_to(APP_ROOT)
            offenders.append(f"{rel}:{lineno} {model} in {fn_name}()")
    assert not offenders, (
        "these rows are created without an owner, so they are stored as "
        "platform content no matter who created them:\n  " + "\n  ".join(offenders)
    )
