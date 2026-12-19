"""Progress & level unlock engine (Phase 7).

Server-authoritative rules (D-029/D-030):
- correctness is computed here via validators.check_answer — clients never
  submit is_correct;
- completion is derived from level thresholds, never client-stated;
- locked state is derived on read from unlock rules + progress (never
  stored), so there is nothing to tamper with;
- attempts are immutable with UNIQUE(user_id, event_id) idempotency.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.ids import uuid7
from app.db.models.progress import (
    Attempt,
    Level,
    LevelPrerequisite,
    PracticeSession,
    UserLevelProgress,
)
from app.db.models.user import User
from app.modules.audit.service import write_audit
from app.modules.content.repositories import get_node
from app.modules.progress import repositories as repo
from app.modules.progress.validators import (
    check_answer,
    validate_level_config,
)

# ---------------------------------------------------------------------------
# Level admin CRUD (gated content.manage at the router)
# ---------------------------------------------------------------------------


def _validate_unlock_rule(
    db: Session,
    rule: dict,
    self_level_id: uuid.UUID | None,
    organization_id: uuid.UUID | None = None,
) -> None:
    """Raise AppError when the rule references missing levels or cycles.

    D-133: the lookups were unscoped, so they resolved to the platform view and
    a school's own level was "not found" -- the one relation a school needs
    (`prerequisites`) was impossible to express, for exactly the levels the
    school had just created.
    """
    mode = (rule or {}).get("mode")
    if mode == "prerequisites":
        raw_levels = rule.get("levels") or []
        ids: list[uuid.UUID] = []
        for item in raw_levels:
            try:
                ids.append(uuid.UUID(str(item)))
            except ValueError:
                raise AppError(
                    400, "invalid_unlock_rule",
                    f"Invalid level id in prerequisites: {item!r}",
                ) from None
        for pid in ids:
            if pid == self_level_id:
                raise AppError(
                    400, "invalid_unlock_rule",
                    "A level cannot be its own prerequisite",
                )
            if repo.get_level(db, pid, organization_id=organization_id) is None:
                raise AppError(
                    400, "invalid_unlock_rule",
                    f"Prerequisite level {pid} not found",
                )
    elif mode == "score":
        target = rule.get("level_id")
        try:
            target_id = uuid.UUID(str(target))
        except (TypeError, ValueError):
            raise AppError(
                400, "invalid_unlock_rule", "score mode needs level_id"
            ) from None
        if target_id == self_level_id:
            raise AppError(
                400, "invalid_unlock_rule",
                "A level cannot depend on its own score",
            )
        if repo.get_level(db, target_id, organization_id=organization_id) is None:
            raise AppError(
                400, "invalid_unlock_rule",
                f"Score source level {target_id} not found",
            )


def _replace_prereq_edges(
    db: Session, level_id: uuid.UUID, rule: dict
) -> None:
    db.execute(
        LevelPrerequisite.__table__.delete().where(
            LevelPrerequisite.level_id == level_id
        )
    )
    if (rule or {}).get("mode") == "prerequisites":
        for item in rule.get("levels") or []:
            db.add(
                LevelPrerequisite(
                    level_id=level_id, prereq_level_id=uuid.UUID(str(item))
                )
            )
    # SessionLocal runs with autoflush=False — flush so the cycle check
    # below sees the replacement edges.
    db.flush()


def _assert_no_cycles(db: Session) -> None:
    """Topological check over the whole prerequisite graph (layer + rule)."""
    edges = repo.all_prereq_edges(db)
    visiting: set[uuid.UUID] = set()
    done: set[uuid.UUID] = set()

    def visit(node: uuid.UUID) -> None:
        if node in done:
            return
        if node in visiting:
            raise AppError(
                400, "invalid_unlock_rule",
                "Prerequisite rules form a cycle",
            )
        visiting.add(node)
        for prereq in edges.get(node, []):
            visit(prereq)
        visiting.discard(node)
        done.add(node)

    for level_id in list(edges):
        visit(level_id)


def _level_payload(level: Level) -> dict:
    return {
        "id": str(level.id),
        "node_id": str(level.node_id),
        "name": level.name,
        "description": level.description,
        "display_order": level.display_order,
        "question_count": level.question_count,
        "time_limit_seconds": level.time_limit_seconds,
        "min_accuracy_pct": level.min_accuracy_pct,
        "min_passing_score": level.min_passing_score,
        "required_attempts": level.required_attempts,
        "max_retries": level.max_retries,
        "unlock_rule": level.unlock_rule,
        "xp_reward": level.xp_reward,
        "coin_reward": level.coin_reward,
        "availability": level.availability,
        "status": level.status,
        "content_version": level.content_version,
    }


_VALIDATION_KEYS = (
    "name", "question_count", "min_accuracy_pct", "min_passing_score",
    "required_attempts", "max_retries", "unlock_rule", "availability",
)


def create_level(
    db: Session, admin: User, *, ctx, **config
) -> Level:
    errors = validate_level_config(
        **{k: config[k] for k in _VALIDATION_KEYS}
    )
    if errors:
        raise AppError(400, "validation_error", "Level is invalid",
                       details=errors)
    node_id = config.pop("node_id")
    unlock_rule = config.pop("unlock_rule") or {}
    name = config.pop("name").strip()
    _validate_unlock_rule(db, unlock_rule, None, getattr(ctx, "organization_id", None))

    # D-130: a level inherits its owner from the node it belongs to, exactly as
    # a question does (D-121) and a child node does (D-120). Before this the
    # column was left at its default (NULL), so a school's own level was stored
    # as platform-wide content: published to every school, and -- given the
    # write paths -- editable and deletable by every school.
    #
    # D-137: and the node has to be one the caller may write. This used to read
    #
    #     owner_org = None
    #     node = get_node(db, node_id, writable_by=...)
    #     if node is not None:
    #         owner_org = node.organization_id
    #
    # which treats "not yours" as "no owner" -- the one value in this schema
    # that means *everybody*. A school admin could post a platform topic's id,
    # or another school's, and the level was created as shared curriculum under
    # a name they chose. The `node_id` was never checked, only used to derive
    # the owner, so the foreign key took whatever arrived.
    #
    # A node the caller cannot write is refused before anything is built. 404
    # rather than 403, here as everywhere else: a 403 confirms the id is real.
    node = None
    if node_id is not None:
        node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
        if node is None:
            raise AppError(404, "not_found", "Topic not found")
    owner_org = node.organization_id if node is not None else None
    level = Level(
        id=uuid7(),
        node_id=node_id,
        name=name,
        organization_id=owner_org,
        unlock_rule=unlock_rule,
        **config,
    )
    db.add(level)
    db.flush()
    _replace_prereq_edges(db, level.id, unlock_rule)
    _assert_no_cycles(db)
    db.commit()
    write_audit(
        action="content.level_created",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="level",
        entity_id=str(level.id),
        after={"name": level.name, "node_id": str(level.node_id)},
    )
    return level


def update_level(
    db: Session, admin: User, level_id: uuid.UUID, *, ctx, **config
) -> Level:
    level = repo.get_level(
        db, level_id, writable_by=getattr(ctx, "organization_id", None)
    )
    if level is None:
        raise AppError(404, "not_found", "Level not found")
    errors = validate_level_config(
        **{k: config[k] for k in _VALIDATION_KEYS}
    )
    if errors:
        raise AppError(400, "validation_error", "Level is invalid",
                       details=errors)
    node_id = config.pop("node_id")
    unlock_rule = config.pop("unlock_rule") or {}
    name = config.pop("name").strip()
    _validate_unlock_rule(db, unlock_rule, level.id, getattr(ctx, "organization_id", None))

    # D-137: the target topic has to be one this caller may write. This path
    # assigned `level.node_id = node_id` and let the database decide, so a level
    # could be moved onto **another school's** topic (the cross-tenant move
    # D-120 fixed for nodes and the audit never re-checked here), and a
    # dangling id surfaced as an unhandled IntegrityError -> 500 instead of a
    # form error.
    if node_id is not None:
        target = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
        if target is None:
            raise AppError(404, "not_found", "Topic not found")

    level.node_id = node_id
    level.name = name
    level.unlock_rule = unlock_rule
    for key, value in config.items():
        setattr(level, key, value)
    level.content_version += 1
    _replace_prereq_edges(db, level.id, unlock_rule)
    _assert_no_cycles(db)
    db.commit()
    write_audit(
        action="content.level_updated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="level",
        entity_id=str(level.id),
        after={"name": level.name, "content_version": level.content_version},
    )
    return level


def set_level_status(
    db: Session, admin: User, level_id: uuid.UUID, status: str, ctx
) -> Level:
    if status not in ("draft", "published"):
        raise AppError(400, "invalid_status", "Status must be draft or published")
    level = repo.get_level(
        db, level_id, writable_by=getattr(ctx, "organization_id", None)
    )
    if level is None:
        raise AppError(404, "not_found", "Level not found")
    level.status = status
    db.commit()
    write_audit(
        action=f"content.level_{status}",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="level",
        entity_id=str(level.id),
        after={"status": status},
    )
    return level


def delete_level(
    db: Session, admin: User, level_id: uuid.UUID, ctx
) -> None:
    level = repo.get_level(
        db, level_id, writable_by=getattr(ctx, "organization_id", None)
    )
    if level is None:
        raise AppError(404, "not_found", "Level not found")
    has_progress = db.execute(
        select(UserLevelProgress).where(
            UserLevelProgress.level_id == level_id
        ).limit(1)
    ).first()
    if has_progress is not None:
        raise AppError(
            409, "has_progress",
            "Cannot delete: users already have progress on this level.",
        )
    # other levels may reference this one — refuse so unlocks stay valid
    incoming = db.execute(
        select(LevelPrerequisite).where(
            LevelPrerequisite.prereq_level_id == level_id
        ).limit(1)
    ).first()
    if incoming is not None:
        raise AppError(
            409, "is_prerequisite",
            "Cannot delete: other levels list it as a prerequisite.",
        )
    for dep in db.execute(select(Level)).scalars().all():
        rule = dep.unlock_rule or {}
        if rule.get("mode") == "score" and str(rule.get("level_id")) == str(
            level_id
        ):
            raise AppError(
                409, "is_prerequisite",
                "Cannot delete: other levels use it in a score unlock rule.",
            )
    db.delete(level)  # cascades its own prerequisite edges
    db.commit()
    write_audit(
        action="content.level_deleted",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="level",
        entity_id=str(level_id),
        before={"name": level.name},
    )


# ---------------------------------------------------------------------------
# Unlock derivation (locked state is never stored)
# ---------------------------------------------------------------------------


# (status, best_score) value snapshots — row objects mutate in place, so
# "before" comparisons must copy values, not references.
Snap = dict[uuid.UUID, tuple[str, int]]


def _snap(
    progress: dict[uuid.UUID, UserLevelProgress],
) -> Snap:
    return {lid: (row.status, row.best_score) for lid, row in progress.items()}


def ad_unlock_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    """Levels this user unlocked by watching a rewarded ad (D-169)."""
    from app.db.models.progress import LevelAdUnlock

    rows = db.execute(
        select(LevelAdUnlock.level_id).where(LevelAdUnlock.user_id == user_id)
    ).scalars()
    return set(rows)


def _is_unlocked(
    level: Level,
    snap: Snap,
    edges: dict[uuid.UUID, list[uuid.UUID]],
    ad_unlocks: set[uuid.UUID] | None = None,
) -> bool:
    if ad_unlocks and level.id in ad_unlocks:
        return True  # rewarded-ad unlock (D-169) overrides the rule
    rule = level.unlock_rule or {}
    mode = rule.get("mode")
    if mode == "prerequisites":
        prereqs = edges.get(level.id, [])
        return all(
            pid in snap and snap[pid][0] == "completed"
            for pid in prereqs
        )
    if mode == "score":
        target = rule.get("level_id")
        try:
            target_id = uuid.UUID(str(target))
        except (TypeError, ValueError):
            return False
        if target_id not in snap:
            return False
        try:
            min_score = int(rule.get("min_score", 0))
        except (TypeError, ValueError):
            return False
        return snap[target_id][1] >= min_score
    return True  # no rule / "always"


def levels_payload(
    db: Session, user: User, organization_id: uuid.UUID | None = None
) -> list[dict]:
    """Levels visible in a tenant, with this user's progress on them.

    `organization_id` is the request's active tenant (D-114). It was missing,
    so the endpoint listed every published level in the database -- including
    schools the caller is not a member of. Starting one was refused, so this
    was disclosure rather than escalation, but it told a student the names and
    ids of other schools' content and made the UI offer levels that 404.
    """
    levels = repo.list_levels(
        db, status="published", organization_id=organization_id
    )
    progress = repo.progress_map(db, user.id)
    snap = _snap(progress)
    edges = repo.all_prereq_edges(db)
    ad_unlocks = ad_unlock_ids(db, user.id)
    payload = []
    for level in levels:
        row = progress.get(level.id)
        payload.append(
            {
                **_level_payload(level),
                "unlocked": _is_unlocked(level, snap, edges, ad_unlocks),
                "completed": bool(row and row.status == "completed"),
                "attempts_count": row.attempts_count if row else 0,
                "best_score": row.best_score if row else 0,
                "best_accuracy_pct": row.best_accuracy_pct if row else 0,
            }
        )
    return payload


def _question_readable_by(organization_id: uuid.UUID | None):
    """SQL predicate for Question: platform content, plus this tenant's (D-134)."""
    from sqlalchemy import or_

    from app.db.models.content import Question

    if organization_id is None:
        return Question.organization_id.is_(None)
    return or_(
        Question.organization_id.is_(None),
        Question.organization_id == organization_id,
    )


