"""Content business logic — tree rules, publishing/versioning, questions,
bulk import. Route handlers stay thin."""

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.ids import uuid7
from app.db.models.content import (
    ContentNode,
    ContentNodeVersion,
    Question,
    QuestionVersion,
)
from app.db.models.user import User
from app.modules.audit.service import write_audit
from app.modules.content.repositories import (
    children_of,
    get_node,
    get_node_by_slug,
    get_question,
    questions_in_node,
)
from app.modules.content.validators import (
    NEXT_NODE_TYPE,
    NODE_TYPES,
    slugify,
    validate_import_row,
    validate_question,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _snapshot(obj) -> dict:
    return json.loads(json.dumps(obj, default=str))


# ---------------------------------------------------------------------------
# Tree CRUD
# ---------------------------------------------------------------------------


def build_tree(nodes: list[ContentNode]) -> list[dict]:
    """Nested dict tree from a flat node list (roots first)."""
    by_id = {
        n.id: {
            "id": n.id,
            "type": n.type,
            "slug": n.slug,
            "title": n.title,
            "description": n.description,
            "difficulty": n.difficulty,
            "estimated_minutes": n.estimated_minutes,
            "display_order": n.display_order,
            "status": n.status,
            "content_version": n.content_version,
            "children": [],
        }
        for n in nodes
    }
    roots: list[dict] = []
    for n in nodes:
        node = by_id[n.id]
        if n.parent_id and n.parent_id in by_id:
            by_id[n.parent_id]["children"].append(node)
        else:
            roots.append(node)
    roots.sort(key=lambda x: (x["display_order"], x["title"]))
    return roots


def create_node(
    db: Session,
    admin: User,
    *,
    parent_id: uuid.UUID | None,
    node_type: str,
    title: str,
    slug: str | None,
    description: str | None,
    difficulty: str | None,
    estimated_minutes: int | None,
    display_order: int,
    ctx,
) -> ContentNode:
    if node_type not in NODE_TYPES:
        raise AppError(400, "invalid_type", "Invalid node type")
    parent = None
    if parent_id:
        # D-120: the parent decides the child's owner, so it must be a node
        # this caller may write to -- not merely one it can see.
        parent = get_node(db, parent_id, writable_by=getattr(ctx, "organization_id", None))
        if parent is None:
            raise AppError(404, "not_found", "Parent node not found")
        expected = NEXT_NODE_TYPE.get(parent.type)
        if expected is None or node_type != expected:
            raise AppError(
                400,
                "invalid_hierarchy",
                f"A {parent.type} can only have a child of type "
                f"{expected or 'none'} (subtopics are leaves)",
            )
    elif node_type != "category":
        raise AppError(400, "invalid_hierarchy", "Root nodes must be categories")

    # D-120: a node inherits its owner from its parent; a root created by a
    # tenant belongs to that tenant. Before this the column was left at its
    # default (NULL), so a school's own content was stored as platform-wide.
    owner_org = (
        parent.organization_id if parent is not None else getattr(ctx, "organization_id", None)
    )

    final_slug = slugify(slug or title)
    if not final_slug:
        raise AppError(400, "invalid_slug", "Slug is required")
    # D-122: sibling uniqueness is per owner. A school's `algebra` must not
    # collide with the platform's, and must not be able to *find* the platform's
    # and conclude the name is taken.
    if get_node_by_slug(db, parent_id, final_slug, writable_by=owner_org):
        raise AppError(409, "slug_exists", f"A sibling with slug '{final_slug}' already exists")

    node = ContentNode(
        id=uuid7(),
        parent_id=parent_id,
        organization_id=owner_org,
        type=node_type,
        slug=final_slug,
        title=title.strip(),
        description=(description or "").strip() or None,
        difficulty=difficulty or None,
        estimated_minutes=estimated_minutes,
        display_order=display_order,
        created_by=admin.id,
        updated_by=admin.id,
    )
    db.add(node)
    db.commit()
    write_audit(
        action="content.node_created",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="content_node",
        entity_id=str(node.id),
        after={"title": node.title, "type": node.type, "slug": node.slug},
    )
    return node


def update_node(
    db: Session,
    admin: User,
    node_id: uuid.UUID,
    *,
    title: str,
    slug: str | None,
    description: str | None,
    difficulty: str | None,
    estimated_minutes: int | None,
    display_order: int,
    ctx,
) -> ContentNode:
    # Ownership, not visibility (D-120): a tenant admin may see platform
    # content but must not edit/publish/delete it. Tenant admins write their
    # own rows; platform staff (no tenant) write the platform tree.
    node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    final_slug = slugify(slug or title)
    if not final_slug:
        raise AppError(400, "invalid_slug", "Slug is required")
    existing = get_node_by_slug(db, node.parent_id, final_slug, writable_by=node.organization_id)
    if existing is not None and existing.id != node.id:
        raise AppError(409, "slug_exists", f"A sibling with slug '{final_slug}' already exists")
    node.title = title.strip()
    node.slug = final_slug
    node.description = (description or "").strip() or None
    node.difficulty = difficulty or None
    node.estimated_minutes = estimated_minutes
    node.display_order = display_order
    node.updated_by = admin.id
    if node.status == "published":
        # Live content changed → bump version + snapshot (spec §5 content versioning)
        node.content_version += 1
        db.add(
            ContentNodeVersion(
                node_id=node.id,
                content_version=node.content_version,
                snapshot=_snapshot(_node_dict(node)),
                changed_by=admin.id,
            )
        )
    db.commit()
    write_audit(
        action="content.node_updated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="content_node",
        entity_id=str(node.id),
        after={"title": node.title, "content_version": node.content_version},
    )
    return node


def _node_dict(node: ContentNode) -> dict:
    return {
        "id": str(node.id),
        "parent_id": str(node.parent_id) if node.parent_id else None,
        "type": node.type,
        "slug": node.slug,
        "title": node.title,
        "description": node.description,
        "content": node.content,
        "difficulty": node.difficulty,
        "estimated_minutes": node.estimated_minutes,
        "display_order": node.display_order,
        "status": node.status,
        "language": node.language,
        "content_version": node.content_version,
        "organization_id": str(node.organization_id) if node.organization_id else None,
    }


def set_node_status(db: Session, admin: User, node_id: uuid.UUID, status: str, ctx) -> ContentNode:
    if status not in ("draft", "published"):
        raise AppError(400, "invalid_status", "Status must be draft or published")
    # Ownership, not visibility (D-120): a tenant admin may see platform
    # content but must not edit/publish/delete it. Tenant admins write their
    # own rows; platform staff (no tenant) write the platform tree.
    node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    if status == "published":
        # publishing requires a title+slug (already validated) — snapshot v1 once
        exists = db.execute(
            select(ContentNodeVersion).where(
                ContentNodeVersion.node_id == node.id,
                ContentNodeVersion.content_version == node.content_version,
            )
        ).first()
        if exists is None:
            db.add(
                ContentNodeVersion(
                    node_id=node.id,
                    content_version=node.content_version,
                    snapshot=_snapshot(_node_dict(node)),
                    changed_by=admin.id,
                )
            )
    node.status = status
    node.updated_by = admin.id
    db.commit()
    write_audit(
        action=f"content.node_{status}",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="content_node",
        entity_id=str(node.id),
        after={"status": status, "content_version": node.content_version},
    )
    return node


def delete_node(db: Session, admin: User, node_id: uuid.UUID, ctx) -> None:
    # Ownership, not visibility (D-120): a tenant admin may see platform
    # content but must not edit/publish/delete it. Tenant admins write their
    # own rows; platform staff (no tenant) write the platform tree.
    node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    if children_of(db, node.id):
        raise AppError(
            409,
            "has_children",
            "Cannot delete: this node has child nodes. Delete or move them first.",
        )
    if questions_in_node(db, node.id):
        raise AppError(
            409,
            "has_questions",
            "Cannot delete: this node still contains questions.",
        )
    db.delete(node)  # hard delete — leaf with no content only
    db.commit()
    write_audit(
        action="content.node_deleted",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="content_node",
        entity_id=str(node_id),
        before={"title": node.title, "slug": node.slug},
    )


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------


def _question_dict(q: Question) -> dict:
    return {
        "id": str(q.id),
        "node_id": str(q.node_id),
        "type": q.type,
        "statement": q.statement,
        "answer": q.answer,
        "options": q.options,
        "explanation": q.explanation,
        "hint": q.hint,
        "difficulty": q.difficulty,
        "time_limit_seconds": q.time_limit_seconds,
        "marks": q.marks,
        "scoring": q.scoring,
        "status": q.status,
        "language": q.language,
        "content_version": q.content_version,
    }


def create_question(
    db: Session,
    admin: User,
    *,
    node_id: uuid.UUID,
    qtype: str,
    statement: str,
    answer_raw: str,
    options_raw: list[str] | None,
    tolerance_raw: str | None,
    explanation: str | None,
    hint: str | None,
    difficulty: str | None,
    time_limit_seconds: int | None,
    marks: int,
    image_url: str | None = None,
    source: str = "manual",
    ctx=None,
) -> Question:
    # Ownership, not visibility (D-120): a tenant admin may see platform
    # content but must not edit/publish/delete it. Tenant admins write their
    # own rows; platform staff (no tenant) write the platform tree.
    node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    result = validate_question(
        qtype=qtype,
        statement=statement,
        answer_raw=answer_raw,
        options_raw=options_raw,
        tolerance_raw=tolerance_raw,
    )
    if not result.ok:
        raise AppError(400, "validation_error", "Question is invalid", details=result.errors)
    # D-121: the question inherits its owner from the node it lives in. Before
    # this no owner was set at all, so a school's question became platform
    # content: visible to, and writable by, every other school.
    question = Question(
        id=uuid7(),
        node_id=node.id,
        organization_id=node.organization_id,
        type=qtype,
        statement=statement.strip(),
        answer=result.answer,
        options=result.options,
        explanation=(explanation or "").strip() or None,
        hint=(hint or "").strip() or None,
        image_url=(image_url or "").strip() or None,
        difficulty=difficulty or None,
        time_limit_seconds=time_limit_seconds,
        marks=marks,
        source=source,
        created_by=admin.id,
        updated_by=admin.id,
    )
    db.add(question)
    db.commit()
    if ctx is not None:
        write_audit(
            action="content.question_created",
            actor_user_id=str(admin.id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
            entity_type="question",
            entity_id=str(question.id),
            after={"type": qtype, "node_id": str(node.id)},
        )
    return question


def update_question(
    db: Session,
    admin: User,
    question_id: uuid.UUID,
    *,
    node_id: uuid.UUID,
    qtype: str,
    statement: str,
    answer_raw: str,
    options_raw: list[str] | None,
    tolerance_raw: str | None,
    explanation: str | None,
    hint: str | None,
    difficulty: str | None,
    time_limit_seconds: int | None,
    marks: int,
    image_url: str | None = None,
    ctx,
) -> Question:
    question = get_question(db, question_id, writable_by=getattr(ctx, "organization_id", None))
    if question is None:
        raise AppError(404, "not_found", "Question not found")
    # Ownership, not visibility (D-120): a tenant admin may see platform
    # content but must not edit/publish/delete it. Tenant admins write their
    # own rows; platform staff (no tenant) write the platform tree.
    node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    result = validate_question(
        qtype=qtype,
        statement=statement,
        answer_raw=answer_raw,
        options_raw=options_raw,
        tolerance_raw=tolerance_raw,
    )
    if not result.ok:
        raise AppError(400, "validation_error", "Question is invalid", details=result.errors)

    question.node_id = node.id
    question.type = qtype
    question.statement = statement.strip()
    question.answer = result.answer
    question.options = result.options
    question.explanation = (explanation or "").strip() or None
    question.hint = (hint or "").strip() or None
    question.image_url = (image_url or "").strip() or None
    question.difficulty = difficulty or None
    question.time_limit_seconds = time_limit_seconds
    question.marks = marks
    question.updated_by = admin.id
    if question.status == "published":
        question.content_version += 1
        db.add(
            QuestionVersion(
                question_id=question.id,
                content_version=question.content_version,
                snapshot=_snapshot(_question_dict(question)),
                changed_by=admin.id,
            )
        )
    db.commit()
    write_audit(
        action="content.question_updated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="question",
        entity_id=str(question.id),
        after={"content_version": question.content_version},
    )
    return question


def set_question_status(
    db: Session, admin: User, question_id: uuid.UUID, status: str, ctx
) -> Question:
    if status not in ("draft", "published"):
        raise AppError(400, "invalid_status", "Status must be draft or published")
    question = get_question(db, question_id, writable_by=getattr(ctx, "organization_id", None))
    if question is None:
        raise AppError(404, "not_found", "Question not found")
    if status == "published":
        exists = db.execute(
            select(QuestionVersion).where(
                QuestionVersion.question_id == question.id,
                QuestionVersion.content_version == question.content_version,
            )
        ).first()
        if exists is None:
            db.add(
                QuestionVersion(
                    question_id=question.id,
                    content_version=question.content_version,
                    snapshot=_snapshot(_question_dict(question)),
                    changed_by=admin.id,
                )
            )
    question.status = status
    question.updated_by = admin.id
    db.commit()
    write_audit(
        action=f"content.question_{status}",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="question",
        entity_id=str(question.id),
        after={"status": status},
    )
    return question


def delete_question(db: Session, admin: User, question_id: uuid.UUID, ctx) -> None:
    question = get_question(db, question_id, writable_by=getattr(ctx, "organization_id", None))
    if question is None:
        raise AppError(404, "not_found", "Question not found")
    statement = question.statement
    node_id = question.node_id
    db.delete(question)  # hard delete (soft-delete column kept for future use)
    db.commit()
    write_audit(
        action="content.question_deleted",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="question",
        entity_id=str(question_id),
        before={"statement": statement, "node_id": str(node_id)},
    )


def duplicate_question(db: Session, admin: User, question_id: uuid.UUID, ctx) -> Question:
    question = get_question(db, question_id, writable_by=getattr(ctx, "organization_id", None))
    if question is None:
        raise AppError(404, "not_found", "Question not found")
    copy = Question(
        id=uuid7(),
        node_id=question.node_id,
        # D-131: the copy must inherit the source's owner, not the NULL default.
        # A duplicate of a school's question was being minted as platform
        # content -- visible to every school and writable by whoever can write
        # platform rows. `duplicate_question` already refuses to copy a row the
        # caller cannot write, so the source's owner is the right owner.
        organization_id=question.organization_id,
        type=question.type,
        statement=question.statement,
        answer=question.answer,
        options=question.options,
        explanation=question.explanation,
        hint=question.hint,
        difficulty=question.difficulty,
        time_limit_seconds=question.time_limit_seconds,
        marks=question.marks,
        scoring=question.scoring,
        language=question.language,
        source=question.source,
        created_by=admin.id,
        updated_by=admin.id,
    )
    db.add(copy)
    db.commit()
    write_audit(
        action="content.question_duplicated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="question",
        entity_id=str(copy.id),
        before={"source_question": str(question.id)},
    )
    return copy


# ---------------------------------------------------------------------------
# Bulk import (CSV / XLSX) — all-or-nothing with a row-level error report
# ---------------------------------------------------------------------------

IMPORT_COLUMNS = [
    "node_path",
    "type",
    "statement",
    "answer",
    "options",
    "explanation",
    "hint",
    "difficulty",
    "time_limit_seconds",
    "marks",
    "tolerance",
]


def _resolve_node_path(
    db: Session, path: str, organization_id: uuid.UUID | None = None
) -> ContentNode | None:
    """Resolve a typed `A > B > C` path to the node it ends at (D-122).

    `organization_id` is the importing tenant, or None for platform staff. Each
    segment must resolve to a node that tenant may **write**, not merely see:
    a path is just words a teacher types, so naming another school's topic was
    enough to have rows written into it. See `get_node(writable_by=...)`.
    """
    segments = [s.strip() for s in path.replace(">", "/").split("/") if s.strip()]
    if not segments:
        return None
    parent_id: uuid.UUID | None = None
    node: ContentNode | None = None
    for segment in segments:
        node = get_node_by_slug(db, parent_id, slugify(segment), writable_by=organization_id)
        if node is None:
            return None
        parent_id = node.id
    return node


def import_questions(
    db: Session,
    admin: User,
    rows: list[dict],
    ctx,
) -> dict:
    """Validate every row first; insert ONLY if all rows are valid."""
    validated: list[dict] = []
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()

    for index, row in enumerate(rows, start=2):  # header is row 1
        payload, row_errors = validate_import_row(row, index)
        errors.extend(row_errors)
        if payload is None:
            continue
        node = _resolve_node_path(db, payload["node_path"], getattr(ctx, "organization_id", None))
        if node is None:
            errors.append(
                f"row {index}: node_path '{payload['node_path']}' not found "
                "(create the category/topic tree first)"
            )
            continue
        key = (str(node.id), payload["statement"])
        if key in seen:
            errors.append(f"row {index}: duplicate statement within this import")
            continue
        seen.add(key)
        payload["node_id"] = node.id
        payload["organization_id"] = node.organization_id
        validated.append(payload)

    if errors:
        return {"inserted": 0, "errors": errors, "total": len(rows)}

    for payload in validated:
        db.add(
            Question(
                id=uuid7(),
                node_id=payload["node_id"],
                # D-122: inherit the owner from the node, like create_question
                # does (D-121). This path built its own rows and skipped it, so
                # imported questions were published as platform content.
                organization_id=payload["organization_id"],
                type=payload["type"],
                statement=payload["statement"],
                answer=payload["answer"],
                options=payload["options"],
                explanation=payload["explanation"],
                hint=payload["hint"],
                image_url=payload.get("image_url"),
                difficulty=payload["difficulty"],
                time_limit_seconds=payload["time_limit_seconds"],
                marks=payload["marks"],
                source="import",
                created_by=admin.id,
                updated_by=admin.id,
            )
        )
    db.commit()
    write_audit(
        action="content.import_completed",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="question",
        after={"inserted": len(validated), "rows": len(rows)},
    )
    return {"inserted": len(validated), "errors": [], "total": len(rows)}


def parse_csv_upload(content: bytes) -> list[dict]:
    import csv
    import io

    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise AppError(400, "invalid_file", "CSV has no header row")
    missing = [
        c
        for c in ("node_path", "type", "statement", "answer")
        if c not in [f.strip() for f in reader.fieldnames]
    ]
    if missing:
        raise AppError(
            400,
            "invalid_file",
            f"CSV missing required columns: {', '.join(missing)}",
        )
    rows: list[dict] = []
    for row in reader:
        if None in row:
            raise AppError(
                400,
                "invalid_file",
                f"CSV row {reader.line_num} has more fields than the header",
            )
        rows.append({(k or "").strip(): (v or "") for k, v in row.items()})
    return rows


def parse_xlsx_upload(content: bytes) -> list[dict]:
    import io

    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise AppError(400, "invalid_file", "Cannot read the Excel file") from None
    try:
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            header = next(rows_iter)
        except StopIteration:
            raise AppError(400, "invalid_file", "Excel file is empty") from None
        fieldnames = [str(h).strip() if h is not None else "" for h in header]
        if not all(c in fieldnames for c in ("node_path", "type", "statement", "answer")):
            raise AppError(
                400,
                "invalid_file",
                "Excel missing required columns: node_path, type, statement, answer",
            )
        result = []
        for row in rows_iter:
            values = list(row) + [None] * (len(fieldnames) - len(row))
            record = {
                fieldnames[i]: ("" if values[i] is None else str(values[i]))
                for i in range(len(fieldnames))
                if fieldnames[i]
            }
            if any(v.strip() for v in record.values()):
                result.append(record)
        return result
    finally:
        wb.close()
