"""Progress data access — levels, prerequisites, sessions, attempts."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models.content import ContentNode, Question
from app.db.models.progress import (
    Attempt,
    Level,
    LevelPrerequisite,
    PracticeSession,
    UserLevelProgress,
)


def get_level(
    db: Session,
    level_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    *,
    writable_by: uuid.UUID | None = None,
) -> Level | None:
    """Level by id, scoped to platform content or [organization_id] (D-080).

    Phase 30 (D-128): `writable_by` is the write predicate, same as `get_node`.
    The positional `organization_id` answers "may this tenant **see** it", and
    for platform levels the answer is legitimately yes -- which is why three
    write paths that used it could grant a school admin publish/unpublish/delete
    over the shared graded content.
    """
    stmt = select(Level).where(Level.id == level_id)
    if writable_by is not None:
        stmt = stmt.where(Level.organization_id == writable_by)
    elif organization_id is None:
        stmt = stmt.where(Level.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                Level.organization_id.is_(None),
                Level.organization_id == organization_id,
            )
        )
    return db.execute(stmt).scalar_one_or_none()


def list_levels(
    db: Session,
    status: str | None = None,
    node_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> list[Level]:
    """List levels, narrowed to a tenant (D-114).

    `organization_id=None` means the platform view, which shows platform
    content only -- the same narrowing rule the content API uses
    (`organization_id IS NULL OR = org`), so a tenant can never see a level
    belonging to a school it has no claim on.
    """
    stmt = select(Level)
    if status:
        stmt = stmt.where(Level.status == status)
    if node_id:
        stmt = stmt.where(Level.node_id == node_id)
    if organization_id is None:
        stmt = stmt.where(Level.organization_id.is_(None))
    else:
        stmt = stmt.where(
            (Level.organization_id.is_(None))
            | (Level.organization_id == organization_id)
        )
    stmt = stmt.order_by(Level.display_order, Level.name)
    return list(db.execute(stmt).scalars().all())


def get_prereq_ids(db: Session, level_id: uuid.UUID) -> list[uuid.UUID]:
    rows = db.execute(
        select(LevelPrerequisite.prereq_level_id).where(
            LevelPrerequisite.level_id == level_id
        )
    ).scalars().all()
    return list(rows)


def all_prereq_edges(db: Session) -> dict[uuid.UUID, list[uuid.UUID]]:
    rows = db.execute(select(LevelPrerequisite)).scalars().all()
    edges: dict[uuid.UUID, list[uuid.UUID]] = {}
    for row in rows:
        edges.setdefault(row.level_id, []).append(row.prereq_level_id)
    return edges


def get_progress(
    db: Session, user_id: uuid.UUID, level_id: uuid.UUID
) -> UserLevelProgress | None:
    return db.execute(
        select(UserLevelProgress).where(
            UserLevelProgress.user_id == user_id,
            UserLevelProgress.level_id == level_id,
        )
    ).scalar_one_or_none()


def progress_map(db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, UserLevelProgress]:
    rows = db.execute(
        select(UserLevelProgress).where(UserLevelProgress.user_id == user_id)
    ).scalars().all()
    return {row.level_id: row for row in rows}


def get_session(db: Session, session_id: uuid.UUID) -> PracticeSession | None:
    return db.execute(
        select(PracticeSession).where(PracticeSession.id == session_id)
    ).scalar_one_or_none()


def active_session(
    db: Session, user_id: uuid.UUID, organization_id: uuid.UUID | None = None
) -> PracticeSession | None:
    """The in-progress session **in this tenant** (D-116).

    Without the tenant filter this was user-wide: a session left open in school
    A blocked every new session in school B with `409 session_in_progress`, and
    the 409 body carried A's session id. A student could not practise in B
    until they went back and finished, or abandoned, work in A.
    """
    stmt = select(PracticeSession).where(
        PracticeSession.user_id == user_id,
        PracticeSession.status == "in_progress",
    )
    stmt = (
        stmt.where(PracticeSession.organization_id.is_(None))
        if organization_id is None
        else stmt.where(
            (PracticeSession.organization_id.is_(None))
            | (PracticeSession.organization_id == organization_id)
        )
    )
    return db.execute(
        stmt.order_by(PracticeSession.started_at.desc()).limit(1)
    ).scalar_one_or_none()


def find_attempt_by_event(
    db: Session, user_id: uuid.UUID, event_id: uuid.UUID
) -> Attempt | None:
    return db.execute(
        select(Attempt).where(
            Attempt.user_id == user_id, Attempt.event_id == event_id
        )
    ).scalar_one_or_none()


def session_attempts(db: Session, session_id: uuid.UUID) -> list[Attempt]:
    return list(
        db.execute(
            select(Attempt)
            .where(Attempt.session_id == session_id)
            .order_by(Attempt.answered_at)
        ).scalars().all()
    )


def descendant_node_ids(db: Session, root_id: uuid.UUID) -> set[uuid.UUID]:
    """root + all descendants (iterative BFS over the content tree)."""
    seen: set[uuid.UUID] = {root_id}
    frontier = [root_id]
    while frontier:
        children = list(
            db.execute(
                select(ContentNode.id).where(
                    ContentNode.parent_id.in_(frontier),
                    ContentNode.deleted_at.is_(None),
                )
            ).scalars().all()
        )
        frontier = [c for c in children if c not in seen]
        seen.update(frontier)
    return seen


def published_questions_in(
    db: Session, node_ids: set[uuid.UUID], organization_id: uuid.UUID | None = None
) -> list[Question]:
    """Questions a session may be built from: platform, plus this tenant's.

    D-134: there was no tenant at all, so a session on a public platform node
    drew from every school's private questions -- the same selection that made
    `/nodes/<id>/questions` leak. `None` keeps the platform view, as everywhere
    else (D-080).
    """
    if not node_ids:
        return []
    stmt = select(Question).where(
        Question.node_id.in_(node_ids),
        Question.status == "published",
        Question.deleted_at.is_(None),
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
    return list(db.execute(stmt).scalars().all())
