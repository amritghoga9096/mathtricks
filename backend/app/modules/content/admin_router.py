"""Admin content management pages — /admin/content, /admin/questions.

All writes require `content.manage` + CSRF origin check; all writes audited.
"""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.core.exceptions import AppError
from app.db.models.content import ContentNode, Question
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.admin.deps import admin_scope, csrf_origin_check, require_admin_permission
from app.modules.auth.deps import get_request_context
from app.modules.content import service
from app.modules.content.repositories import (
    children_of,
    get_node,
    get_question,
    list_all_nodes,
    questions_in_node,
)
from app.modules.content.validators import (
    DIFFICULTIES,
    NEXT_NODE_TYPE,
    NODE_TYPES,
    QUESTION_TYPES,
)
from app.modules.site.branding import install_branding

router = APIRouter(tags=["admin-content"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "admin"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)

content_dep = [Depends(require_admin_permission("content.manage"))]
content_post_dep = content_dep + [Depends(csrf_origin_check)]

NAV = [
    ("dashboard", "/admin/", "Dashboard"),
    ("orgs", "/admin/orgs", "Organizations"),
    ("users", "/admin/users", "Users"),
    ("content", "/admin/content", "Content"),
    ("questions", "/admin/questions", "Questions"),
    ("levels", "/admin/levels", "Levels"),
    ("badges", "/admin/badges", "Rewards"),
    ("roles", "/admin/roles", "Roles"),
    ("audit", "/admin/audit", "Audit log"),
    ("settings", "/admin/settings", "Settings"),
    ("secrets", "/admin/secrets", "Secrets vault"),
    ("flags", "/admin/flags", "Feature flags"),
]


def _page(request: Request, name: str, ctx: dict, status: int = 200) -> HTMLResponse:
    ctx = {**ctx, **admin_scope(request), "request": request, "nav": NAV, "active": _active(name)}
    return templates.TemplateResponse(request, name, ctx, status_code=status)


def _active(name: str) -> str:
    if name.startswith("content"):
        return "content"
    if name.startswith("question"):
        return "questions"
    return name


def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303)


def _err(request: Request, message: str, status: int = 400) -> HTMLResponse:
    return _page(
        request,
        "content_list.html",
        {"tree": [], "error": message, "types": NODE_TYPES},
        status=status,
    )


# ---------------------------------------------------------------------------
# Tree
# ---------------------------------------------------------------------------


def _scoped_node(db, request: Request, node_id: uuid.UUID):
    """Fetch a node the acting admin is actually allowed to touch (Phase 18).

    Tenant admins get platform content plus their own org; platform staff get
    the platform tree. Anything else is `None`, which every caller already
    treats as "not found" -> redirect out. Before this, these pages fetched by
    raw uuid and would happily hand back another school's node.
    """
    org_id = getattr(request.state, "organization_id", None)
    return get_node(db, node_id, org_id)


@router.get("/admin/content", dependencies=content_dep)
def content_home(request: Request, error: str | None = None):
    db = SessionLocal()
    try:
        # Tenant admins manage their own tree; platform staff pass no org
        # state and therefore keep the platform tree (D-068). Explicit
        # `?scope=platform` is available to a tenant admin who needs to see
        # what platform content exists — read-only in this phase.
        org_id = getattr(request.state, "organization_id", None)
        scope = "platform" if request.query_params.get("scope") == "platform" else None
        nodes = list_all_nodes(db, None if scope == "platform" else org_id)
        tree = service.build_tree(nodes)
        return _page(
            request,
            "content_list.html",
            {"tree": tree, "error": error, "types": NODE_TYPES},
        )
    finally:
        db.close()


@router.get("/admin/content/new", dependencies=content_dep)
def node_create_form(
    request: Request,
    parent: str | None = None,
    error: str | None = None,
):
    db = SessionLocal()
    try:
        parent_node = None
        suggested_type = "category"
        if parent:
            try:
                parent_node = _scoped_node(db, request, uuid.UUID(parent))
            except ValueError:
                parent_node = None
            if parent_node is None:
                return _redirect("/admin/content")
            suggested_type = NEXT_NODE_TYPE.get(parent_node.type, "category")
        return _page(
            request,
            "node_form.html",
            {
                "node": None,
                "parent": parent_node,
                "suggested_type": suggested_type,
                "types": NODE_TYPES,
                "difficulties": DIFFICULTIES,
                "error": error,
            },
        )
    finally:
        db.close()