def _newly_unlocked(
    db: Session,
    user: User,
    changed_level_id: uuid.UUID,
    before: Snap,
    organization_id: uuid.UUID | None = None,
) -> list[str]:
    """Levels that flipped locked → unlocked because `changed_level_id`
    got completed (prereq edges and score rules referencing it).

    D-132: `organization_id` was not taken at all, so the list came back in the
    platform view -- a school's level could never be announced as unlocked,
    even though the student's own level list (`levels_payload`) shows it.
    """
    after = _snap(repo.progress_map(db, user.id))
    edges = repo.all_prereq_edges(db)
    ad_unlocks = ad_unlock_ids(db, user.id)
    levels = repo.list_levels(db, status="published", organization_id=organization_id)
    result: list[str] = []
    for level in levels:
        if level.id == changed_level_id:
            continue
        was = _is_unlocked(level, before, edges, ad_unlocks)
        now = _is_unlocked(level, after, edges, ad_unlocks)
        if not was and now:
            result.append(str(level.id))
    return result


def ad_unlock_level(
    db: Session,
    user: User,
    level_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> dict:
    """Record a rewarded-ad unlock (D-169). Idempotent per user+level."""
    from app.db.models.progress import LevelAdUnlock

    level = repo.get_level(db, level_id, organization_id)
    if level is None or level.status != "published":
        raise AppError(404, "not_found", "Level not found")
    existing = db.execute(
        select(LevelAdUnlock).where(
            LevelAdUnlock.user_id == user.id,
            LevelAdUnlock.level_id == level.id,
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(LevelAdUnlock(user_id=user.id, level_id=level.id))
        db.commit()
    return {"level_id": str(level.id), "unlocked": True}


# ---------------------------------------------------------------------------
# Session lifecycle
# ---------------------------------------------------------------------------


def start_session(
    db: Session,
    user: User,
    *,
    mode: str,
    level_id: uuid.UUID | None = None,
    node_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    source: str = "online",
    ctx=None,
) -> PracticeSession:
    """Create an in_progress session.

    `session_id` lets the sync ingest reuse a client-generated id for
    sessions started offline; `source` tags the origin (D-036).
    """
    if mode not in ("level", "free"):
        raise AppError(
            400, "invalid_mode",
            f"Session mode {mode!r} is not available yet",
        )
    existing = repo.active_session(
        db, user.id, getattr(ctx, "organization_id", None)
    )
    if existing is not None:
        raise AppError(
            409, "session_in_progress",
            "Finish your current session first",
            details={"session_id": str(existing.id)},
        )

    anchor_node: uuid.UUID
    level: Level | None = None
    total = 0

    if mode == "level":
        if level_id is None:
            raise AppError(400, "invalid_request", "level_id is required")
        # Scope to the caller's tenant (D-081): a raw level_id from the client
        # must not open another school's level.
        level = repo.get_level(
            db, level_id, getattr(ctx, "organization_id", None)
        )
        if level is None or level.status != "published":
            raise AppError(404, "not_found", "Level not found")
        progress = repo.progress_map(db, user.id)
        edges = repo.all_prereq_edges(db)
        if not _is_unlocked(
            level, _snap(progress), edges, ad_unlock_ids(db, user.id)
        ):
            raise AppError(
                403, "level_locked",
                "This level is locked — complete its prerequisites first",
            )
        if (
            level.max_retries is not None
            and level.id in progress
            and progress[level.id].status != "completed"
            and progress[level.id].attempts_count >= level.max_retries
        ):
            raise AppError(
                403, "retries_exhausted",
                "No retries left on this level",
            )
        anchor_node = level.node_id
        available = repo.published_questions_in(
            db,
            repo.descendant_node_ids(db, anchor_node),
            organization_id=getattr(ctx, "organization_id", None),
        )
        if not available:
            raise AppError(
                409, "no_questions",
                "This level has no published questions yet",
            )
        total = min(level.question_count, len(available))
    else:  # free practice
        if node_id is None:
            raise AppError(400, "invalid_request", "node_id is required")
        from app.modules.content.repositories import get_node

        # Scope to the caller's tenant, like the level branch above (D-106).
        # The old call passed no tenant, and `get_node(None)` means
        # platform-only, so free practice on a school's own topic returned
        # `not_found` — for members, online. The narrowed default was right;
        # forgetting to widen it for a member was the bug.
        if get_node(db, node_id, getattr(ctx, "organization_id", None)) is None:
            raise AppError(404, "not_found", "Topic not found")
        node_ids = repo.descendant_node_ids(db, node_id)
        available = repo.published_questions_in(
            db, node_ids, organization_id=getattr(ctx, "organization_id", None)
        )
        if not available:
            raise AppError(
                409, "no_questions",
                "This topic has no published questions yet",
            )
        anchor_node = node_id
        total = len(available)

    session = PracticeSession(
        id=session_id if session_id is not None else uuid7(),
        user_id=user.id,
        mode=mode,
        level_id=level.id if level else None,
        node_id=anchor_node,
        total_questions=total,
        source=source,
        # The tenant the practice happened in (D-116). This was never set, so
        # every session was born platform-owned no matter which school it was
        # started in -- which is why `active_session` could not have filtered
        # by tenant even if it had been asked to.
        organization_id=getattr(ctx, "organization_id", None),
    )
    db.add(session)
    db.commit()
    return session


def answer_question(
    db: Session,
    user: User,
    session_id: uuid.UUID,
    *,
    question_id: uuid.UUID,
    given,
    time_spent_ms: int = 0,
    event_id: uuid.UUID | None = None,
    answered_at: datetime | None = None,
    source: str = "online",
) -> tuple[Attempt, PracticeSession, bool]:
    """Record one answer. Returns (attempt, session, was_duplicate).

    Server computes is_correct — extra client fields like is_correct are
    not even read (bypass protection, D-029).
    """
    session = repo.get_session(db, session_id)
    if session is None or session.user_id != user.id:
        raise AppError(404, "not_found", "Session not found")
    if session.status != "in_progress":
        raise AppError(
            409, "session_closed", "This session is no longer accepting answers"
        )
    if event_id is None:
        event_id = uuid7()

    existing = repo.find_attempt_by_event(db, user.id, event_id)
    if existing is not None:
        return existing, session, True  # idempotent replay

    from app.db.models.content import Question

    # D-134: unscoped, so an id read from the question list (which leaked
    # other schools' questions *with their answer key*) could be submitted here
    # and scored. The session's own tenant decides, exactly like the list.
    question = db.execute(
        select(Question).where(
            Question.id == question_id,
            Question.status == "published",
            Question.deleted_at.is_(None),
            _question_readable_by(session.organization_id),
        )
    ).scalar_one_or_none()
    if question is None:
        raise AppError(404, "not_found", "Question not found")

    scope = repo.descendant_node_ids(db, session.node_id)
    if question.node_id not in scope:
        raise AppError(
            403, "out_of_scope",
            "This question does not belong to the current session",
        )

    is_correct = check_answer(
        qtype=question.type,
        answer_schema=question.answer or {},
        options=question.options,
        given=given,
    )

    attempt = Attempt(
        id=uuid7(),
        event_id=event_id,
        user_id=user.id,
        session_id=session.id,
        question_id=question.id,
        answer_given=_json_safe(given),
        is_correct=is_correct,
        time_spent_ms=max(int(time_spent_ms or 0), 0),
        answered_at=answered_at or datetime.now(timezone.utc),
        processed_at=datetime.now(timezone.utc),
        content_version=question.content_version,
        source=source,
        validation_status="accepted",
        # The tenant of the session it belongs to (D-116). Without it an
        # attempt was platform-owned and could not be attributed to the school
        # it was answered in.
        organization_id=session.organization_id,
    )
    db.add(attempt)
    session.answered += 1
    if is_correct:
        session.correct_count += 1
        session.score += 1
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # concurrent duplicate event_id — return the stored attempt
        existing = repo.find_attempt_by_event(db, user.id, event_id)
        if existing is None:
            raise AppError(
                409, "duplicate_event", "Duplicate attempt event"
            ) from None
        session = repo.get_session(db, session_id) or session
        return existing, session, True
    db.refresh(session)
    return attempt, session, False


def _json_safe(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return str(value)


def complete_session(
    db: Session, user: User, session_id: uuid.UUID
) -> dict:
    session = repo.get_session(db, session_id)
    if session is None or session.user_id != user.id:
        raise AppError(404, "not_found", "Session not found")
    if session.status != "in_progress":
        raise AppError(409, "session_closed", "Session already finished")

    if session.mode == "level" and session.total_questions > 0:
        if session.answered < session.total_questions:
            raise AppError(
                400, "not_all_answered",
                f"Answer all {session.total_questions} questions first "
                f"({session.answered} answered)",
            )

    now = datetime.now(timezone.utc)
    session.status = "completed"
    session.ended_at = now
    session.duration_ms = int(
        (now - session.started_at).total_seconds() * 1000
    )

    progress: UserLevelProgress | None = None
    newly_unlocked: list[str] = []
    level: Level | None = None
    before: dict[uuid.UUID, UserLevelProgress] = {}

    if session.mode == "level" and session.level_id is not None:
        level = repo.get_level(db, session.level_id, session.organization_id)
        if level is not None:
            existing = repo.get_progress(db, user.id, level.id)
            # value snapshot BEFORE mutation for newly-unlocked delta
            before = _snap(repo.progress_map(db, user.id))
            if existing is None:
                existing = UserLevelProgress(
                    user_id=user.id, level_id=level.id, confirmed=True
                )
                db.add(existing)
                db.flush()

            accuracy = (
                round(100 * session.correct_count / session.answered)
                if session.answered
                else 0
            )
            qualifies = (
                session.answered > 0
                and accuracy >= level.min_accuracy_pct
                and session.score >= level.min_passing_score
            )
            existing.attempts_count += 1
            existing.best_score = max(existing.best_score, session.score)
            existing.best_accuracy_pct = max(
                existing.best_accuracy_pct, accuracy
            )
            if qualifies and existing.attempts_count >= level.required_attempts:
                existing.status = "completed"
                if existing.completed_at is None:
                    existing.completed_at = now
                existing.confirmed = True
            db.flush()

            if existing.status == "completed":
                newly_unlocked = _newly_unlocked(
                    db, user, level.id, before, session.organization_id
                )
            progress = existing

    # Phase 8: streak on every completed session, level rewards on
    # completion, then badge/achievement evaluation — all in the SAME
    # transaction as the completion (atomic + idempotent).
    from app.modules.gamification import service as gamification

    gamification.update_streak(db, user.id)
    rewards: dict = {"xp": None, "coin": None, "duplicate": False}
    if level is not None and progress is not None and progress.status == "completed":
        rewards = gamification.award_level_rewards(db, level, session)
    new_badges = gamification.evaluate_rewards(db, user.id, session.organization_id)

    db.commit()
    return {
        "session": session,
        "progress": progress,
        "level": level,
        "newly_unlocked": newly_unlocked,
        "rewards": rewards,
        "new_badges": new_badges,
    }


def abandon_session(
    db: Session, user: User, session_id: uuid.UUID
) -> PracticeSession:
    """Close an in_progress session without completion (frees the
    one-active-session slot; no level progress is recorded)."""
    session = repo.get_session(db, session_id)
    if session is None or session.user_id != user.id:
        raise AppError(404, "not_found", "Session not found")
    if session.status != "in_progress":
        raise AppError(409, "session_closed", "Session already finished")
    session.status = "abandoned"
    session.ended_at = datetime.now(timezone.utc)
    db.commit()
    return session
