"""Phase 6 — Mathematics content engine (D-027).

Hierarchy rules, per-type validation, publishing + versioning, duplicate,
CSV/Excel bulk import via one shared validation engine, app API
(published-only), content.manage gating, audit. Real PostgreSQL.
"""

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.db.models.auth import AuditLog
from app.db.models.content import ContentNode, Question
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from app.modules.content import service
from app.modules.content.validators import validate_import_row, validate_question
from tests.conftest import requires_db

pytestmark = requires_db

TEACHER_PW = "Teach3r-Secure-Pass!"
MANAGER_PW = "Manage3r-Secure-Pass!"
STUDENT_PW = "Stud3nt-Secure-Pass!"

_CTX = SimpleNamespace(ip="test", user_agent="pytest", request_id="phase6")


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
    _make_user("cteacher@example.com", TEACHER_PW, "teacher")
    resp = _ui_login(client, "cteacher@example.com", TEACHER_PW)
    assert resp.status_code == 303, resp.text


def _api_headers(client, email: str, password: str) -> dict:
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _mk_node(client, parent: str | None = None, title: str = "Algebra",
             slug: str = "algebra") -> str:
    data: dict = {"title": title, "slug": slug}
    if parent:
        data["parent"] = parent
    resp = client.post(
        "/admin/content/new", data=data, follow_redirects=False
    )
    assert resp.status_code == 303, resp.text
    location = resp.headers["location"]
    assert "error=" not in location, f"node create failed: {location}"
    return location.rsplit("/", 1)[-1]


def _mk_question(client, node_id: str, **overrides) -> str:
    payload: dict = {
        "node_id": node_id,
        "qtype": "mcq",
        "statement": "Solve: 2x + 3 = 11",
        "answer": "x = 4",
        "options": "x = 3\nx = 4\nx = 5\nx = 6",
        "marks": "2",
    }
    payload.update(overrides)
    resp = client.post(
        "/admin/questions/new", data=payload, follow_redirects=False
    )
    assert resp.status_code == 303, resp.text
    location = resp.headers["location"]
    assert "error=" not in location, f"question create failed: {location}"
    return location.rsplit("/", 1)[-1]


def _get_node(node_id: str) -> ContentNode | None:
    db = SessionLocal()
    try:
        return db.get(ContentNode, uuid.UUID(node_id))
    finally:
        db.close()


def _get_question(qid: str) -> Question | None:
    db = SessionLocal()
    try:
        return db.get(Question, uuid.UUID(qid))
    finally:
        db.close()


def _csv_files(content: str, name: str = "questions.csv") -> dict:
    return {"file": (name, content.encode(), "text/csv")}


def _xlsx_files(content: bytes, name: str = "questions.xlsx") -> dict:
    return {
        "file": (
            name,
            content,
            "application/vnd.openxmlformats-officedocument"
            ".spreadsheetml.sheet",
        )
    }


CSV_HEADER = (
    "node_path,type,statement,options,answer,explanation,difficulty,"
    "time_limit_seconds,marks\n"
)


def _make_xlsx(rows: list[list]) -> bytes:
    from io import BytesIO

    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["node_path", "type", "statement", "options", "answer",
               "explanation", "difficulty", "time_limit_seconds", "marks"])
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Shared validation engine (no HTTP)
# ---------------------------------------------------------------------------


def test_validator_choice_types():
    r = validate_question(
        qtype="mcq", statement="Pick one", answer_raw="alpha",
        options_raw=["Alpha", "Beta", "Gamma"],
    )
    assert r.ok
    assert r.answer == {"option_keys": ["A"]}
    assert r.options == [
        {"key": "A", "text": "Alpha"},
        {"key": "B", "text": "Beta"},
        {"key": "C", "text": "Gamma"},
    ]

    # letter answer resolves to its key
    r2 = validate_question(
        qtype="mcq", statement="Pick one", answer_raw="B",
        options_raw=["Alpha", "Beta", "Gamma"],
    )
    assert r2.ok and r2.answer == {"option_keys": ["B"]}

    r3 = validate_question(
        qtype="mcq", statement="Pick", answer_raw="Zeta",
        options_raw=["Alpha", "Beta"],
    )
    assert not r3.ok and any("exactly match" in e for e in r3.errors)

    # duplicates collapse → below minimum
    r4 = validate_question(
        qtype="mcq", statement="Pick", answer_raw="Alpha",
        options_raw=["Alpha", "Alpha"],
    )
    assert not r4.ok and any("at least 2 distinct" in e for e in r4.errors)


