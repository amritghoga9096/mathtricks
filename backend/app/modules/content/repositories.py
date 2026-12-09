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
    writable_by: uuid.UUID | None = None,
) -> ContentNode | None:
    """Node by id, scoped to what [organization_id] may **see** (Phase 18).

    Before this, the admin pages fetched by raw uuid with no tenant check, so
    a tenant admin holding any node id could open, edit, unpublish or delete
    another school's node. `platform_only=True` is for callers that must act
    on platform content explicitly (admin tree browsing).

    Phase 25 (D-120): visibility and ownership are not the same question, and
    this function was only ever asked the first one. A tenant legitimately
    *sees* platform content — it is the shared curriculum — but seeing it is
    not permission to edit or delete it. Passing `writable_by` asks the second
    question instead: the row must belong to that org, and **platform rows are
    excluded** (a tenant admin owns nothing platform-wide).

        get_node(db, id, org)                 -> org may read it
        get_node(db, id, writable_by=org)     -> org may write it
        get_node(db, id, platform_only=True)  -> platform staff may write it

    Those two write forms are the whole of the writable set, and they do not
    overlap: a tenant writes its own rows, platform staff write platform rows,
    and neither can reach the other's.
    """
    stmt = select(ContentNode).where(ContentNode.id == node_id, ContentNode.deleted_at.is_(None))
    if writable_by is not None:
        stmt = stmt.where(ContentNode.organization_id == writable_by)
    elif platform_only:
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
    db: Session,
    parent_id: uuid.UUID | None,
    slug: str,
    *,
    writable_by: uuid.UUID | None = None,
) -> ContentNode | None:
    """Sibling lookup by slug, scoped to one tenant's writable set (D-122).

    Slug uniqueness is per (parent, owner) in practice: two schools may each
    have `algebra` under the platform root, and platform staff create under the
    platform tree. Before this the lookup ignored the owner entirely, so a
    caller that meant "my sibling with this slug" matched whichever row came
    back first -- possibly another school's -- and then treated it as its own.

    `writable_by=None` means the platform tree, which is what platform staff mean
    and what every unscoped caller was accidentally getting. The parameter is
    called `writable_by` and not `organization_id` because it is only ever used
    to decide *permission*, never to widen a read — and a name that says so is
    the difference between a call site that is reviewed and one that is not.
    """
    stmt = select(ContentNode).where(ContentNode.slug == slug, ContentNode.deleted_at.is_(None))
    if writable_by is None:
        stmt = stmt.where(ContentNode.organization_id.is_(None))
    else:
        stmt = stmt.where(ContentNode.organization_id == writable_by)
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
    stmt = (
        select(ContentNode)
        .where(
            ContentNode.parent_id == parent_id,
            ContentNode.deleted_at.is_(None),
        )
        .order_by(ContentNode.display_order, ContentNode.title)
    )
    return list(db.execute(stmt).scalars().all())


def questions_in_node(db: Session, node_id: uuid.UUID, status: str | None = None) -> list[Question]:
    stmt = select(Question).where(Question.node_id == node_id, Question.deleted_at.is_(None))
    if status:
        stmt = stmt.where(Question.status == status)
    return list(db.execute(stmt).scalars().all())


def get_question(
    db: Session,
    question_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    *,
    writable_by: uuid.UUID | None = None,
) -> Question | None:
    """Question by id, scoped to platform content or [organization_id] (D-080).

    Same hole as `get_node`: the admin question pages fetched by raw uuid, so
    any tenant admin could read another school's question statement.

    Phase 25 (D-121): and the same follow-on hole. Reads and writes must ask
    different questions — a tenant may *see* platform questions (they are part
    of the shared curriculum) but may not edit, publish or delete them.
    `writable_by` is the same explicit write predicate as on `get_node`.
    """
    stmt = select(Question).where(Question.id == question_id, Question.deleted_at.is_(None))
    if writable_by is not None:
        stmt = stmt.where(Question.organization_id == writable_by)
    elif organization_id is None:
        stmt = stmt.where(Question.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                Question.organization_id.is_(None),
                Question.organization_id == organization_id,
            )
        )
    return db.execute(stmt).scalar_one_or_none()
