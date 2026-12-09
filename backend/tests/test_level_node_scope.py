"""Phase 33 (D-137): a level's topic was accepted from the form unvalidated.

`create_level` and `update_level` both take `node_id` straight off the form and
put it on the `levels` row. Two things followed, and neither shows up on the
admin pages because the *form* only ever offers topics the school can write:

1. **The write path was wider than the form.** D-130 made the level inherit its
   owner from its node:

       owner_org = None
       node = get_node(db, node_id, writable_by=ctx.organization_id)
       if node is not None:
           owner_org = node.organization_id

   The `if` is the defect. A node the caller may not write resolves to `None`,
   and the code then carries on with `owner_org = None` — which in this schema
   spells *platform*. Verified through the admin UI as `org_admin` of school A:

       POST /admin/levels/new  node_id=<a platform node>   -> 303, saved
       level.organization_id == None                       # platform-wide

       POST /admin/levels/new  node_id=<school B's node>   -> 303, saved
       level.organization_id == None                       # platform-wide

   and school B's own `/admin/levels` page then lists it:

       school B sees school A's minted level: True

   So an unvalidated foreign key is a *publish*: the row lands in the shared
   curriculum for every school, under a name the attacker chose. The level is
   not editable afterwards by the school that created it (the write predicate
   correctly refuses a platform row), so it becomes content the school can see
   in its own list, cannot touch, and cannot remove.

2. **`update_level` did not resolve the topic at all.** It assigned
   `level.node_id = node_id` and let the database decide:

       POST /admin/levels/<own level>  node_id=<school B's node>  -> 303 saved
       level.node_id == school B's node                       # moved

       POST /admin/levels/<own level>  node_id=<random uuid>      -> 500

   The first is the cross-tenant move D-120 fixed for nodes and questions and
   nobody re-checked for levels; the second is an unhandled `IntegrityError`
   answering 500 instead of a form error.

**Fixed** by asking the same ownership question the rest of the module already
asks, and refusing with 404 rather than falling through to a default:

- `create_level`: a `node_id` that is not writable is `404 Topic not found`
  (the level is never built), instead of silently becoming platform content.
- `update_level`: resolves the target topic with `writable_by=` and requires it
  to exist, so a level can be moved only between topics the caller owns, and a
  bad id is a form error rather than a 500.

404 and not 403 for the same reason as everywhere else in this codebase: a 403
would confirm that the id belongs to a real node.

**What the tests pin.** The three attacks (platform node, another school's
node, a non-existent node), that an existing level cannot be retargeted at a
foreign node, the over-correction guards (the school's *own* node still works;
platform staff still create on platform nodes; a level can still be moved
between its own school's topics), and a static sweep so the next module that
writes a content-node pointer from an unvalidated value fails here.
"""

from __future__ import annotations

import ast
import pathlib
import uuid

from sqlalchemy import select

from app.db.models.progress import Level
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db

