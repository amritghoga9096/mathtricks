"""Core rewards engine (Phase 8 — D-032/D-033).

Invariants:
- ledgers are append-only with running balance_after;
- every award carries an event_id — UNIQUE(event_id) makes duplicate
  rewards impossible (the phase gate);
- streaks use the server UTC date only;
- conditions are evaluated server-side; unknown types never award.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.ids import uuid7
from app.db.models.gamification import (
    Achievement,
    Badge,
    CoinLedger,
    UserAchievement,
    UserBadge,
    UserStreak,
    XpLedger,
)
from app.db.models.progress import Level, PracticeSession
from app.db.models.user import User
from app.modules.audit.service import write_audit
from app.modules.gamification import repositories as repo
from app.modules.gamification.validators import (
    evaluate_condition,
    validate_condition,
)

XP_REASONS = {
    "level_complete",
    "practice",
    "streak",
    "mission",
    "ad_reward",
    "correction",
}
COIN_REASONS = XP_REASONS | {"purchase"}
SOURCE_TYPES = {"attempt", "session", "achievement", "admin", "system"}
SPEND_REASONS = {"purchase", "correction"}

_NS = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")  # URL namespace


def _deterministic_event(kind: str, key: str) -> uuid.UUID:
    return uuid.uuid5(_NS, f"mathtricks:{kind}:{key}")


def _today() -> date:
    return datetime.now(timezone.utc).date()


# ---------------------------------------------------------------------------
# Ledger awards (idempotent via event_id)
# ---------------------------------------------------------------------------


def _award(
    db: Session,
    model,
    *,
    user_id: uuid.UUID,
    delta: int,
    reason: str,
    source_type: str,
    source_id: uuid.UUID | None,
    event_id: uuid.UUID | None,
    allowed_reasons: set[str],
):  # returns the ledger row or None on idempotent duplicate
    """Append one ledger row. Returns None when event_id already
    rewarded (idempotent duplicate — no double credit)."""
    if reason not in allowed_reasons:
        raise AppError(400, "invalid_reason", f"Unknown reason {reason!r}")
    if source_type not in SOURCE_TYPES:
        raise AppError(400, "invalid_source", f"Unknown source_type {source_type!r}")
    is_coin = model is CoinLedger
    if delta == 0:
        return None
    if delta < 0 and (not is_coin or reason not in SPEND_REASONS):
        raise AppError(
            400,
            "invalid_delta",
            "Negative deltas are not allowed for this ledger/reason",
        )
    if not is_coin and delta <= 0:
        raise AppError(400, "invalid_delta", "XP delta must be > 0")

    if event_id is not None:
        if repo.find_ledger_by_event(db, model, event_id) is not None:
            return None  # duplicate reward — already credited

    previous = repo.last_balance(db, model, user_id)
    row = model(
        id=uuid7(),
        user_id=user_id,
        delta=delta,
        balance_after=previous + delta,
        reason=reason,
        source_type=source_type,
        source_id=source_id,
        event_id=event_id,
    )
    db.add(row)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        return None  # concurrent duplicate event_id
    return row


def award_xp(
    db: Session,
    user_id: uuid.UUID,
    delta: int,
    *,
    reason: str,
    source_type: str,
    source_id: uuid.UUID | None = None,
    event_id: uuid.UUID | None = None,
) -> XpLedger | None:
    return _award(
        db,
        XpLedger,
        user_id=user_id,
        delta=delta,
        reason=reason,
        source_type=source_type,
        source_id=source_id,
        event_id=event_id,
        allowed_reasons=XP_REASONS,
    )


def award_coins(
    db: Session,
    user_id: uuid.UUID,
    delta: int,
    *,
    reason: str,
    source_type: str,
    source_id: uuid.UUID | None = None,
    event_id: uuid.UUID | None = None,
) -> CoinLedger | None:
    return _award(
        db,
        CoinLedger,
        user_id=user_id,
        delta=delta,
        reason=reason,
        source_type=source_type,
        source_id=source_id,
        event_id=event_id,
        allowed_reasons=COIN_REASONS,
    )


def award_level_rewards(db: Session, level: Level, session: PracticeSession) -> dict:
    """Credit the level's configured xp/coin for a completed session.

    Deterministic event_ids per session make replays no-ops — even a
    re-run of this function cannot double-pay (duplicate-reward gate).
    """
    result: dict = {"xp": None, "coin": None, "duplicate": False}
    if level.xp_reward > 0:
        row = award_xp(
            db,
            session.user_id,
            int(level.xp_reward),
            reason="level_complete",
            source_type="session",
            source_id=session.id,
            event_id=_deterministic_event("lvl-xp", str(session.id)),
        )
        if row is None:
            result["duplicate"] = True
        result["xp"] = row
    if level.coin_reward > 0:
        row = award_coins(
            db,
            session.user_id,
            int(level.coin_reward),
            reason="level_complete",
            source_type="session",
            source_id=session.id,
            event_id=_deterministic_event("lvl-coin", str(session.id)),
        )
        if row is None:
            result["duplicate"] = True
        result["coin"] = row
    return result


# ---------------------------------------------------------------------------
# Streaks (server UTC date only — D-032)
# ---------------------------------------------------------------------------


def update_streak(db: Session, user_id: uuid.UUID) -> UserStreak:
    today = _today()
    streak = repo.get_streak(db, user_id)
    if streak is None:
        streak = UserStreak(
            user_id=user_id,
            current_daily=1,
            longest_daily=1,
            current_weekly=1,
            last_activity_date=today,
        )
        db.add(streak)
        db.flush()
        return streak

    last = streak.last_activity_date
    if last == today:
        return streak  # already counted today

    # daily: consecutive calendar days
    if last is None or last != today - timedelta(days=1):
        streak.current_daily = 1
    else:
        streak.current_daily += 1
    streak.longest_daily = max(streak.longest_daily, streak.current_daily)

    # weekly: consecutive ISO weeks with activity
    if last is None:
        streak.current_weekly = 1
    elif last.isocalendar()[:2] == today.isocalendar()[:2]:
        pass  # same week — unchanged
    elif last.isocalendar()[:2] == (today - timedelta(days=7)).isocalendar()[:2]:
        streak.current_weekly += 1
    else:
        streak.current_weekly = 1

    streak.last_activity_date = today
    db.flush()
    return streak


# ---------------------------------------------------------------------------
# Badge / achievement evaluation (server-side, idempotent grants)
# ---------------------------------------------------------------------------


def evaluate_rewards(
    db: Session, user_id: uuid.UUID, organization_id: uuid.UUID | None = None
) -> list[str]:
    """Grant every published badge/achievement whose condition now
    holds. Returns the keys newly granted (idempotent)."""
    streak = repo.get_streak(db, user_id)
    streak_daily = streak.current_daily if streak else 0
    xp_total = repo.last_balance(db, XpLedger, user_id)
    levels_done = repo.completed_levels_count(db, user_id)
    have_badges = repo.granted_badge_ids(db, user_id)
    have_achievements = repo.granted_achievement_ids(db, user_id)

    granted: list[str] = []
    for badge in repo.list_badges(db, status="published", organization_id=organization_id):
        if badge.id in have_badges:
            continue
        if not evaluate_condition(
            badge.condition,
            streak_daily=streak_daily,
            xp_total=xp_total,
            levels_completed=levels_done,
        ):
            continue
        grant = UserBadge(
            user_id=user_id,
            badge_id=badge.id,
            event_id=_deterministic_event("badge", f"{user_id}:{badge.id}"),
        )
        try:
            with db.begin_nested():
                db.add(grant)
                db.flush()
            granted.append(f"badge:{badge.key}")
        except IntegrityError:
            continue  # already granted (race/duplicate)

    for ach in repo.list_achievements(db, status="published", organization_id=organization_id):
        if ach.id in have_achievements:
            continue
        if not evaluate_condition(
            ach.condition,
            streak_daily=streak_daily,
            xp_total=xp_total,
            levels_completed=levels_done,
        ):
            continue
        grant = UserAchievement(
            user_id=user_id,
            achievement_id=ach.id,
            event_id=_deterministic_event("achievement", f"{user_id}:{ach.id}"),
        )
        try:
            with db.begin_nested():
                db.add(grant)
                db.flush()
            granted.append(f"achievement:{ach.key}")
        except IntegrityError:
            continue
    return granted


def rewards_payload(db: Session, user: User, organization_id=None) -> dict:
    """Balances, badges and achievements **in this tenant** (D-115).

    All four sources it reads from are tenant-scoped (`xp_ledger`,
    `coin_ledger`, `badges`, `achievements` all carry `organization_id`), but
    none of the queries used it. The visible result was a student who earned
    100 XP in school A and 7 in school B being shown 7 while acting as A --
    their own balance, from the wrong school -- plus school A's badge appearing
    inside school B.
    """
    streak = repo.get_streak(db, user.id)
    badges = [
        {
            "key": b.key,
            "name": b.name,
            "description": b.description,
            "icon_url": b.icon_url,
            "tier": b.tier,
            "awarded_at": ub.awarded_at.isoformat(),
        }
        for b, ub in repo.user_badges(db, user.id, organization_id)
    ]
    achievements = [
        {
            "key": a.key,
            "name": a.name,
            "description": a.description,
            "icon_url": a.icon_url,
            "tier": a.tier,
            "awarded_at": ua.awarded_at.isoformat(),
        }
        for a, ua in repo.user_achievements(db, user.id, organization_id)
    ]
    return {
        "xp_balance": repo.last_balance(db, XpLedger, user.id, organization_id),
        "coin_balance": repo.last_balance(db, CoinLedger, user.id, organization_id),
        "streak": {
            "current_daily": streak.current_daily if streak else 0,
            "longest_daily": streak.longest_daily if streak else 0,
            "current_weekly": streak.current_weekly if streak else 0,
            "last_activity_date": (
                streak.last_activity_date.isoformat()
                if streak and streak.last_activity_date
                else None
            ),
        },
        "badges": badges,
        "achievements": achievements,
    }


def leaderboard(
    db: Session,
    *,
    days: int = 7,
    limit: int = 10,
    organization_id: uuid.UUID | None = None,
) -> list[dict]:
    """Top learners by XP earned in the last `days` days.

    Privacy: display names only — no emails or ids (D-050).
    Tenancy (D-074): a member of a school competes inside that school. The
    platform-wide board is the `None` case, which is also the correct default
    for a learner who belongs to no tenant.
    """
    from datetime import datetime, timedelta, timezone

    since = datetime.now(timezone.utc) - timedelta(days=days)
    stmt = (
        select(User.display_name, func.sum(XpLedger.delta).label("xp"))
        .join(XpLedger, XpLedger.user_id == User.id)
        .where(XpLedger.created_at >= since)
        .group_by(User.id, User.display_name)
        .order_by(func.sum(XpLedger.delta).desc(), User.display_name)
        .limit(limit)
    )
    # `xp_ledger.organization_id` is the tenant the XP was earned in — the
    # ledger already recorded it, so no join to `users` is needed and the
    # answer stays correct even if a learner later moves between orgs.
    stmt = stmt.where(
        XpLedger.organization_id.is_(None)
        if organization_id is None
        else XpLedger.organization_id == organization_id
    )
    rows = db.execute(stmt).all()
    return [
        {"rank": index + 1, "name": name, "xp": int(xp or 0)}
        for index, (name, xp) in enumerate(rows)
    ]


# ---------------------------------------------------------------------------
# Admin CRUD (content.manage at the router, audited)
# ---------------------------------------------------------------------------


def _admin_save(
    db: Session,
    admin: User,
    model,
    *,
    ctx,
    action: str,
    entity: str,
    key: str,
    name: str,
    description: str | None,
    icon_url: str | None,
    tier: int,
    condition_raw,
    status: str,
    display_order: int,
    existing=None,
):
    condition, err = validate_condition(condition_raw)
    if err:
        raise AppError(400, "invalid_condition", err)
    if status not in ("draft", "published"):
        raise AppError(400, "invalid_status", "Status must be draft or published")
    if not (key or "").strip():
        raise AppError(400, "invalid_key", "key is required")
    if not (name or "").strip():
        raise AppError(400, "invalid_name", "name is required")

    obj = existing
    if obj is None:
        # D-130: same omission as create_level (and node/question before it) --
        # the owner was left at its NULL default, so a school's badge was stored
        # as a platform-wide reward visible to every school.
        obj = model(
            id=uuid7(),
            key=key.strip(),
            name=name.strip(),
            description=description,
            icon_url=icon_url,
            tier=tier,
            condition=condition or {},
            status=status,
            display_order=display_order,
            organization_id=getattr(ctx, "organization_id", None),
        )
        db.add(obj)
    else:
        obj.key = key.strip()
        obj.name = name.strip()
        obj.description = description
        obj.icon_url = icon_url
        obj.tier = tier
        obj.condition = condition or {}
        obj.status = status
        obj.display_order = display_order
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        raise AppError(409, "key_exists", f"A {entity} with key {key.strip()!r} exists") from None
    db.commit()
    write_audit(
        action=f"gamification.{entity}_{action}",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type=entity,
        entity_id=str(obj.id),
        after={"key": obj.key, "status": obj.status},
    )
    return obj


def create_badge(db: Session, admin: User, *, ctx, **cfg) -> Badge:
    return _admin_save(db, admin, Badge, ctx=ctx, action="created", entity="badge", **cfg)


def update_badge(db: Session, admin: User, badge_id: uuid.UUID, *, ctx, **cfg) -> Badge:
    obj = repo.get_badge(db, badge_id, writable_by=getattr(ctx, "organization_id", None))
    if obj is None:
        raise AppError(404, "not_found", "Badge not found")
    return _admin_save(
        db,
        admin,
        Badge,
        ctx=ctx,
        action="updated",
        entity="badge",
        existing=obj,
        **cfg,
    )


def create_achievement(db: Session, admin: User, *, ctx, **cfg) -> Achievement:
    return _admin_save(
        db,
        admin,
        Achievement,
        ctx=ctx,
        action="created",
        entity="achievement",
        **cfg,
    )


def update_achievement(
    db: Session, admin: User, achievement_id: uuid.UUID, *, ctx, **cfg
) -> Achievement:
    obj = repo.get_achievement(
        db, achievement_id, writable_by=getattr(ctx, "organization_id", None)
    )
    if obj is None:
        raise AppError(404, "not_found", "Achievement not found")
    return _admin_save(
        db,
        admin,
        Achievement,
        ctx=ctx,
        action="updated",
        entity="achievement",
        existing=obj,
        **cfg,
    )


def delete_definition(
    db: Session, admin: User, model, obj_id: uuid.UUID, *, ctx, entity: str
) -> None:
    if model is Badge:
        obj = repo.get_badge(db, obj_id, writable_by=getattr(ctx, "organization_id", None))
        fk = UserBadge.badge_id
    else:
        obj = repo.get_achievement(db, obj_id, writable_by=getattr(ctx, "organization_id", None))
        fk = UserAchievement.achievement_id
    if obj is None:
        raise AppError(404, "not_found", f"{entity.capitalize()} not found")
    from sqlalchemy import select

    granted = db.execute(select(fk).where(fk == obj_id).limit(1)).first()
    if granted is not None:
        raise AppError(
            409,
            "already_granted",
            f"Cannot delete: users already own this {entity}",
        )
    key = obj.key
    db.delete(obj)
    db.commit()
    write_audit(
        action=f"gamification.{entity}_deleted",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type=entity,
        entity_id=str(obj_id),
        before={"key": key},
    )
