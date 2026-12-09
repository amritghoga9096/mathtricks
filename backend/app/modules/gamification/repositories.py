"""Gamification data access."""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models.gamification import (
    Achievement,
    Badge,
    UserAchievement,
    UserBadge,
    UserStreak,
)
from app.db.models.progress import UserLevelProgress


def last_balance(
    db: Session, model, user_id: uuid.UUID, organization_id: uuid.UUID | None = None
) -> int:
    """Balance as of the most recent ledger row **in this tenant** (D-115).

    Without the tenant filter this returned the globally newest row, so a
    student who earned 100 XP in school A and 7 in school B was shown 7 while
    acting as A. The user's own balance, from the wrong school.
    """
    stmt = select(model.balance_after).where(model.user_id == user_id)
    stmt = (
        stmt.where(model.organization_id.is_(None))
        if organization_id is None
        else stmt.where(
            (model.organization_id.is_(None)) | (model.organization_id == organization_id)
        )
    )
    row = db.execute(
        stmt.order_by(model.created_at.desc(), model.id.desc()).limit(1)
    ).scalar_one_or_none()
    return int(row or 0)


def find_ledger_by_event(db: Session, model, event_id: uuid.UUID):
    return db.execute(select(model).where(model.event_id == event_id)).scalar_one_or_none()


def get_streak(db: Session, user_id: uuid.UUID) -> UserStreak | None:
    return db.execute(select(UserStreak).where(UserStreak.user_id == user_id)).scalar_one_or_none()


def list_badges(
    db: Session, status: str | None = None, organization_id: uuid.UUID | None = None
) -> list[Badge]:
    """Badges definitions visible to a tenant (D-136).

    No tenant means the platform view, as everywhere (D-080). Omitting it was not
    neutral: `evaluate_rewards` walked every school's definitions and granted
    them, so one tenant's reward configuration was applied to another tenant's
    students.
    """
    stmt = select(Badge)
    if status:
        stmt = stmt.where(Badge.status == status)
    if organization_id is None:
        stmt = stmt.where(Badge.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                Badge.organization_id.is_(None),
                Badge.organization_id == organization_id,
            )
        )
    stmt = stmt.order_by(Badge.display_order, Badge.name)
    return list(db.execute(stmt).scalars().all())


def list_achievements(
    db: Session, status: str | None = None, organization_id: uuid.UUID | None = None
) -> list[Achievement]:
    """Achievements definitions visible to a tenant (D-136).

    No tenant means the platform view, as everywhere (D-080). Omitting it was not
    neutral: `evaluate_rewards` walked every school's definitions and granted
    them, so one tenant's reward configuration was applied to another tenant's
    students.
    """
    stmt = select(Achievement)
    if status:
        stmt = stmt.where(Achievement.status == status)
    if organization_id is None:
        stmt = stmt.where(Achievement.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                Achievement.organization_id.is_(None),
                Achievement.organization_id == organization_id,
            )
        )
    stmt = stmt.order_by(Achievement.display_order, Achievement.name)
    return list(db.execute(stmt).scalars().all())


def get_badge(
    db: Session,
    badge_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    *,
    writable_by: uuid.UUID | None = None,
) -> Badge | None:
    """Badge by id, scoped like every other getter (D-080/D-081).

    `None` means platform-only, not unscoped — an admin acting for a tenant
    passes their org explicitly.

    Phase 31 (D-129): `writable_by` is the write predicate, same as `get_node`.
    Three write paths used the read predicate and could therefore edit and
    hard-delete **platform** badges, which every school shares.
    """
    stmt = select(Badge).where(Badge.id == badge_id)
    if writable_by is not None:
        stmt = stmt.where(Badge.organization_id == writable_by)
    elif organization_id is None:
        stmt = stmt.where(Badge.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                Badge.organization_id.is_(None),
                Badge.organization_id == organization_id,
            )
        )
    return db.execute(stmt).scalar_one_or_none()


def get_achievement(
    db: Session,
    achievement_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    *,
    writable_by: uuid.UUID | None = None,
) -> Achievement | None:
    """Achievement by id, same scoping contract as `get_badge` (D-129)."""
    stmt = select(Achievement).where(Achievement.id == achievement_id)
    if writable_by is not None:
        stmt = stmt.where(Achievement.organization_id == writable_by)
    elif organization_id is None:
        stmt = stmt.where(Achievement.organization_id.is_(None))
    else:
        stmt = stmt.where(
            or_(
                Achievement.organization_id.is_(None),
                Achievement.organization_id == organization_id,
            )
        )
    return db.execute(stmt).scalar_one_or_none()


def granted_badge_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    rows = (
        db.execute(select(UserBadge.badge_id).where(UserBadge.user_id == user_id)).scalars().all()
    )
    return set(rows)


def granted_achievement_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    rows = (
        db.execute(select(UserAchievement.achievement_id).where(UserAchievement.user_id == user_id))
        .scalars()
        .all()
    )
    return set(rows)


def user_badges(
    db: Session, user_id: uuid.UUID, organization_id: uuid.UUID | None = None
) -> list[tuple]:
    """Badges this user holds **as visible in this tenant** (D-115).

    A school's badge is the school's; platform badges (null) are everyone's.
    """
    stmt = (
        select(Badge, UserBadge)
        .join(UserBadge, UserBadge.badge_id == Badge.id)
        .where(UserBadge.user_id == user_id)
    )
    stmt = (
        stmt.where(Badge.organization_id.is_(None))
        if organization_id is None
        else stmt.where(
            (Badge.organization_id.is_(None)) | (Badge.organization_id == organization_id)
        )
    )
    return list(db.execute(stmt.order_by(UserBadge.awarded_at)).all())


def user_achievements(
    db: Session, user_id: uuid.UUID, organization_id: uuid.UUID | None = None
) -> list[tuple]:
    """Achievements this user holds as visible in this tenant (D-115)."""
    stmt = (
        select(Achievement, UserAchievement)
        .join(
            UserAchievement,
            UserAchievement.achievement_id == Achievement.id,
        )
        .where(UserAchievement.user_id == user_id)
    )
    stmt = (
        stmt.where(Achievement.organization_id.is_(None))
        if organization_id is None
        else stmt.where(
            (Achievement.organization_id.is_(None))
            | (Achievement.organization_id == organization_id)
        )
    )
    return list(db.execute(stmt.order_by(UserAchievement.awarded_at)).all())


def completed_levels_count(db: Session, user_id: uuid.UUID) -> int:
    return int(
        db.execute(
            select(func.count())
            .select_from(UserLevelProgress)
            .where(
                UserLevelProgress.user_id == user_id,
                UserLevelProgress.status == "completed",
            )
        ).scalar()
        or 0
    )