def test_validator_numeric_and_true_false():
    r = validate_question(
        qtype="numeric", statement="15% of 240?", answer_raw="36",
        tolerance_raw="0.5",
    )
    assert r.ok and r.answer == {"value": 36.0, "tolerance": 0.5}

    r = validate_question(
        qtype="true_false", statement="2 is prime", answer_raw="TRUE"
    )
    assert r.ok and r.answer == {"value": True}

    r = validate_question(
        qtype="numeric", statement="q", answer_raw="abc"
    )
    assert not r.ok and any("must be a number" in e for e in r.errors)

    r = validate_question(
        qtype="numeric", statement="q", answer_raw="1", tolerance_raw="-1"
    )
    assert not r.ok and any(">= 0" in e for e in r.errors)


def test_validator_missing_number_and_calc():
    # missing_number is a choice-type question (options required)
    r = validate_question(
        qtype="missing_number", statement="3 + x = 10, so x = ?",
        answer_raw="7", options_raw=["6", "7"],
    )
    assert r.ok and r.answer == {"option_keys": ["B"]}

    r = validate_question(
        qtype="missing_number", statement="3 + x = ?", answer_raw="7"
    )
    assert not r.ok and any("at least 2 distinct" in e for e in r.errors)

    r = validate_question(
        qtype="calc_challenge", statement="Simplify 2(3+4)", answer_raw="14",
        tolerance_raw="0.01",
    )
    assert r.ok and r.answer == {"value": 14.0, "tolerance": 0.01}


def test_validate_import_row():
    payload, errors = validate_import_row(
        {"node_path": "algebra/equations", "type": "numeric",
         "statement": "1+1?", "answer": "2"},
        2,
    )
    assert payload is not None and errors == []
    assert payload["answer"] == {"value": 2.0, "tolerance": 0.0}
    assert payload["marks"] == 1

    payload, errors = validate_import_row(
        {"type": "numeric", "statement": "1+1?", "answer": "2"}, 2
    )
    assert payload is None
    assert errors[0].startswith("row 2:") and "node_path" in errors[0]

    payload, errors = validate_import_row(
        {"node_path": "x", "type": "mcq", "statement": "q",
         "answer": "C", "options": "A||B"},
        3,
    )
    assert payload is None and any("exactly match" in e for e in errors)


# ---------------------------------------------------------------------------
# Hierarchy rules (service level)
# ---------------------------------------------------------------------------


