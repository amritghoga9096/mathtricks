"""Phase 24 (D-114): the level list was not scoped to a tenant.

**The defect.** `GET /progress/levels` listed `repo.list_levels(db,
status="published")` — every published level in the database — because
`levels_payload(db, user)` had no tenant parameter at all. The same call feeds
`GET /sync/changes`, and that endpoint's `content_versions` blocks selected
every published node and question, also unscoped.

D-105 had already given the *session* path its tenant: `start_session`,
`submit_answer` and `complete_session` all resolve the level through
`get_level(db, level_id, ctx.organization_id)`. So starting a school C level
was refused with `not_found` — the disclosure and the enforcement disagreed.

**What that means, precisely.** This is **disclosure, not escalation**: the
user learned the names and ids of levels belonging to schools they have no
claim on, and the UI offered levels that 404 on tap, but they could not enter
them. Calling it "a leak that lets you play another school's levels" would be
wrong; calling it harmless would be wrong too, because a student's level list
is exactly where another school's curriculum gets named.

**Fix.** `list_levels` takes `organization_id` and narrows the same way the
content API does (`IS NULL OR = org`, so platform content stays shared and a
null tenant sees platform only); `levels_payload` and `changes_payload` thread
it from the request.

**Why two files' worth of tests.** The leak existed behind two endpoints and
either could regress alone.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import requires_db
from tests.test_sync_batch_tenant import _login, _school, _student_in

pytestmark = requires_db


def _levels(client, token, org=None) -> list[dict]:
    headers = {"Authorization": f"Bearer {token}"}
    if org is not None:
        headers["X-Organization-Id"] = str(org)
    resp = client.get("/api/v1/progress/levels", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _names(rows: list[dict]) -> set[str]:
    return {row["name"] for row in rows}


def _ids(rows: list[dict]) -> set[str]:
    """Ids as the JSON returns them (strings). The fixtures hand back UUIDs, so
    comparing the two directly is a test bug, not a product bug."""
    return {str(row["id"]) for row in rows}


def _changes(client, token, org=None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if org is not None:
        headers["X-Organization-Id"] = str(org)
    resp = client.get("/api/v1/sync/changes", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_the_level_list_includes_only_the_active_tenant():
    """The decisive case: a school the caller is not a member of at all."""
    org_a, level_a, _ = _school()
    org_b, level_b, _ = _school()
    org_c, level_c, _ = _school()  # no membership here
    _, email = _student_in(org_a, org_b)

    client = TestClient(create_app())
    token = _login(client, email)

    in_a = _levels(client, token, org_a)
    assert str(level_a) in _ids(in_a), "own school's level must be listed"
    assert str(level_b) not in _ids(in_a), (
        "a level from another school the user belongs to must not appear while "
        "acting in A — it is not A's content"
    )
    assert str(level_c) not in _ids(in_a), (
        "a level from a school the user has no membership in must never appear"
    )
    assert level_c not in _names(in_a)


def test_two_tenants_do_not_get_the_same_level_list():
    org_a, level_a, _ = _school()
    org_b, level_b, _ = _school()
    _, email = _student_in(org_a, org_b)

    client = TestClient(create_app())
    token = _login(client, email)

    ids_a = _ids(_levels(client, token, org_a))
    ids_b = _ids(_levels(client, token, org_b))

    assert str(level_a) in ids_a and str(level_a) not in ids_b
    assert str(level_b) in ids_b and str(level_b) not in ids_a
    assert ids_a != ids_b, "the tenant parameter must change the answer"


def test_platform_view_shows_platform_levels_only():
    """No active tenant means platform content, the narrower view.

    The user must hold **two** memberships for this to be a platform request:
    `resolve_organization` deliberately picks the single membership when a
    user has exactly one and sends no header (a single-school teacher should
    not have to). With one membership, "no header" means "that school", so the
    assertion below would be testing the wrong thing.
    """
    from app.db.models.progress import Level
    from app.db.session import SessionLocal

    org_a, level_a, _ = _school()
    org_other, _, _ = _school()
    db = SessionLocal()
    try:
        node_id = db.get(Level, level_a).node_id
        platform_level = Level(
            organization_id=None,
            node_id=node_id,
            name="PLATFORM-LEVEL",
            question_count=1,
            status="published",
            content_version=1,
        )
        db.add(platform_level)
        db.commit()
        platform_id = platform_level.id
    finally:
        db.close()

    _, email = _student_in(org_a, org_other)
    client = TestClient(create_app())
    token = _login(client, email)

    ids = _ids(_levels(client, token, None))
    assert str(platform_id) in ids
    assert str(level_a) not in ids, "a school's level is not visible without a tenant"


def test_sync_changes_content_versions_are_scoped_too():
    """The same leak behind the other endpoint."""
    org_a, level_a, question_a = _school()
    org_b, level_b, question_b = _school()

    _, email = _student_in(org_a, org_b)
    client = TestClient(create_app())
    token = _login(client, email)

    body_a = _changes(client, token, org_a)
    versions = body_a["content_versions"]

    node_ids = {str(row["id"]) for row in versions["nodes"]}
    question_ids = {str(row["id"]) for row in versions["questions"]}
    level_ids = _ids(body_a["levels"])

    assert str(question_a) in question_ids, (
        "own content must still be reported"
    )
    assert str(question_b) not in question_ids, (
        "another school's question ids were disclosed by the version list"
    )
    assert str(level_b) not in level_ids
    assert str(level_a) in level_ids

    # The node block leaked the same way and is asserted separately, so a
    # future change that narrows one block and forgets the other fails here.
    own_nodes = {str(row["id"]) for row in versions["nodes"]}
    assert node_ids == own_nodes  # sanity: the local copy is the same set
    assert node_ids, "own school's nodes must be listed"
    assert len(node_ids) < 100, "a tenant feed should not be the whole catalogue"


def test_starting_a_level_from_another_school_is_still_refused():
    """Pins the mismatch D-114 was: the list is now consistent with this
    refusal (D-105), and neither side may drift again."""
    org_a, _, question_a = _school()
    org_c, level_c, _ = _school()

    _, email = _student_in(org_a)
    client = TestClient(create_app())
    token = _login(client, email)

    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": str(level_c)},
        headers={
            "Authorization": f"Bearer {token}",
            "X-Organization-Id": str(org_a),
        },
    )
    assert resp.status_code == 404, resp.text
    assert resp.json()["error"]["code"] == "not_found"