def _parse_optional_int(raw: str, field: str) -> int | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return int(float(raw))
    except ValueError:
        raise AppError(400, "validation_error", f"{field} must be a number") from None


@router.post("/admin/content/new", dependencies=content_post_dep)
def node_create(
    request: Request,
    parent: str | None = Form(default=None),
    title: str = Form(...),
    slug: str = Form(default=""),
    description: str = Form(default=""),
    difficulty: str = Form(default=""),
    estimated_minutes: str = Form(default=""),
    display_order: str = Form(default="0"),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    parent_id = None
    if parent:
        try:
            parent_id = uuid.UUID(parent)
        except ValueError:
            raise AppError(400, "invalid_parent", "Invalid parent") from None
    db = SessionLocal()
    try:
        parent_node = _scoped_node(db, request, parent_id) if parent_id else None
        node_type = NEXT_NODE_TYPE.get(parent_node.type, "category") if parent_node else "category"
        node = service.create_node(
            db,
            admin,
            parent_id=parent_id,
            node_type=node_type,
            title=title,
            slug=slug,
            description=description,
            difficulty=difficulty or None,
            estimated_minutes=_parse_optional_int(estimated_minutes, "Estimated minutes"),
            display_order=int(_parse_optional_int(display_order, "Display order") or 0),
            ctx=ctx,
        )
        return _redirect(f"/admin/content/{node.id}")
    except AppError as exc:
        return _page(
            request,
            "node_form.html",
            {
                "node": None,
                "parent": None,
                "suggested_type": "category",
                "types": NODE_TYPES,
                "difficulties": DIFFICULTIES,
                "error": exc.message
                + (f" — {'; '.join(exc.details)}" if isinstance(exc.details, list) else ""),
            },
            status=exc.status_code,
        )
    finally:
        db.close()


@router.get("/admin/content/{node_id}", dependencies=content_dep)
def node_detail(request: Request, node_id: str, error: str | None = None, saved: str | None = None):
    db = SessionLocal()
    try:
        try:
            nid = uuid.UUID(node_id)
        except ValueError:
            return _redirect("/admin/content")
        node = _scoped_node(db, request, nid)
        if node is None:
            return _redirect("/admin/content")
        kids = children_of(db, node.id)
        questions = questions_in_node(db, node.id)
        return _page(
            request,
            "node_detail.html",
            {
                "node": node,
                "children": kids,
                "questions": questions,
                "next_type": NEXT_NODE_TYPE.get(node.type),
                "difficulties": DIFFICULTIES,
                "error": error,
                "saved": saved,
            },
        )
    finally:
        db.close()


@router.post("/admin/content/{node_id}", dependencies=content_post_dep)
def node_update(
    request: Request,
    node_id: str,
    title: str = Form(...),
    slug: str = Form(default=""),
    description: str = Form(default=""),
    difficulty: str = Form(default=""),
    estimated_minutes: str = Form(default=""),
    display_order: str = Form(default="0"),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        nid = uuid.UUID(node_id)
        node = service.update_node(
            db,
            admin,
            nid,
            title=title,
            slug=slug,
            description=description,
            difficulty=difficulty or None,
            estimated_minutes=_parse_optional_int(estimated_minutes, "Estimated minutes"),
            display_order=int(_parse_optional_int(display_order, "Display order") or 0),
            ctx=ctx,
        )
        return _redirect(f"/admin/content/{node.id}?saved=updated")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid node"
        return _redirect(f"/admin/content/{node_id}?error={message}")
    finally:
        db.close()


def _status_change(request: Request, node_id: str, status: str):
    db = SessionLocal()
    try:
        user = _resolve_admin(request)
        service.set_node_status(db, user, uuid.UUID(node_id), status, get_request_context(request))
        return _redirect(f"/admin/content/{node_id}?saved={status}")
    except AppError as exc:
        return _redirect(f"/admin/content/{node_id}?error={exc.message}")
    finally:
        db.close()


def _resolve_admin(request: Request) -> User:
    from app.modules.admin.deps import get_admin_user

    return get_admin_user(request)


@router.post("/admin/content/{node_id}/publish", dependencies=content_post_dep)
def node_publish(request: Request, node_id: str):
    return _status_change(request, node_id, "published")


@router.post("/admin/content/{node_id}/unpublish", dependencies=content_post_dep)
def node_unpublish(request: Request, node_id: str):
    return _status_change(request, node_id, "draft")


@router.post("/admin/content/{node_id}/delete", dependencies=content_post_dep)
def node_delete(request: Request, node_id: str):
    try:
        nid = uuid.UUID(node_id)
    except ValueError:
        return _redirect("/admin/content")
    db = SessionLocal()
    try:
        user = _resolve_admin(request)
        service.delete_node(db, user, nid, get_request_context(request))
        return _redirect("/admin/content")
    except AppError as exc:
        return _redirect(f"/admin/content/{node_id}?error={exc.message}")
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------


def _question_form_ctx(
    db: Session, question: Question | None, error: str | None = None, organization_id=None
) -> dict:
    # D-132: the node picker listed platform nodes only, so a school admin's
    # form offered nothing they were allowed to post a question against --
    # D-120 then rejected every one of them with "Node not found".
    nodes = list_all_nodes(db, organization_id)
    by_id = {n.id: n for n in nodes}

    def _depth(n: ContentNode) -> int:
        depth = 0
        current = n
        while current.parent_id and current.parent_id in by_id and depth < 10:
            current = by_id[current.parent_id]
            depth += 1
        return depth

    node_options = [
        {"id": str(n.id), "title": n.title, "type": n.type, "depth": _depth(n)}
        for n in sorted(
            [n for n in nodes if n.type in ("topic", "subtopic", "category", "subcategory")],
            key=lambda n: (n.type, n.title),
        )
    ]
    answer_raw, options_text, tolerance_raw = "", "", ""
    if question is not None:
        options_text = "\n".join(o["text"] for o in (question.options or []))
        if question.type in ("mcq", "missing_number"):
            keys = question.answer.get("option_keys", [])
            answer_raw = keys[0] if keys else ""
        elif question.type in ("numeric", "calc_challenge"):
            answer_raw = str(question.answer.get("value", ""))
            tol = question.answer.get("tolerance", 0)
            tolerance_raw = "" if not tol else str(tol)
        elif question.type == "true_false":
            answer_raw = "true" if question.answer.get("value") else "false"
    return {
        "question": question,
        "node_options": node_options,
        "types": QUESTION_TYPES,
        "difficulties": DIFFICULTIES,
        "answer_raw": answer_raw,
        "options_text": options_text,
        "tolerance": tolerance_raw,
        "error": error,
    }


@router.get("/admin/questions", dependencies=content_dep)
def questions_home(
    request: Request,
    q: str | None = None,
    status: str | None = None,
    qtype: str | None = None,
    node: str | None = None,
    offset: int = 0,
):
    db = SessionLocal()
    try:
        stmt = select(Question).where(Question.deleted_at.is_(None))
        # D-121: this listed every school's questions to every admin. A
        # question statement+answer is the content a school pays for.
        org_id = getattr(request.state, "organization_id", None)
        if org_id is None:
            stmt = stmt.where(Question.organization_id.is_(None))
        else:
            stmt = stmt.where(
                or_(
                    Question.organization_id.is_(None),
                    Question.organization_id == org_id,
                )
            )
        if q:
            stmt = stmt.where(Question.statement.ilike(f"%{q}%"))
        if status in ("draft", "published", "archived"):
            stmt = stmt.where(Question.status == status)
        if qtype in QUESTION_TYPES:
            stmt = stmt.where(Question.type == qtype)
        if node:
            try:
                stmt = stmt.where(Question.node_id == uuid.UUID(node))
            except ValueError:
                pass
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar() or 0
        rows = (
            db.execute(stmt.order_by(Question.created_at.desc()).offset(max(offset, 0)).limit(50))
            .scalars()
            .all()
        )
        # D-132: same omission as the form -- the node filter listed platform
        # nodes only, hiding the school's own.
        node_map = {
            n.id: n for n in list_all_nodes(db, getattr(request.state, "organization_id", None))
        }
        return _page(
            request,
            "questions_list.html",
            {
                "rows": rows,
                "node_map": node_map,
                "q": q or "",
                "status": status or "",
                "qtype": qtype or "",
                "node": node or "",
                "types": QUESTION_TYPES,
                "offset": offset,
                "total": total,
            },
        )
    finally:
        db.close()


@router.get("/admin/questions/new", dependencies=content_dep)
def question_create_form(request: Request, node: str | None = None, error: str | None = None):
    db = SessionLocal()
    try:
        ctx = _question_form_ctx(
            db, None, error=error, organization_id=getattr(request.state, "organization_id", None)
        )
        ctx["preselected_node"] = node or ""
        return _page(request, "question_form.html", ctx)
    finally:
        db.close()


def _clean_image_url(raw: str) -> str | None:
    """https-only; the app renders this in an <img>, so no javascript: etc."""
    value = (raw or "").strip()
    if not value:
        return None
    if not value.startswith(("http://", "https://")):
        raise AppError(
            400, "validation_error", "Image URL must start with http:// or https://"
        )
    return value


def _form_question_args(
    node_id: str,
    qtype: str,
    statement: str,
    answer: str,
    options: str,
    tolerance: str,
    explanation: str,
    hint: str,
    difficulty: str,
    time_limit_seconds: str,
    marks: str,
    image_url: str = "",
) -> dict:
    try:
        nid = uuid.UUID(node_id)
    except ValueError:
        raise AppError(400, "invalid_node", "Select a valid node") from None

    def _int_or_none(raw: str) -> int | None:
        raw = (raw or "").strip()
        if not raw:
            return None
        try:
            value = int(float(raw))
        except ValueError:
            raise AppError(400, "validation_error", "Invalid number field") from None
        return value

    marks_value = _int_or_none(marks) or 1
    if marks_value < 1:
        raise AppError(400, "validation_error", "Marks must be >= 1")
    return {
        "node_id": nid,
        "qtype": (qtype or "").strip().lower(),
        "statement": statement,
        "answer_raw": answer,
        "options_raw": [o for o in (options or "").split("\n") if o.strip()],
        "tolerance_raw": tolerance,
        "explanation": explanation,
        "hint": hint,
        "difficulty": difficulty or None,
        "image_url": _clean_image_url(image_url),
        "time_limit_seconds": _int_or_none(time_limit_seconds),
        "marks": marks_value,
    }


@router.post("/admin/questions/new", dependencies=content_post_dep)
def question_create(
    request: Request,
    node_id: str = Form(...),
    qtype: str = Form(...),
    statement: str = Form(...),
    answer: str = Form(default=""),
    options: str = Form(default=""),
    tolerance: str = Form(default=""),
    explanation: str = Form(default=""),
    hint: str = Form(default=""),
    difficulty: str = Form(default=""),
    time_limit_seconds: str = Form(default=""),
    marks: str = Form(default="1"),
    image_url: str = Form(default=""),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        args = _form_question_args(
            node_id,
            qtype,
            statement,
            answer,
            options,
            tolerance,
            explanation,
            hint,
            difficulty,
            time_limit_seconds,
            marks,
            image_url,
        )
        question = service.create_question(db, admin, ctx=ctx, **args)
        return _redirect(f"/admin/questions/{question.id}")
    except AppError as exc:
        return _redirect(f"/admin/questions/new?error={exc.message}")
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Bulk import
# ---------------------------------------------------------------------------


@router.get("/admin/questions/import", dependencies=content_dep)
def import_form(
    request: Request,
    error: str | None = None,
    report: list | None = None,
    inserted: int | None = None,
):
    return _page(
        request,
        "question_import.html",
        {"error": error, "report": report, "inserted": inserted},
    )


_TEMPLATE_CSV = """node_path,type,statement,options,answer,explanation,hint,difficulty,time_limit_seconds,marks,image_url
algebra/linear-equations,mcq,Solve: 2x + 3 = 11,x = 4 | x = 5 | x = 6 | x = 7,x = 4,Subtract 3 then divide by 2.,Watch the sign when you move a term.,beginner,60,1,
algebra/linear-equations,numeric,What is 15% of 240?,,36,0.15 x 240.,,beginner,45,1,
geometry/triangles,mcq,How many degrees in a triangle?,180 | 360 | 90 | 270,180,Angles always sum to 180.,,beginner,30,1,https://cdn.example.com/triangle.png
"""


@router.get("/admin/questions/import/template", dependencies=content_dep)
def import_template():
    """One-click sample so an admin never has to guess the column names."""
    return Response(
        _TEMPLATE_CSV,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="questions-template.csv"'
        },
    )


@router.post("/admin/questions/import", dependencies=content_post_dep)
async def import_submit(
    request: Request,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    filename = (file.filename or "").lower()
    content = await file.read()
    if not content:
        return _page(
            request,
            "question_import.html",
            {"error": "Uploaded file is empty", "report": None, "inserted": None},
            status=400,
        )
    try:
        if filename.endswith(".csv"):
            rows = service.parse_csv_upload(content)
        elif filename.endswith(".xlsx") or filename.endswith(".xlsm"):
            rows = service.parse_xlsx_upload(content)
        else:
            raise AppError(
                400,
                "invalid_file",
                "Unsupported file type — upload .csv or .xlsx",
            )
        if not rows:
            raise AppError(400, "invalid_file", "No data rows found in file")
    except AppError as exc:
        return _page(
            request,
            "question_import.html",
            {"error": exc.message, "report": None, "inserted": None},
            status=400,
        )

    db = SessionLocal()
    try:
        result = service.import_questions(db, admin, rows, ctx)
    finally:
        db.close()

    if result["errors"]:
        return _page(
            request,
            "question_import.html",
            {
                "error": f"{len(result['errors'])} problem(s) found — nothing was imported",
                "report": result["errors"],
                "inserted": 0,
            },
            status=400,
        )
    return _page(
        request,
        "question_import.html",
        {"error": None, "report": None, "inserted": result["inserted"]},
    )


@router.get("/admin/questions/{question_id}", dependencies=content_dep)
def question_detail(
    request: Request, question_id: str, error: str | None = None, saved: str | None = None
):
    db = SessionLocal()
    try:
        try:
            qid = uuid.UUID(question_id)
        except ValueError:
            return _redirect("/admin/questions")
        question = get_question(db, qid, getattr(request.state, "organization_id", None))
        if question is None:
            return _redirect("/admin/questions")
        ctx = _question_form_ctx(
            db, question, organization_id=getattr(request.state, "organization_id", None)
        )
        node = get_node(db, question.node_id, getattr(request.state, "organization_id", None))
        ctx.update({"node": node, "error": error, "saved": saved})
        return _page(request, "question_form.html", ctx)
    finally:
        db.close()


@router.post("/admin/questions/{question_id}", dependencies=content_post_dep)
def question_update(
    request: Request,
    question_id: str,
    node_id: str = Form(...),
    qtype: str = Form(...),
    statement: str = Form(...),
    answer: str = Form(default=""),
    options: str = Form(default=""),
    tolerance: str = Form(default=""),
    explanation: str = Form(default=""),
    hint: str = Form(default=""),
    difficulty: str = Form(default=""),
    time_limit_seconds: str = Form(default=""),
    marks: str = Form(default="1"),
    image_url: str = Form(default=""),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        args = _form_question_args(
            node_id,
            qtype,
            statement,
            answer,
            options,
            tolerance,
            explanation,
            hint,
            difficulty,
            time_limit_seconds,
            marks,
            image_url,
        )
        service.update_question(db, admin, uuid.UUID(question_id), ctx=ctx, **args)
        return _redirect(f"/admin/questions/{question_id}?saved=updated")
    except AppError as exc:
        return _redirect(f"/admin/questions/{question_id}?error={exc.message}")
    finally:
        db.close()


@router.post("/admin/questions/{question_id}/delete", dependencies=content_post_dep)
def question_delete(request: Request, question_id: str):
    db = SessionLocal()
    try:
        user = _resolve_admin(request)
        service.delete_question(db, user, uuid.UUID(question_id), get_request_context(request))
        return _redirect("/admin/questions")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid question"
        return _redirect(f"/admin/questions/{question_id}?error={message}")
    finally:
        db.close()


def _question_status(request: Request, question_id: str, status: str):
    db = SessionLocal()
    try:
        user = _resolve_admin(request)
        service.set_question_status(
            db, user, uuid.UUID(question_id), status, get_request_context(request)
        )
        return _redirect(f"/admin/questions/{question_id}?saved={status}")
    except AppError as exc:
        return _redirect(f"/admin/questions/{question_id}?error={exc.message}")
    finally:
        db.close()


@router.post("/admin/questions/{question_id}/publish", dependencies=content_post_dep)
def question_publish(request: Request, question_id: str):
    return _question_status(request, question_id, "published")


@router.post("/admin/questions/{question_id}/unpublish", dependencies=content_post_dep)
def question_unpublish(request: Request, question_id: str):
    return _question_status(request, question_id, "draft")


@router.post("/admin/questions/{question_id}/duplicate", dependencies=content_post_dep)
def question_duplicate(request: Request, question_id: str):
    db = SessionLocal()
    try:
        user = _resolve_admin(request)
        copy = service.duplicate_question(
            db, user, uuid.UUID(question_id), get_request_context(request)
        )
        return _redirect(f"/admin/questions/{copy.id}")
    except AppError as exc:
        return _redirect(f"/admin/questions/{question_id}?error={exc.message}")
    finally:
        db.close()