def test_hierarchy_rules():
    _make_user("hier@example.com", TEACHER_PW, "teacher")
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, "hier@example.com")

        with pytest.raises(AppError) as exc:
            service.create_node(
                db, user, parent_id=None, node_type="subcategory",
                title="Bad root", slug=None, description=None,
                difficulty=None, estimated_minutes=None, display_order=0,
                ctx=_CTX,
            )
        assert "Root nodes must be categories" in str(exc.value)

        root = service.create_node(
            db, user, parent_id=None, node_type="category",
            title="Algebra", slug=None, description=None,
            difficulty=None, estimated_minutes=None, display_order=0,
            ctx=_CTX,
        )
        sub = service.create_node(
            db, user, parent_id=root.id, node_type="subcategory",
            title="Equations", slug=None, description=None,
            difficulty=None, estimated_minutes=None, display_order=0,
            ctx=_CTX,
        )
        topic = service.create_node(
            db, user, parent_id=sub.id, node_type="topic",
            title="Linear", slug=None, description=None,
            difficulty=None, estimated_minutes=None, display_order=0,
            ctx=_CTX,
        )
        leaf = service.create_node(
            db, user, parent_id=topic.id, node_type="subtopic",
            title="One step", slug=None, description=None,
            difficulty=None, estimated_minutes=None, display_order=0,
            ctx=_CTX,
        )
        assert (root.type, sub.type, topic.type, leaf.type) == (
            "category", "subcategory", "topic", "subtopic",
        )

        # subtopic is a leaf
        with pytest.raises(AppError) as exc:
            service.create_node(
                db, user, parent_id=leaf.id, node_type="category",
                title="Too deep", slug=None, description=None,
                difficulty=None, estimated_minutes=None, display_order=0,
                ctx=_CTX,
            )
        assert "leaves" in str(exc.value)

        # strict chain: category → subcategory only
        with pytest.raises(AppError) as exc:
            service.create_node(
                db, user, parent_id=root.id, node_type="topic",
                title="Bad order", slug=None, description=None,
                difficulty=None, estimated_minutes=None, display_order=0,
                ctx=_CTX,
            )
        assert "subcategory" in str(exc.value)

        # sibling slug conflict
        with pytest.raises(AppError) as exc:
            service.create_node(
                db, user, parent_id=None, node_type="category",
                title="Algebra 2", slug="algebra", description=None,
                difficulty=None, estimated_minutes=None, display_order=0,
                ctx=_CTX,
            )
        assert "already exists" in str(exc.value)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# HTTP: tree CRUD, publish/versioning, question lifecycle
# ---------------------------------------------------------------------------


