"""Phase 7 — Progress & Level Unlock Engine (D-029, D-030).

Session flow, server-side answer validation, idempotent attempts,
completion thresholds, unlock rules (prerequisites/score), bypass
attempts, admin level CRUD + gating. Real PostgreSQL.
"""

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.db.models.auth import AuditLog
from app.db.models.progress import (
    Attempt,
    Level,
    PracticeSession,
    UserLevelProgress,
)
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from app.modules.progress import service
from tests.conftest import requires_db

pytestmark = requires_db

TEACHER_PW = "Teach3r-Secure-Pass!"
MANAGER_PW = "Manage3r-Secure-Pass!"
STUDENT_PW = "Stud3nt-Secure-Pass!"

_CTX = SimpleNamespace(ip="test", user_agent="pytest", request_id="phase7")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(email: str, password: str, role: str) -> None:
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            user = repo.create_user(
                db, email=email, password_hash=hash_password(password),
                display_name=email.split("@")[0], email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key=role)
            db.commit()
    finally:
        db.close()


def _ui_login(client, email: str, password: str):
    return client.post(
        "/admin/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def _teacher_login(client) -> None:
    _make_user("pteacher@example.com", TEACHER_PW, "teacher")
    resp = _ui_login(client, "pteacher@example.com", TEACHER_PW)
    assert resp.status_code == 303, resp.text


def _api_headers(client, email: str, password: str) -> dict:
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _mk_node(client, title: str, slug: str) -> str:
    resp = client.post(
        "/admin/content/new",
        data={"title": title, "slug": slug},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    location = resp.headers["location"]
    assert "error=" not in location, location
    return location.rsplit("/", 1)[-1]


def _mk_question(client, node_id: str, statement: str, answer: str,
                 options: str = "", qtype: str = "numeric") -> str:
    resp = client.post(
        "/admin/questions/new",
        data={
            "node_id": node_id, "qtype": qtype, "statement": statement,
            "answer": answer, "options": options, "marks": "1",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    location = resp.headers["location"]
    assert "error=" not in location, location
    return location.rsplit("/", 1)[-1]


def _publish(client, path: str) -> None:
    resp = client.post(path, follow_redirects=False)
    assert resp.status_code == 303, resp.text


def _mk_level(client, node_id: str, name: str, **fields) -> str:
    data: dict = {
        "node_id": node_id,
        "name": name,
        "question_count": "3",
        "min_accuracy_pct": "50",
        "min_passing_score": "1",
        "required_attempts": "1",
        "unlock_mode": "always",
        "availability": "always",
        "display_order": "0",
        "xp_reward": "0",
        "coin_reward": "0",
    }
    data.update(fields)
    resp = client.post(
        "/admin/levels/new", data=data, follow_redirects=False
    )
    assert resp.status_code == 303, resp.text
    location = resp.headers["location"]
    assert "error=" not in location, f"level create failed: {location}"
    return location.rsplit("/", 1)[-1]


def _seed_node_with_questions(client, title: str, slug: str,
                              count: int) -> tuple[str, list[str]]:
    """Published node + `count` published numeric questions (1..count)."""
    node_id = _mk_node(client, title, slug)
    qids = [
        _mk_question(
            client, node_id,
            statement=f"What is {i} + {i}?", answer=str(i + i),
        )
        for i in range(1, count + 1)
    ]
    _publish(client, f"/admin/content/{node_id}/publish")
    for qid in qids:
        _publish(client, f"/admin/questions/{qid}/publish")
    return node_id, qids


def _start(client, headers, **payload) -> dict:
    resp = client.post("/api/v1/progress/sessions", json=payload,
                       headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _answer(client, headers, session_id: str, question_id: str, value,
            event_id: str | None = None, **extra) -> dict:
    body = {
        "question_id": question_id,
        "answer": value,
        "time_spent_ms": 1200,
        "event_id": event_id or str(uuid.uuid4()),
    }
    body.update(extra)
    resp = client.post(
        f"/api/v1/progress/sessions/{session_id}/answer",
        json=body, headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _complete(client, headers, session_id: str) -> dict:
    resp = client.post(
        f"/api/v1/progress/sessions/{session_id}/complete", headers=headers
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _get_level(level_id: str) -> Level:
    db = SessionLocal()
    try:
        return db.get(Level, uuid.UUID(level_id))
    finally:
        db.close()


def _levels_payload(headers_dict: dict, client) -> dict[str, dict]:
    resp = client.get("/api/v1/progress/levels", headers=headers_dict)
    assert resp.status_code == 200, resp.text
    return {row["id"]: row for row in resp.json()}


# ---------------------------------------------------------------------------
# Admin level CRUD + validation + gating
# ---------------------------------------------------------------------------


def test_level_admin_crud_validation_and_audit(client):
    _teacher_login(client)
    node_id, _ = _seed_node_with_questions(client, "LvlAlg", "lvl-alg", 2)

    # create
    level_id = _mk_level(client, node_id, "Level One",
                         question_count="2", min_accuracy_pct="50")
    resp = client.get(f"/admin/levels/{level_id}")
    assert resp.status_code == 200 and "Level One" in resp.text

    # invalid config rejected (accuracy out of range)
    resp = client.post(
        "/admin/levels/new",
        data={"node_id": node_id, "name": "Bad", "min_accuracy_pct": "150",
              "question_count": "3", "min_passing_score": "1",
              "required_attempts": "1", "unlock_mode": "always"},
        follow_redirects=False,
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # prerequisites mode without any prereq → rejected
    resp = client.post(
        "/admin/levels/new",
        data={"node_id": node_id, "name": "Bad2", "unlock_mode":
              "prerequisites", "question_count": "3"},
        follow_redirects=False,
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # edit bumps content_version
    v0 = _get_level(level_id).content_version
    resp = client.post(
        f"/admin/levels/{level_id}",
        data={"node_id": node_id, "name": "Level One v2",
              "question_count": "2", "min_accuracy_pct": "50",
              "min_passing_score": "1", "required_attempts": "1",
              "unlock_mode": "always", "availability": "always",
              "display_order": "0", "xp_reward": "0", "coin_reward": "0"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    level = _get_level(level_id)
    assert level.content_version == v0 + 1 and level.name == "Level One v2"

    # publish
    _publish(client, f"/admin/levels/{level_id}/publish")
    assert _get_level(level_id).status == "published"

    # audit trail
    db = SessionLocal()
    try:
        actions = [
            row.action
            for row in db.execute(
                select(AuditLog)
                .where(AuditLog.action.like("content.level_%"))
                .order_by(AuditLog.created_at.desc())
                .limit(10)
            ).scalars().all()
        ]
    finally:
        db.close()
    assert "content.level_created" in actions
    assert "content.level_updated" in actions
    assert "content.level_published" in actions

    # permission gate: manager lacks content.manage
    client.cookies.clear()
    _make_user("pmanager@example.com", MANAGER_PW, "manager")
    resp = _ui_login(client, "pmanager@example.com", MANAGER_PW)
    assert resp.status_code == 303
    resp = client.get("/admin/levels")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


def test_level_delete_refused_with_progress_or_dependents(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "LvlDel", "lvl-del", 2)
    _make_user("dstudent2@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "dstudent2@example.com", STUDENT_PW)

    level_a = _mk_level(client, node_id, "Del A", question_count="2")
    level_b = _mk_level(
        client, node_id, "Del B", question_count="2",
        unlock_mode="prerequisites", prereq_levels=[level_a],
    )
    _publish(client, f"/admin/levels/{level_a}/publish")
    _publish(client, f"/admin/levels/{level_b}/publish")

    # B lists A as prerequisite → deleting A refused
    resp = client.post(
        f"/admin/levels/{level_a}/delete", follow_redirects=False
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # play A to completion → progress rows exist → delete A still refused
    session = _start(client, headers, mode="level", level_id=level_a)
    for i, qid in enumerate(qids[:2], start=1):
        _answer(client, headers, session["id"], qid, str(i + i))
    _complete(client, headers, session["id"])

    resp = client.post(
        f"/admin/levels/{level_b}/delete", follow_redirects=False
    )
    # B has no progress and nothing depends on B → allowed
    assert resp.status_code == 303 and "error=" not in resp.headers["location"]
    assert _get_level(level_b) is None

    resp = client.post(
        f"/admin/levels/{level_a}/delete", follow_redirects=False
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]


# ---------------------------------------------------------------------------
# Session flow: answers, server validation, idempotency
# ---------------------------------------------------------------------------


def test_session_answer_complete_flow(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "Flow", "flow-node", 2)
    level_id = _mk_level(client, node_id, "Flow Level",
                         question_count="2", min_accuracy_pct="50",
                         min_passing_score="1")
    _publish(client, f"/admin/levels/{level_id}/publish")

    _make_user("fstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "fstudent@example.com", STUDENT_PW)

    # unauthenticated → 401
    resp = client.get("/api/v1/progress/levels")
    assert resp.status_code == 401

    levels = _levels_payload(headers, client)
    assert levels[level_id]["unlocked"] is True
    assert levels[level_id]["completed"] is False

    session = _start(client, headers, mode="level", level_id=level_id)
    assert session["total_questions"] == 2
    assert session["status"] == "in_progress"

    # one active session at a time
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": level_id}, headers=headers,
    )
    assert resp.status_code == 409

    r1 = _answer(client, headers, session["id"], qids[0], "2")   # 1+1=2 ✓
    assert r1["attempt"]["is_correct"] is True
    assert r1["session"]["answered"] == 1
    r2 = _answer(client, headers, session["id"], qids[1], "999")  # wrong
    assert r2["attempt"]["is_correct"] is False
    assert r2["session"]["correct_count"] == 1

    done = _complete(client, headers, session["id"])
    assert done["session"]["status"] == "completed"
    assert done["progress"]["status"] == "completed"
    assert done["progress"]["attempts_count"] == 1
    assert done["progress"]["best_score"] == 1
    assert done["progress"]["best_accuracy_pct"] == 50
    assert done["progress"]["confirmed"] is True

    levels = _levels_payload(headers, client)
    assert levels[level_id]["completed"] is True
    assert levels[level_id]["best_score"] == 1

    # session detail includes attempts
    resp = client.get(
        f"/api/v1/progress/sessions/{session['id']}", headers=headers
    )
    assert resp.status_code == 200
    assert len(resp.json()["attempts"]) == 2


def test_answer_server_validation_idempotency_and_scope(client):
    _teacher_login(client)
    node_a, qids_a = _seed_node_with_questions(client, "ScopeA", "scope-a", 2)
    node_b, qids_b = _seed_node_with_questions(client, "ScopeB", "scope-b", 1)

    _make_user("sstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "sstudent@example.com", STUDENT_PW)

    # free-practice session on node A
    session = _start(client, headers, mode="free", node_id=node_a)

    # forged client fields are ignored — server computes correctness
    event_id = str(uuid.uuid4())
    r = _answer(
        client, headers, session["id"], qids_a[0], "999",
        event_id=event_id,
        is_correct=True,          # forged
        status="completed",       # forged
        score=9999,               # forged
    )
    assert r["attempt"]["is_correct"] is False          # server truth
    assert r["session"]["status"] == "in_progress"      # not client-stated
    assert r["session"]["score"] == 0

    # same event_id replay → duplicate, counters unchanged
    r2 = _answer(
        client, headers, session["id"], qids_a[0], "999",
        event_id=event_id, is_correct=True,
    )
    assert r2["duplicate"] is True
    assert r2["session"]["answered"] == 1

    # out-of-scope question (node B) rejected
    resp = client.post(
        f"/api/v1/progress/sessions/{session['id']}/answer",
        json={"question_id": qids_b[0], "answer": "2",
              "event_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "out_of_scope"

    # another user's session → 404 (no cross-user access)
    _make_user("otherstudent@example.com", STUDENT_PW, "student")
    other = _api_headers(client, "otherstudent@example.com", STUDENT_PW)
    resp = client.post(
        f"/api/v1/progress/sessions/{session['id']}/answer",
        json={"question_id": qids_a[0], "answer": "2",
              "event_id": str(uuid.uuid4())},
        headers=other,
    )
    assert resp.status_code == 404

    # complete → closed to further answers
    _complete(client, headers, session["id"])
    resp = client.post(
        f"/api/v1/progress/sessions/{session['id']}/answer",
        json={"question_id": qids_a[1], "answer": "4",
              "event_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "session_closed"


def test_unpublished_question_rejected(client):
    _teacher_login(client)
    node_id, _ = _seed_node_with_questions(client, "PubQ", "pub-q", 1)
    # one draft (unpublished) question on the same node
    draft_q = _mk_question(client, node_id, "Draft q?", "5")

    _make_user("ustudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "ustudent@example.com", STUDENT_PW)
    session = _start(client, headers, mode="free", node_id=node_id)

    resp = client.post(
        f"/api/v1/progress/sessions/{session['id']}/answer",
        json={"question_id": draft_q, "answer": "5",
              "event_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert resp.status_code == 404  # unpublished questions invisible


# ---------------------------------------------------------------------------
# Completion thresholds, required_attempts, max_retries
# ---------------------------------------------------------------------------


def test_completion_thresholds_and_required_attempts(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "Thr", "thr-node", 5)
    level_id = _mk_level(
        client, node_id, "Strict Level",
        question_count="5", min_accuracy_pct="80", min_passing_score="4",
        required_attempts="2",
    )
    _publish(client, f"/admin/levels/{level_id}/publish")

    _make_user("tstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "tstudent@example.com", STUDENT_PW)

    def play(correct: int) -> dict:
        session = _start(client, headers, mode="level", level_id=level_id)
        for i, qid in enumerate(qids[:5]):
            # qids[i] is "What is (i+1)+(i+1)?" → answer 2*(i+1)
            value = str(2 * (i + 1)) if i < correct else "999"
            _answer(client, headers, session["id"], qid, value)
        return _complete(client, headers, session["id"])

    # 4/5 = 80% ✓ qualifies, but required_attempts=2 → not completed yet
    done = play(correct=4)
    assert done["progress"]["status"] == "in_progress"
    assert done["progress"]["attempts_count"] == 1
    assert done["progress"]["best_accuracy_pct"] == 80

    # 3/5 = 60% ✗ does not qualify; attempts_count=2
    done = play(correct=3)
    assert done["progress"]["status"] == "in_progress"
    assert done["progress"]["attempts_count"] == 2
    assert done["progress"]["best_accuracy_pct"] == 80  # best kept

    # 5/5 ✓ qualifies and attempts_count=3 ≥ required 2 → completed
    done = play(correct=5)
    assert done["progress"]["status"] == "completed"
    assert done["progress"]["best_score"] == 5

    # completed level can be replayed (best metrics stay)
    done = play(correct=2)
    assert done["progress"]["status"] == "completed"
    assert done["progress"]["best_score"] == 5


def test_max_retries_blocks_restart(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "Retry", "retry-node", 2)
    level_id = _mk_level(
        client, node_id, "Retry Level",
        question_count="2", min_accuracy_pct="90", min_passing_score="2",
        max_retries="1",
    )
    _publish(client, f"/admin/levels/{level_id}/publish")

    _make_user("rstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "rstudent@example.com", STUDENT_PW)

    # failing attempt (1/2 = 50% < 90%) uses the single retry
    session = _start(client, headers, mode="level", level_id=level_id)
    _answer(client, headers, session["id"], qids[0], "2")
    _answer(client, headers, session["id"], qids[1], "999")
    done = _complete(client, headers, session["id"])
    assert done["progress"]["status"] == "in_progress"
    assert done["progress"]["attempts_count"] == 1

    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": level_id}, headers=headers,
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "retries_exhausted"


# ---------------------------------------------------------------------------
# Unlock rules — prerequisites + score (D-029)
# ---------------------------------------------------------------------------


def test_unlock_rules_prerequisites_and_score(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "Unlock", "unlock-node", 3)

    level_a = _mk_level(client, node_id, "Unlock A", question_count="3",
                        min_accuracy_pct="50", min_passing_score="1")
    level_b = _mk_level(client, node_id, "Unlock B", question_count="3",
                        unlock_mode="prerequisites", prereq_levels=[level_a])
    level_c = _mk_level(client, node_id, "Unlock C", question_count="3",
                        unlock_mode="score", score_level=level_a,
                        min_score="3")
    for lid in (level_a, level_b, level_c):
        _publish(client, f"/admin/levels/{lid}/publish")

    _make_user("ustudent2@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "ustudent2@example.com", STUDENT_PW)

    levels = _levels_payload(headers, client)
    assert levels[level_a]["unlocked"] is True
    assert levels[level_b]["unlocked"] is False   # needs A completed
    assert levels[level_c]["unlocked"] is False   # needs A best_score ≥ 3

    # locked level refuses to start (bypass protection)
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": level_b}, headers=headers,
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "level_locked"

    # play A: 2/3 correct → completes A (score 2), best_score 2
    session = _start(client, headers, mode="level", level_id=level_a)
    _answer(client, headers, session["id"], qids[0], "2")
    _answer(client, headers, session["id"], qids[1], "4")
    _answer(client, headers, session["id"], qids[2], "999")
    done = _complete(client, headers, session["id"])
    assert done["progress"]["status"] == "completed"
    assert level_b in done["newly_unlocked"]       # prereq satisfied
    assert level_c not in done["newly_unlocked"]   # score 2 < 3

    levels = _levels_payload(headers, client)
    assert levels[level_b]["unlocked"] is True
    assert levels[level_c]["unlocked"] is False

    # replay A with 3/3 → best_score 3 → score rule unlocks C
    session = _start(client, headers, mode="level", level_id=level_a)
    for i, qid in enumerate(qids[:3], start=1):
        _answer(client, headers, session["id"], qid, str(2 * i))
    done = _complete(client, headers, session["id"])
    assert level_c in done["newly_unlocked"]

    levels = _levels_payload(headers, client)
    assert levels[level_c]["unlocked"] is True
    assert levels[level_c]["best_score"] == 0  # C itself never played


# ---------------------------------------------------------------------------
# Bypass attempts (phase gate) + session management
# ---------------------------------------------------------------------------


def test_bypass_attempts_rejected(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "Bypass", "bypass-node", 3)
    level_id = _mk_level(client, node_id, "Bypass Level", question_count="3",
                         min_accuracy_pct="100", min_passing_score="3")
    _publish(client, f"/admin/levels/{level_id}/publish")

    _make_user("bstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "bstudent@example.com", STUDENT_PW)

    # 1) no endpoint lets the client declare completion/progress directly
    resp = client.post(
        f"/api/v1/progress/levels/{level_id}/complete", headers=headers
    )
    assert resp.status_code in (404, 405)
    resp = client.post(
        "/api/v1/progress/levels", json={"level_id": level_id,
                                         "completed": True},
        headers=headers,
    )
    assert resp.status_code == 405  # GET exists, POST does not

    # 2) early complete (not all answers in) rejected
    session = _start(client, headers, mode="level", level_id=level_id)
    _answer(client, headers, session["id"], qids[0], "2")
    resp = client.post(
        f"/api/v1/progress/sessions/{session['id']}/complete",
        headers=headers,
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "not_all_answered"

    # 3) failing thresholds never completes the level
    _answer(client, headers, session["id"], qids[1], "999")
    _answer(client, headers, session["id"], qids[2], "999")
    done = _complete(client, headers, session["id"])
    assert done["progress"] is None or done["progress"]["status"] != "completed"
    levels = _levels_payload(headers, client)
    assert levels[level_id]["completed"] is False

    # 4) sprint mode not yet available
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "sprint"}, headers=headers,
    )
    assert resp.status_code == 400

    # 5) free mode requires a node; unknown node → 404
    resp = client.post(
        "/api/v1/progress/sessions", json={"mode": "free"},
        headers=headers,
    )
    assert resp.status_code == 400
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "free", "node_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert resp.status_code == 404

    # 6) abandon frees the active-session slot
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": level_id}, headers=headers,
    )
    # still one active? previous session completed → new start ok
    if resp.status_code == 201:
        sid = resp.json()["id"]
        resp2 = client.post(
            f"/api/v1/progress/sessions/{sid}/abandon", headers=headers
        )
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "abandoned"
        # slot free again
        resp3 = client.post(
            "/api/v1/progress/sessions",
            json={"mode": "level", "level_id": level_id}, headers=headers,
        )
        assert resp3.status_code == 201
        client.post(
            f"/api/v1/progress/sessions/{resp3.json()['id']}/abandon",
            headers=headers,
        )
    else:
        raise AssertionError(f"expected new session, got {resp.status_code}")


def test_attempt_rows_immutable_and_counted(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "Immut", "immut-node", 2)

    _make_user("istudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "istudent@example.com", STUDENT_PW)
    session = _start(client, headers, mode="free", node_id=node_id)
    _answer(client, headers, session["id"], qids[0], "2")
    _answer(client, headers, session["id"], qids[1], "4")
    _complete(client, headers, session["id"])

    db = SessionLocal()
    try:
        attempts = list(
            db.execute(
                select(Attempt).where(
                    Attempt.session_id == uuid.UUID(session["id"])
                )
            ).scalars().all()
        )
        assert len(attempts) == 2
        assert all(a.is_correct is True for a in attempts)
        assert all(a.validation_status == "accepted" for a in attempts)
        assert all(a.content_version >= 1 for a in attempts)

        rows = list(
            db.execute(
                select(PracticeSession).where(
                    PracticeSession.id == uuid.UUID(session["id"])
                )
            ).scalars().all()
        )
        assert rows[0].status == "completed"
        assert rows[0].score == 2

        progress = list(
            db.execute(
                select(UserLevelProgress).where(
                    UserLevelProgress.user_id
                    == attempts[0].user_id
                )
            ).scalars().all()
        )
        # free practice does not create level progress
        assert progress == []
    finally:
        db.close()


def test_service_level_cycle_rejected(client):
    """A → B → A prerequisite cycle is refused at the service layer."""
    _teacher_login(client)
    node_id, _ = _seed_node_with_questions(client, "Cyc", "cyc-node", 1)
    level_a = _mk_level(client, node_id, "Cycle A")
    level_b = _mk_level(client, node_id, "Cycle B",
                        unlock_mode="prerequisites", prereq_levels=[level_a])

    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "pteacher@example.com")
        with pytest.raises(AppError) as exc:
            service.update_level(
                db, user, uuid.UUID(level_a), ctx=_CTX,
                node_id=uuid.UUID(node_id),
                name="Cycle A",
                description=None,
                display_order=0,
                question_count=3,
                time_limit_seconds=None,
                min_accuracy_pct=50,
                min_passing_score=1,
                required_attempts=1,
                max_retries=None,
                xp_reward=0,
                coin_reward=0,
                availability="always",
                unlock_rule={
                    "mode": "prerequisites",
                    "levels": [level_b],
                },
            )
        assert "cycle" in str(exc.value).lower()
        db.rollback()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Rewarded-ad unlocks + session question set (D-169)
# ---------------------------------------------------------------------------


def test_ad_unlock_flow_and_session_questions(client):
    _teacher_login(client)
    node_id, qids = _seed_node_with_questions(client, "AdUn", "ad-un", 2)
    base_id = _mk_level(client, node_id, "Ad Base",
                        question_count="2", display_order="1")
    locked_id = _mk_level(
        client, node_id, "Ad Locked", question_count="2",
        display_order="2", unlock_mode="prerequisites",
        prereq_levels=[base_id],
    )
    _publish(client, f"/admin/levels/{base_id}/publish")
    _publish(client, f"/admin/levels/{locked_id}/publish")

    _make_user("adstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "adstudent@example.com", STUDENT_PW)

    levels = _levels_payload(headers, client)
    assert levels[locked_id]["unlocked"] is False
    # level payload now carries the reward fields the app card shows
    assert levels[locked_id]["xp_reward"] == 0
    assert levels[locked_id]["coin_reward"] == 0

    # starting a locked level is refused
    resp = client.post(
        "/api/v1/progress/sessions",
        json={"mode": "level", "level_id": locked_id}, headers=headers,
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "level_locked"

    # ad-unlock requires a session
    resp = client.post(f"/api/v1/progress/levels/{locked_id}/ad-unlock")
    assert resp.status_code in (401, 403)

    # watch the ad → unlock (idempotent)
    resp = client.post(
        f"/api/v1/progress/levels/{locked_id}/ad-unlock", headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["unlocked"] is True
    resp = client.post(
        f"/api/v1/progress/levels/{locked_id}/ad-unlock", headers=headers
    )
    assert resp.status_code == 200, resp.text

    levels = _levels_payload(headers, client)
    assert levels[locked_id]["unlocked"] is True

    # now the level starts, and its question set is served in a stable order
    session = _start(client, headers, mode="level", level_id=locked_id)
    assert session["total_questions"] == 2
    resp = client.get(
        f"/api/v1/progress/sessions/{session['id']}/questions",
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    first = [q["id"] for q in resp.json()]
    assert len(first) == 2
    assert set(first) <= set(qids)
    # same order on every fetch (resume shows the same set)
    resp2 = client.get(
        f"/api/v1/progress/sessions/{session['id']}/questions",
        headers=headers,
    )
    assert [q["id"] for q in resp2.json()] == first

    # another user cannot read this session's questions
    _make_user("nosy@example.com", STUDENT_PW, "student")
    other = _api_headers(client, "nosy@example.com", STUDENT_PW)
    resp = client.get(
        f"/api/v1/progress/sessions/{session['id']}/questions",
        headers=other,
    )
    assert resp.status_code == 404


def test_ad_unlock_rejects_unknown_level(client):
    _make_user("adbad@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "adbad@example.com", STUDENT_PW)
    resp = client.post(
        "/api/v1/progress/levels/00000000-0000-0000-0000-000000000001"
        "/ad-unlock",
        headers=headers,
    )
    assert resp.status_code == 404
