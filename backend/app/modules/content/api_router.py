"""App-facing content API — published platform content only (auth required).

Answer payloads ARE included: offline practice must verify answers locally
(OFFLINE_SYNC_DESIGN). Access requires authentication; download packaging
and content_version manifests arrive in Phase 9.
"""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.models.content import ContentNode, Question
from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user

router = APIRouter(prefix="/api/v1/math", tags=["math"])


def _node_payload(node: ContentNode, children: list[ContentNode]) -> dict:
    return {
        "id": str(node.id),
        "parent_id": str(node.parent_id) if node.parent_id else None,
        "type": node.type,
        "slug": node.slug,
        "title": node.title,
        "description": node.description,
        "difficulty": node.difficulty,
        "estimated_minutes": node.estimated_minutes,
        "display_order": node.display_order,
        "content_version": node.content_version,
        "children": [
            {
                "id": str(c.id),
                "type": c.type,
                "slug": c.slug,
                "title": c.title,
                "difficulty": c.difficulty,
                "display_order": c.display_order,
                "content_version": c.content_version,
            }
            for c in sorted(children, key=lambda x: (x.display_order, x.title))
        ],
    }


def _question_payload(q: Question) -> dict:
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
        "content_version": q.content_version,
        "language": q.language,
    }


@router.get("/tree")
def content_tree(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    """Published category tree (platform content) with one level of children."""
    roots = list(
        db.execute(
            select(ContentNode)
            .where(
                ContentNode.parent_id.is_(None),
                ContentNode.status == "published",
                ContentNode.deleted_at.is_(None),
                ContentNode.organization_id.is_(None),
            )
            .order_by(ContentNode.display_order, ContentNode.title)
        ).scalars().all()
    )
    child_ids = [r.id for r in roots]
    children_by_parent: dict = {rid: [] for rid in child_ids}
    if child_ids:
        direct_children = list(
            db.execute(
                select(ContentNode)
                .where(
                    ContentNode.parent_id.in_(child_ids),
                    ContentNode.status == "published",
                    ContentNode.deleted_at.is_(None),
                )
            ).scalars().all()
        )
        for c in direct_children:
            children_by_parent.setdefault(c.parent_id, []).append(c)
    return [_node_payload(r, children_by_parent.get(r.id, [])) for r in roots]


@router.get("/nodes/{node_id}")
def node_detail(
    node_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    try:
        nid = uuid.UUID(node_id)
    except ValueError:
        raise AppError(404, "not_found", "Node not found") from None
    node = db.execute(
        select(ContentNode).where(
            ContentNode.id == nid,
            ContentNode.status == "published",
            ContentNode.deleted_at.is_(None),
        )
    ).scalar_one_or_none()
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    children = list(
        db.execute(
            select(ContentNode)
            .where(
                ContentNode.parent_id == nid,
                ContentNode.status == "published",
                ContentNode.deleted_at.is_(None),
            )
        ).scalars().all()
    )
    return _node_payload(node, children)


@router.get("/nodes/{node_id}/questions")
def node_questions(
    node_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    try:
        nid = uuid.UUID(node_id)
    except ValueError:
        raise AppError(404, "not_found", "Node not found") from None
    node = db.execute(
        select(ContentNode).where(
            ContentNode.id == nid,
            ContentNode.status == "published",
            ContentNode.deleted_at.is_(None),
        )
    ).scalar_one_or_none()
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    questions = list(
        db.execute(
            select(Question)
            .where(
                Question.node_id == nid,
                Question.status == "published",
                Question.deleted_at.is_(None),
            )
            .order_by(Question.created_at)
        ).scalars().all()
    )
    return [_question_payload(q) for q in questions]