def test_content_tree_crud_and_publish_versioning(client):
    _teacher_login(client)
    node_id = _mk_node(client, title="Geometry", slug="geometry")

    resp = client.get(f"/admin/content/{node_id}")
    assert resp.status_code == 200 and "Geometry" in resp.text

    # duplicate sibling slug rejected (409)
    resp = client.post(
        "/admin/content/new",
        data={"title": "Geometry again", "slug": "geometry"},
        follow_redirects=False,
    )
    assert resp.status_code == 409 and "already exists" in resp.text

    # publish → snapshot v1
    resp = client.post(
        f"/admin/content/{node_id}/publish", follow_redirects=False
    )
    assert resp.status_code == 303
    node = _get_node(node_id)
    assert node.status == "published" and node.content_version == 1

    # editing a published node bumps its content version
    resp = client.post(
        f"/admin/content/{node_id}",
        data={"title": "Geometry II", "slug": "geometry"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    node = _get_node(node_id)
    assert node.content_version == 2 and node.title == "Geometry II"

    # delete refused while questions exist
    qid = _mk_question(client, node_id)
    resp = client.post(
        f"/admin/content/{node_id}/delete", follow_redirects=False
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # delete refused while children exist
    child = _mk_node(client, parent=node_id, title="Angles", slug="angles")

    # remove question → still has child → still refused
    resp = client.post(
        f"/admin/questions/{qid}/delete", follow_redirects=False
    )
    assert resp.status_code == 303
    resp = client.post(
        f"/admin/content/{node_id}/delete", follow_redirects=False
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # remove child → delete succeeds
    resp = client.post(
        f"/admin/content/{child}/delete", follow_redirects=False
    )
    assert resp.status_code == 303
    resp = client.post(
        f"/admin/content/{node_id}/delete", follow_redirects=False
    )
    assert resp.status_code == 303 and "error=" not in resp.headers["location"]
    assert _get_node(node_id) is None


def test_question_crud_publish_duplicate(client):
    _teacher_login(client)
    node_id = _mk_node(client, title="Arithmetic", slug="arithmetic")
    qid = _mk_question(client, node_id)

    # invalid mcq answer rejected
    resp = client.post(
        "/admin/questions/new",
        data={
            "node_id": node_id, "qtype": "mcq", "statement": "Bad one",
            "answer": "nope", "options": "A1\nA2",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303 and "error=" in resp.headers["location"]

    # edit while draft → no version bump yet
    resp = client.post(
        f"/admin/questions/{qid}",
        data={
            "node_id": node_id, "qtype": "mcq",
            "statement": "Solve: 2x + 3 = 11 (edited)",
            "answer": "x = 4", "options": "x = 3\nx = 4\nx = 5",
            "marks": "3",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    q = _get_question(qid)
    assert q.content_version == 1 and "(edited)" in q.statement

    # publish → snapshot at current version, status published
    resp = client.post(
        f"/admin/questions/{qid}/publish", follow_redirects=False
    )
    assert resp.status_code == 303
    q = _get_question(qid)
    assert q.status == "published" and q.content_version == 1

    # editing published → version bump + snapshot
    resp = client.post(
        f"/admin/questions/{qid}",
        data={
            "node_id": node_id, "qtype": "mcq",
            "statement": "Solve: 2x + 3 = 11 (v2)",
            "answer": "x = 4", "options": "x = 3\nx = 4\nx = 5",
            "marks": "3",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    q = _get_question(qid)
    assert q.content_version == 2 and q.statement.endswith("(v2)")

    db = SessionLocal()
    try:
        from app.db.models.content import QuestionVersion

        versions = list(
            db.execute(
                select(QuestionVersion).where(
                    QuestionVersion.question_id == uuid.UUID(qid)
                )
            ).scalars().all()
        )
        assert sorted(v.content_version for v in versions) == [1, 2]
    finally:
        db.close()

    # duplicate → fresh draft copy
    resp = client.post(
        f"/admin/questions/{qid}/duplicate", follow_redirects=False
    )
    assert resp.status_code == 303
    dup_id = resp.headers["location"].rsplit("/", 1)[-1]
    assert dup_id != qid
    dup = _get_question(dup_id)
    assert dup.status == "draft" and dup.statement.endswith("(v2)")

    # search filter
    resp = client.get("/admin/questions?q=v2")
    assert resp.status_code == 200 and "(v2)" in resp.text
    resp = client.get("/admin/questions?q=zzz-no-match")
    assert resp.status_code == 200 and "No questions match" in resp.text


def test_content_manage_permissions_and_audit(client):
    _teacher_login(client)
    node_id = _mk_node(client, title="Trig", slug="trigonometry")
    qid = _mk_question(client, node_id)
    assert (
        client.post(
            f"/admin/content/{node_id}/publish", follow_redirects=False
        ).status_code
        == 303
    )
    assert (
        client.post(
            f"/admin/questions/{qid}/publish", follow_redirects=False
        ).status_code
        == 303
    )

    # unauthenticated → login redirect
    client.cookies.clear()
    resp = client.get("/admin/content", follow_redirects=False)
    assert resp.status_code == 303 and resp.headers["location"] == "/admin/login"
    resp = client.post(
        "/admin/content/new", data={"title": "Hack"},
        follow_redirects=False,
    )
    assert resp.status_code == 303 and resp.headers["location"] == "/admin/login"

    # logged-in admin WITHOUT content.manage → 403 envelope
    _make_user("cmanager@example.com", MANAGER_PW, "manager")
    resp = _ui_login(client, "cmanager@example.com", MANAGER_PW)
    assert resp.status_code == 303
    resp = client.get("/admin/content")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"
    resp = client.post(
        "/admin/content/new", data={"title": "Nope"}, follow_redirects=False
    )
    assert resp.status_code == 403

    # any authenticated user may READ published content via the app API
    _make_user("cstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "cstudent@example.com", STUDENT_PW)
    resp = client.get("/api/v1/math/tree", headers=headers)
    assert resp.status_code == 200

    # audit trail for the teacher's writes
    db = SessionLocal()
    try:
        actions = [
            row.action
            for row in db.execute(
                select(AuditLog)
                .where(AuditLog.action.like("content.%"))
                .order_by(AuditLog.created_at.desc())
                .limit(30)
            ).scalars().all()
        ]
    finally:
        db.close()
    assert "content.node_created" in actions
    assert "content.question_created" in actions
    assert "content.node_published" in actions
    assert "content.question_published" in actions


# ---------------------------------------------------------------------------
# Bulk import — CSV + Excel through ONE shared engine (D-027)
# ---------------------------------------------------------------------------


def test_import_csv_valid_and_invalid(client):
    _teacher_login(client)
    fractions_id = _mk_node(client, title="Fractions", slug="fractions")

    # valid CSV → 2 inserted as drafts, source="import"
    body = CSV_HEADER + (
        "fractions,numeric,What is 1/2 + 1/4?,,0.75,Common denominator,"
        "beginner,,1\n"
        "fractions,mcq,Which is larger?,1/3||1/2||2/5,1/2,Compare,"
        "beginner,,2\n"
    )
    resp = client.post(
        "/admin/questions/import", files=_csv_files(body),
        follow_redirects=False,
    )
    assert resp.status_code == 200 and "Imported 2 questions" in resp.text

    db = SessionLocal()
    try:
        imported = list(
            db.execute(
                select(Question).where(
                    Question.source == "import",
                    Question.node_id == uuid.UUID(fractions_id),
                )
            ).scalars().all()
        )
        assert len(imported) == 2
        assert all(q.status == "draft" for q in imported)
        mcq = next(q for q in imported if q.type == "mcq")
        assert mcq.answer == {"option_keys": ["B"]}
        assert mcq.options == [
            {"key": "A", "text": "1/3"},
            {"key": "B", "text": "1/2"},
            {"key": "C", "text": "2/5"},
        ]
        numeric = next(q for q in imported if q.type == "numeric")
        assert numeric.answer == {"value": 0.75, "tolerance": 0.0}
    finally:
        db.close()

    # invalid CSV → all-or-nothing with row-numbered report
    bad = CSV_HEADER + (
        "fractions,numeric,Good row?,,5,,beginner,,1\n"
        "fractions,numeric,Bad answer?,,not-a-number,,beginner,,1\n"
        "ghost/path,mcq,Unknown node?,A||B,A,,beginner,,1\n"
    )
    resp = client.post(
        "/admin/questions/import", files=_csv_files(bad),
        follow_redirects=False,
    )
    assert resp.status_code == 400
    assert "nothing was imported" in resp.text
    assert "row 3" in resp.text and "must be a number" in resp.text
    assert "row 4" in resp.text and "not found" in resp.text

    db = SessionLocal()
    try:
        count = len(
            list(
                db.execute(
                    select(Question).where(
                        Question.source == "import",
                        Question.node_id == uuid.UUID(fractions_id),
                    )
                ).scalars().all()
            )
        )
    finally:
        db.close()
    assert count == 2  # unchanged — all-or-nothing


def test_import_excel_uses_same_engine(client):
    _teacher_login(client)
    pct_id = _mk_node(client, title="Percentages", slug="percentages")

    rows = [
        ["percentages", "numeric", "20% of 150?", "", "30", "0.2*150",
         "beginner", "", 1],
        ["percentages", "true_false", "50% of 10 is 5?", "", "true", "",
         "beginner", "", 1],
    ]
    resp = client.post(
        "/admin/questions/import",
        files=_xlsx_files(_make_xlsx(rows)),
        follow_redirects=False,
    )
    assert resp.status_code == 200 and "Imported 2 questions" in resp.text

    db = SessionLocal()
    try:
        imported = list(
            db.execute(
                select(Question).where(
                    Question.source == "import",
                    Question.node_id == uuid.UUID(pct_id),
                )
            ).scalars().all()
        )
        assert len(imported) == 2
        tf = next(q for q in imported if q.type == "true_false")
        assert tf.answer == {"value": True}
    finally:
        db.close()

    # invalid Excel row → SAME shared validation, all-or-nothing
    bad_rows = [
        ["percentages", "mcq", "Pick", "A||B", "C", "", "beginner", "", 1],
    ]
    resp = client.post(
        "/admin/questions/import",
        files=_xlsx_files(_make_xlsx(bad_rows), name="bad.xlsx"),
        follow_redirects=False,
    )
    assert resp.status_code == 400
    assert "nothing was imported" in resp.text and "row 2" in resp.text

    # unsupported extension rejected
    resp = client.post(
        "/admin/questions/import",
        files={"file": ("q.txt", b"hello", "text/plain")},
        follow_redirects=False,
    )
    assert resp.status_code == 400 and "Unsupported file type" in resp.text


# ---------------------------------------------------------------------------
# App-facing API — published content only
# ---------------------------------------------------------------------------


def _publish_tree(client) -> tuple[str, str, str, str]:
    """category → subcategory → topic with one published numeric question."""
    root = _mk_node(client, title="RootAlgebra", slug="root-algebra")
    sub = _mk_node(client, parent=root, title="SubEquations",
                   slug="sub-equations")
    topic = _mk_node(client, parent=sub, title="TopicLinear",
                     slug="topic-linear")
    qid = _mk_question(
        client, topic, statement="2+2=?", qtype="numeric", answer="4",
        options="", marks="1",
    )
    for nid in (root, sub, topic):
        resp = client.post(
            f"/admin/content/{nid}/publish", follow_redirects=False
        )
        assert resp.status_code == 303
    resp = client.post(
        f"/admin/questions/{qid}/publish", follow_redirects=False
    )
    assert resp.status_code == 303
    return root, sub, topic, qid


def test_tree_reports_question_counts(client):
    """Roots carry a subtree question total for the quiz hub (D-174)."""
    _teacher_login(client)
    # unique slugs: the shared suite may run this beside other tree tests
    suffix = uuid.uuid4().hex[:8]
    root = _mk_node(client, title=f"HubRoot{suffix}", slug=f"hub-root-{suffix}")
    sub = _mk_node(client, parent=root, title=f"HubSub{suffix}",
                   slug=f"hub-sub-{suffix}")
    topic = _mk_node(client, parent=sub, title=f"HubTopic{suffix}",
                     slug=f"hub-topic-{suffix}")
    q_topic = _mk_question(
        client, topic, statement="2+2=?", qtype="numeric", answer="4",
        options="", marks="1",
    )
    q_sub = _mk_question(
        client, sub, statement="3+3=?", qtype="numeric", answer="6",
        options="", marks="1",
    )
    draft = _mk_question(
        client, topic, statement="draft q", qtype="numeric", answer="0",
        options="", marks="1",
    )
    for nid in (root, sub, topic):
        resp = client.post(f"/admin/content/{nid}/publish", follow_redirects=False)
        assert resp.status_code == 303
    for qid in (q_topic, q_sub):
        resp = client.post(f"/admin/questions/{qid}/publish", follow_redirects=False)
        assert resp.status_code == 303

    _make_user("hubstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "hubstudent@example.com", STUDENT_PW)
    resp = client.get("/api/v1/math/tree", headers=headers)
    assert resp.status_code == 200

    by_title = {item["title"]: item for item in resp.json()}
    key = f"HubRoot{suffix}"
    # subtree total: the published topic question + the published sub one;
    # the draft under the topic would make it 3 if it leaked into counts
    assert by_title[key]["question_count"] == 2
    assert by_title[key]["children"][0]["type"] == "subcategory"
    assert draft  # created and left unpublished on purpose


def test_api_published_only(client):
    _teacher_login(client)
    root, sub, topic, qid = _publish_tree(client)

    # unauthenticated → 401 envelope (Bearer required)
    resp = client.get("/api/v1/math/tree")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] in ("unauthorized", "not_authenticated")

    _make_user("astudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "astudent@example.com", STUDENT_PW)

    resp = client.get("/api/v1/math/tree", headers=headers)
    assert resp.status_code == 200
    tree = resp.json()
    roots = [n for n in tree if n["title"] == "RootAlgebra"]
    assert len(roots) == 1
    assert roots[0]["content_version"] == 1
    assert any(c["title"] == "SubEquations" for c in roots[0]["children"])

    resp = client.get(f"/api/v1/math/nodes/{topic}", headers=headers)
    assert resp.status_code == 200 and resp.json()["title"] == "TopicLinear"

    resp = client.get(
        f"/api/v1/math/nodes/{topic}/questions", headers=headers
    )
    assert resp.status_code == 200
    questions = resp.json()
    assert len(questions) == 1
    assert questions[0]["answer"] == {"value": 4.0, "tolerance": 0.0}
    assert questions[0]["type"] == "numeric"

    # draft node invisible
    draft = _mk_node(client, title="SecretDraft", slug="secret-draft")
    resp = client.get(f"/api/v1/math/nodes/{draft}", headers=headers)
    assert resp.status_code == 404
    resp = client.get("/api/v1/math/tree", headers=headers)
    assert "SecretDraft" not in resp.text

    # draft question invisible
    draft_q = _mk_question(
        client, topic, statement="Draft q?", answer="x = 1",
        options="x = 1\nx = 2",
    )
    resp = client.get(
        f"/api/v1/math/nodes/{topic}/questions", headers=headers
    )
    assert len(resp.json()) == 1

    # unpublish topic → node and its questions disappear
    resp = client.post(
        f"/admin/content/{topic}/unpublish", follow_redirects=False
    )
    assert resp.status_code == 303
    resp = client.get(f"/api/v1/math/nodes/{topic}", headers=headers)
    assert resp.status_code == 404
    resp = client.get(
        f"/api/v1/math/nodes/{topic}/questions", headers=headers
    )
    assert resp.status_code == 404

    assert _get_question(draft_q).status == "draft"
    assert _get_question(qid).status == "published"


def test_api_deleted_node_returns_404(client):
    _teacher_login(client)
    node_id = _mk_node(client, title="TempNode", slug="temp-node")
    client.post(
        f"/admin/content/{node_id}/publish", follow_redirects=False
    )
    client.post(
        f"/admin/content/{node_id}/delete", follow_redirects=False
    )
    assert _get_node(node_id) is None

    _make_user("dstudent@example.com", STUDENT_PW, "student")
    headers = _api_headers(client, "dstudent@example.com", STUDENT_PW)
    resp = client.get(f"/api/v1/math/nodes/{node_id}", headers=headers)
    assert resp.status_code == 404


# --------------------------------------------------------------------------
# D-168 — visual questions (image_url) + one-click import template
# --------------------------------------------------------------------------


def test_question_image_url_roundtrip(client):
    """Save an https image URL → it survives in the DB and the edit form."""
    _teacher_login(client)
    node_id = _mk_node(client, title="Figures", slug="figures-img")
    qid = _mk_question(
        client, node_id, image_url="https://cdn.example.com/fig1.png"
    )
    q = _get_question(qid)
    assert q is not None
    assert q.image_url == "https://cdn.example.com/fig1.png"

    page = client.get(f"/admin/questions/{qid}")
    assert page.status_code == 200
    assert "https://cdn.example.com/fig1.png" in page.text


def test_question_image_url_rejects_non_http(client):
    """javascript: URLs must never reach an <img src>."""
    _teacher_login(client)
    node_id = _mk_node(client, title="Geometry Img", slug="geometry-img")
    resp = client.post(
        "/admin/questions/new",
        data={
            "node_id": node_id,
            "qtype": "mcq",
            "statement": "Which shape has three sides?",
            "answer": "triangle",
            "options": "triangle|square",
            "image_url": "javascript:alert(1)",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "error=" in resp.headers["location"]


def test_import_row_passes_image_url():
    payload, errors = validate_import_row(
        {
            "node_path": "algebra/linear",
            "type": "mcq",
            "statement": "Solve 2x = 6",
            "options": "x = 2 | x = 3",
            "answer": "x = 3",
            "image_url": "https://cdn.example.com/q.png",
        },
        2,
    )
    assert errors == []
    assert payload is not None
    assert payload["image_url"] == "https://cdn.example.com/q.png"


def test_import_row_rejects_bad_image_scheme():
    payload, errors = validate_import_row(
        {
            "node_path": "a/b",
            "type": "numeric",
            "statement": "1 + 1 = ?",
            "answer": "2",
            "image_url": "javascript:x",
        },
        3,
    )
    assert payload is None
    assert any("image_url" in e for e in errors)


def test_import_template_csv(client):
    """The template download must carry the exact import column contract."""
    _teacher_login(client)
    resp = client.get("/admin/questions/import/template")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    header = resp.text.splitlines()[0]
    assert header == (
        "node_path,type,statement,options,answer,explanation,hint,"
        "difficulty,time_limit_seconds,marks,image_url"
    )
    assert "attachment" in resp.headers.get("content-disposition", "")
    assert len(resp.text.splitlines()) > 1
