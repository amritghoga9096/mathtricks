"""Content data access."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models.content import ContentNode, Question


def get_node(
    db: Session,
    node_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    *,
    platform_only: bool = False,
) -> ContentNode | None:
    """Node by id, scoped to what [organization_id] may see (Phase 18).

    Before this, the admin pages fetched by raw uuid with no tenant check, so
    a tenant admin holding any node id could open, edit, unpublish or delete
    another school's node. `platform_only=True` is for callers that must act
    on platform content explicitly (admin tree browsing).
    """
    stmt = select(ContentNode).where(
        ContentNode.id == node_id, ContentNode.deleted_at.is_(None)
    )
    if platform_only:
        stmt = stmt.where(ContentNode.organization_id.is_(None))
    elif organization_id is None:
        stmt = stmt.where(ContentNode.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                ContentNode.organization_id.is_(None),
                ContentNode.organization_id == organization_id,
            )
        )
    return db.execute(stmt).scalar_one_or_none()


def get_node_by_slug(
    db: Session, parent_id: uuid.UUID | None, slug: str
) -> ContentNode | None:
    stmt = select(ContentNode).where(
        ContentNode.slug == slug, ContentNode.deleted_at.is_(None)
    )
    if parent_id is None:
        stmt = stmt.where(ContentNode.parent_id.is_(None))
    else:
        stmt = stmt.where(ContentNode.parent_id == parent_id)
    return db.execute(stmt).scalar_one_or_none()


def list_all_nodes(db: Session, organization_id: uuid.UUID | None = None) -> list[ContentNode]:
    stmt = select(ContentNode).where(ContentNode.deleted_at.is_(None))
    if organization_id is None:
        stmt = stmt.where(ContentNode.organization_id.is_(None))
    else:
        stmt = stmt.where(ContentNode.organization_id == organization_id)
    return list(db.execute(stmt).scalars().all())


def children_of(db: Session, parent_id: uuid.UUID | None) -> list[ContentNode]:
    stmt = select(ContentNode).where(
        ContentNode.parent_id == parent_id,
        ContentNode.deleted_at.is_(None),
    ).order_by(ContentNode.display_order, ContentNode.title)
    return list(db.execute(stmt).scalars().all())


def questions_in_node(
    db: Session, node_id: uuid.UUID, status: str | None = None
) -> list[Question]:
    stmt = select(Question).where(
        Question.node_id == node_id, Question.deleted_at.is_(None)
    )
    if status:
        stmt = stmt.where(Question.status == status)
    return list(db.execute(stmt).scalars().all())


def get_question(
    db: Session, question_id: uuid.UUID, organization_id: uuid.UUID | None = None
) -> Question | None:
    """Question by id, scoped to platform content or [organization_id] (D-080).

    Same hole as `get_node`: the admin question pages fetched by raw uuid, so
    any tenant admin could read another school's question statement.
    """
    stmt = select(Question).where(
        Question.id == question_id, Question.deleted_at.is_(None)
    )
    if organization_id is None:
        stmt = stmt.where(Question.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                Question.organization_id.is_(None),
                Question.organization_id == organization_id,
            )
        )
    return db.execute(stmt).scalar_one_or_none()
