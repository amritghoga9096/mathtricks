"""App-facing content API — published content the caller may see (auth required).

Phase 17 (D-068): a student sees platform content (organization_id IS NULL)
plus their own tenant's content — never another school's.

Answer payloads ARE included: offline practice must verify answers locally
(OFFLINE_SYNC_DESIGN). Access requires authentication; download packaging
and content_version manifests arrive in Phase 9.
"""

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.models.content import ContentNode, Question
from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user

router = APIRouter(prefix="/api/v1/math", tags=["math"])


def _question_visible_to(org_id: uuid.UUID | None):
    """SQL predicate for Question: platform content, plus this tenant's."""
    if org_id is None:
        return Question.organization_id.is_(None)
    return or_(
        Question.organization_id.is_(None),
        Question.organization_id == org_id,
    )


def _visible_to(org_id: uuid.UUID | None):
    """SQL predicate: platform content, plus this tenant's when there is one.

    A request with no tenant keeps the old (platform-only) behaviour, which
    is the narrower half — the leak was the *other* direction (D-068).
    """
    if org_id is None:
        return ContentNode.organization_id.is_(None)
    return or_(
        ContentNode.organization_id.is_(None),
        ContentNode.organization_id == org_id,
    )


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
        "image_url": q.image_url,
        "difficulty": q.difficulty,
        "time_limit_seconds": q.time_limit_seconds,
        "marks": q.marks,
        "content_version": q.content_version,
        "language": q.language,
    }


@router.get("/tree")
def content_tree(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    """Published category tree visible to this user, one level of children."""
    org_id = getattr(request.state, "organization_id", None)
    roots = list(
        db.execute(
            select(ContentNode)
            .where(
                ContentNode.parent_id.is_(None),
                ContentNode.status == "published",
                ContentNode.deleted_at.is_(None),
                _visible_to(org_id),
            )
            .order_by(ContentNode.display_order, ContentNode.title)
        )
        .scalars()
        .all()
    )
    child_ids = [r.id for r in roots]
    children_by_parent: dict = {rid: [] for rid in child_ids}
    if child_ids:
        direct_children = list(
            db.execute(
                select(ContentNode).where(
                    ContentNode.parent_id.in_(child_ids),
                    ContentNode.status == "published",
                    ContentNode.deleted_at.is_(None),
                    _visible_to(org_id),
                )
            )
            .scalars()
            .all()
        )
        for c in direct_children:
            children_by_parent.setdefault(c.parent_id, []).append(c)

    # D-174 quiz hub: one aggregate pass gives every root card its
    # "N questions" figure — published questions across the root's whole
    # subtree, scoped exactly like the visible content itself.
    all_nodes = db.execute(
        select(ContentNode.id, ContentNode.parent_id)
        .where(
            ContentNode.status == "published",
            ContentNode.deleted_at.is_(None),
            _visible_to(org_id),
        )
    ).all()
    kids_map: dict = {}
    id_set = set()
    for node_id, parent_id in all_nodes:
        id_set.add(node_id)
        kids_map.setdefault(parent_id, []).append(node_id)
    counts: dict = {}
    if id_set:
        for q_node, q_total in db.execute(
            select(Question.node_id, func.count())
            .where(
                Question.status == "published",
                Question.deleted_at.is_(None),
                _question_visible_to(org_id),
                Question.node_id.in_(id_set),
            )
            .group_by(Question.node_id)
        ):
            counts[q_node] = q_total

    def _subtree(root_id) -> set:
        seen: set = set()
        stack = [root_id]
        while stack:
            for child in kids_map.get(stack.pop(), ()):
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
        return seen

    def _root_total(root_id) -> int:
        return counts.get(root_id, 0) + sum(
            counts.get(nid, 0) for nid in _subtree(root_id)
        )

    return [
        {
            **_node_payload(r, children_by_parent.get(r.id, [])),
            "question_count": _root_total(r.id),
        }
        for r in roots
    ]


@router.get("/nodes/{node_id}")
def node_detail(
    node_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    try:
        nid = uuid.UUID(node_id)
    except ValueError:
        raise AppError(404, "not_found", "Node not found") from None
    org_id = getattr(request.state, "organization_id", None)
    # Another tenant's node is indistinguishable from a missing one — a 403
    # would confirm the id exists (D-068 disclosure rule).
    node = db.execute(
        select(ContentNode).where(
            ContentNode.id == nid,
            ContentNode.status == "published",
            ContentNode.deleted_at.is_(None),
            _visible_to(org_id),
        )
    ).scalar_one_or_none()
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    children = list(
        db.execute(
            select(ContentNode).where(
                ContentNode.parent_id == nid,
                ContentNode.status == "published",
                ContentNode.deleted_at.is_(None),
                _visible_to(org_id),
            )
        )
        .scalars()
        .all()
    )
    return _node_payload(node, children)


@router.get("/nodes/{node_id}/questions")
def node_questions(
    node_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    try:
        nid = uuid.UUID(node_id)
    except ValueError:
        raise AppError(404, "not_found", "Node not found") from None
    org_id = getattr(request.state, "organization_id", None)
    node = db.execute(
        select(ContentNode).where(
            ContentNode.id == nid,
            ContentNode.status == "published",
            ContentNode.deleted_at.is_(None),
            _visible_to(org_id),
        )
    ).scalar_one_or_none()
    if node is None:
        raise AppError(404, "not_found", "Node not found")
    # D-134: the node was scoped above, the questions in it were not. A public
    # platform node is the normal case -- the seeded curriculum -- so every
    # school's private questions inside it (with `answer`, the key) were
    # readable by every other school. Same read predicate as `_visible_to`.
    questions = list(
        db.execute(
            select(Question)
            .where(
                Question.node_id == nid,
                Question.status == "published",
                Question.deleted_at.is_(None),
                _question_visible_to(org_id),
            )
            .order_by(Question.created_at)
        )
        .scalars()
        .all()
    )
    return [_question_payload(q) for q in questions]