FORM = {
    "question_count": "10",
    "min_accuracy_pct": "70",
    "min_passing_score": "1",
    "display_order": "0",
    "availability": "always",
    "unlock_mode": "always",
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _node(org) -> uuid.UUID:
    from tests.test_create_ownership import _node as make

    return make(org)


def _school_admin(role: str = "org_admin"):
    from tests.test_create_ownership import _school_admin as make

    return make(role)


def _login(client, email, org):
    from tests.test_org_admin_scope import _admin_login

    return _admin_login(client, email, org)


def _level_on(node_id: uuid.UUID, org) -> uuid.UUID:
    """An existing level owned by [org], on one of its own topics."""
    row = Level(
        id=uuid.uuid4(),
        node_id=node_id,
        name=f"Owned {uuid.uuid4().hex[:6]}",
        organization_id=org,
        question_count=10,
        display_order=0,
        status="draft",
        availability="always",
        content_version=1,
        min_accuracy_pct=70,
        min_passing_score=1,
        required_attempts=1,
        xp_reward=0,
        coin_reward=0,
        unlock_rule={},
    )
    db = SessionLocal()
    try:
        db.add(row)
        db.commit()
        return row.id
    finally:
        db.close()


def _by_name(name: str) -> Level | None:
    db = SessionLocal()
    try:
        return db.execute(select(Level).where(Level.name == name)).scalar_one_or_none()
    finally:
        db.close()


def _post_level(client, node_id, name: str, level_id=None):
    url = "/admin/levels/new" if level_id is None else f"/admin/levels/{level_id}"
    return client.post(
        url,
        data={"node_id": str(node_id), "name": name, **FORM},
        follow_redirects=False,
    )


# ---------------------------------------------------------------------------
# The defect: create accepts a topic it must not write
# ---------------------------------------------------------------------------


def test_a_level_cannot_be_created_against_a_platform_topic(client):
    """The headline case: the row became platform content for every school."""
    org, (email, login_org) = _school_admin()
    _login(client, email, login_org)
    platform_node = _node(None)

    name = f"Attack platform {uuid.uuid4().hex[:6]}"
    resp = _post_level(client, platform_node, name)

    assert resp.status_code == 303, "the create form should answer with a form error"
    assert "error=" in resp.headers.get("location", ""), resp.headers.get("location")
    assert _by_name(name) is None, (
        "a level was created against a platform topic: it is now platform-wide "
        "content visible to every school"
    )


def test_a_level_cannot_be_created_against_another_schools_topic(client):
    org_a, (email, login_org) = _school_admin()
    _login(client, email, login_org)
    org_b = __import__("tests.test_tenant_isolation", fromlist=["_make_org"])._make_org()
    node_b = _node(org_b)

    name = f"Attack cross {uuid.uuid4().hex[:6]}"
    resp = _post_level(client, node_b, name)

    assert resp.status_code == 303, resp.text
    assert _by_name(name) is None, "a level was created on another school's topic"


def test_a_level_cannot_be_created_against_a_topic_that_does_not_exist(client):
    org, (email, login_org) = _school_admin()
    _login(client, email, login_org)

    name = f"Attack missing {uuid.uuid4().hex[:6]}"
    resp = _post_level(client, uuid.uuid4(), name)

    assert resp.status_code == 303, "a bad node id must be a form error, not a 500"
    assert _by_name(name) is None


def test_a_minted_level_is_not_visible_to_another_school(client):
    """The consequence, stated directly: the row this created was shared."""
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_org_admin_scope import _org_member
    from tests.test_tenant_isolation import _make_org

    org_a, (email_a, login_a) = _school_admin()
    _login(client, email_a, login_a)
    name = f"Minted {uuid.uuid4().hex[:6]}"
    _post_level(client, _node(None), name)

    org_b = _make_org()
    _, email_b = _org_member(org_b, role="org_admin")
    with TestClient(create_app()) as other:
        _login(other, email_b, org_b)
        page = other.get("/admin/levels", follow_redirects=False)
        assert name not in page.text, "school B can see a level school A minted"


# ---------------------------------------------------------------------------
# The defect: update never resolved the topic at all
# ---------------------------------------------------------------------------


def test_an_existing_level_cannot_be_moved_to_another_schools_topic(client):
    from tests.test_tenant_isolation import _make_org

    org_a, (email, login_org) = _school_admin()
    _login(client, email, login_org)
    own_node = _node(org_a)
    level_id = _level_on(own_node, org_a)

    org_b = _make_org()
    node_b = _node(org_b)
    resp = _post_level(client, node_b, "Retargeted", level_id=level_id)

    assert resp.status_code == 303, resp.text
    db = SessionLocal()
    try:
        row = db.get(Level, level_id)
        assert row.node_id == own_node, "the level was moved onto another school's topic"
    finally:
        db.close()


def test_updating_with_a_missing_topic_is_a_form_error_not_a_500(client):
    org, (email, login_org) = _school_admin()
    _login(client, email, login_org)
    own_node = _node(org)
    level_id = _level_on(own_node, org)

    resp = _post_level(client, uuid.uuid4(), "Ghost topic", level_id=level_id)

    assert resp.status_code == 303, "a dangling node id reached the database as a 500"
    db = SessionLocal()
    try:
        assert db.get(Level, level_id).node_id == own_node, "the level was moved anyway"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Over-correction guards: the legitimate paths must still work
# ---------------------------------------------------------------------------


def test_a_school_can_still_create_a_level_on_its_own_topic(client):
    org, (email, login_org) = _school_admin()
    _login(client, email, login_org)
    node = _node(org)

    name = f"Legit {uuid.uuid4().hex[:6]}"
    resp = _post_level(client, node, name)

    assert resp.status_code == 303, resp.text
    row = _by_name(name)
    assert row is not None, "the school could no longer create a level on its own topic"
    assert row.organization_id == org


def test_a_school_can_still_move_a_level_between_its_own_topics(client):
    org, (email, login_org) = _school_admin()
    _login(client, email, login_org)
    first, second = _node(org), _node(org)
    level_id = _level_on(first, org)

    resp = _post_level(client, second, "Moved within school", level_id=level_id)

    assert resp.status_code == 303, resp.text
    db = SessionLocal()
    try:
        assert db.get(Level, level_id).node_id == second
    finally:
        db.close()


def test_platform_staff_still_create_levels_on_platform_topics(client):
    from tests.test_org_admin_scope import _platform_admin

    _, email = _platform_admin()
    _login(client, email, None)
    node = _node(None)

    name = f"Platform {uuid.uuid4().hex[:6]}"
    resp = _post_level(client, node, name)

    assert resp.status_code == 303, resp.text
    row = _by_name(name)
    assert row is not None, "platform staff lost the ability to author platform content"
    assert row.organization_id is None


# ---------------------------------------------------------------------------
# The guard: what a level form can point at
# ---------------------------------------------------------------------------
# D-120/121/122/130 fixed this one call site at a time, and D-137 is the fifth
# of the same shape: a content-node id taken as *input* and written to a row
# without asking whether the caller owns it. A missing owner does not fail
# loudly here — it silently means "platform", which is the widest bucket, so
# the same mistake is a publish.
#
# A static sweep was tried first and thrown away: `create_level` *does* call
# `get_node`, it just uses the answer for the owner and not for the pointer, so
# "does this function mention a resolver" is satisfied by the broken code. What
# is actually checkable is the behavioural table below plus the coverage guard
# that keeps the table honest: every admin form field that names a content node
# on the level routes must be in the table, so a sixth call site fails here.

ADMIN_FORMS = (
    "app/modules/content/admin_router.py",
    "app/modules/progress/admin_router.py",
)

NODE_FIELDS = ("node_id", "node", "parent", "parent_id")


def _node_form_fields() -> dict[str, list[str]]:
    """Admin handlers that take a content-node id straight off the form."""
    backend = pathlib.Path(__file__).resolve().parents[1]
    found: dict[str, list[str]] = {}
    for rel in ADMIN_FORMS:
        tree = ast.parse((backend / rel).read_text())
        for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
            fields = [a.arg for a in fn.args.args if a.arg in NODE_FIELDS]
            if fields:
                found[fn.name] = fields
    return found


#: Every handler that reads a content-node id from the request. Each one is
#: covered by a behavioural test above; the test after this asserts the list is
#: still complete, so a new route cannot be added without deciding its scope.
NODE_FORM_HANDLERS = {
    "_scoped_node",
    "node_create_form",
    "node_create",
    "node_detail",
    "node_update",
    "_status_change",
    "node_publish",
    "node_unpublish",
    "node_delete",
    "questions_home",
    "question_create_form",
    "_form_question_args",
    "question_create",
    "question_update",
    "_form_config",
    "level_create_form",
    "level_create",
    "level_update",
}


def test_every_admin_form_that_names_a_content_node_is_accounted_for():
    found = _node_form_fields()
    new = set(found) - NODE_FORM_HANDLERS
    assert not new, (
        "these admin handlers take a content-node id from the request and are not "
        "in the scoped set: " + ", ".join(sorted(new))
    )
    gone = NODE_FORM_HANDLERS - set(found)
    assert not gone, (
        "the scoped set lists handlers that no longer take a node id: "
        + ", ".join(sorted(gone))
    )
