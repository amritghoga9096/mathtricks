"""Sync ingest service (Phase 9, D-036/D-037).

Server is the final authority: ATTEMPT events are re-validated and
replayed through the SAME progress + gamification engines the online
API uses. Idempotency: UNIQUE(user_id, event_id) on sync_events — a
duplicate submission returns the stored result and never reprocesses.

Per-event statuses (DATABASE_SCHEMA §9.1):
- processed  → handled (result detail stored)
- rejected   → business validation failed (reason stored; client must
               NOT blindly retry the same event)
- quarantined→ unexpected server error (support surface)
- duplicate  → returned inline only; the original row keeps its status
"""

import logging
import re
from dataclasses import replace
from datetime import datetime, timezone
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.models.content import ContentNode, Question
from app.db.models.sync import SyncEvent, SyncState
from app.db.models.user import User
from app.modules.sync.schemas import (
    AttemptPayload,
    PreferencePayload,
    SyncBatchIn,
)

logger = logging.getLogger(__name__)

_LANGUAGE_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


# ---------------------------------------------------------------------------
# Batch entry point
# ---------------------------------------------------------------------------


def ingest_batch(
    db: Session, user: User, batch: SyncBatchIn, ctx=None
) -> dict:
    """Process each event independently; one bad event never fails the
    batch (per-event results, OFFLINE_SYNC_DESIGN §5).

    `ctx` carries the request's active tenant, which the ATTEMPT path must
    forward to `start_session` (D-105) — the same context the online route
    passes. Optional only so existing direct callers keep working; the HTTP
    route always supplies it.

    The batch's declared `organization_id` wins over the request's active
    tenant (D-110). They are normally the same; they differ exactly when a
    queued event is drained after the user switched tenant, and in that case
    the event must resolve against the tenant it was *produced* in. Letting the
    header win silently turned a school's offline answers into `not_found`.
    """
    ctx = _batch_context(db, user, batch, ctx)
    results = [
        _ingest_one(db, user, ev, batch.device_id, ctx) for ev in batch.events
    ]
    server_time = _now()
    return {
        "results": results,
        "server_time": server_time.isoformat(),
        "device_id": batch.device_id,
    }


def _ingest_one(db: Session, user: User, ev, device_id: str, ctx=None) -> dict:
    event_id: UUID = ev.event_id

    # 1. idempotency stub (status=received), committed immediately so a
    #    crash mid-processing still leaves a durable quarantine record.
    row = SyncEvent(
        id=_new_id(),
        event_id=event_id,
        user_id=user.id,
        seq=ev.seq,
        device_id=device_id,
        type=ev.type,
        payload=ev.payload,
        client_timestamp=ev.client_timestamp,
        status="received",
        received_at=_now(),
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        existing = db.execute(
            select(SyncEvent).where(
                SyncEvent.user_id == user.id,
                SyncEvent.event_id == event_id,
            )
        ).scalar_one_or_none()
        return {
            "event_id": str(event_id),
            "status": "duplicate",
            "previous_status": existing.status if existing else None,
            "result": existing.result if existing else None,
        }
    db.commit()
    row_id = row.id

    # 2. process
    try:
        if ev.type == "ATTEMPT":
            detail = _handle_attempt(db, user, ev, ctx)
        elif ev.type == "PREFERENCE":
            detail = _handle_preference(db, user, ev)
        else:
            # PROGRESS: accepted as history — server recomputes progress
            # from attempts (§6). ANALYTIC: stored, nothing to apply.
            detail = {"stored": True, "applied": []}
        _mark(db, row_id, status="processed", result=detail)
        _touch_state(db, user.id, device_id, ev.seq)
        db.commit()
        return {
            "event_id": str(event_id),
            "status": "processed",
            "result": detail,
        }
    except AppError as exc:
        db.rollback()
        _mark(
            db,
            row_id,
            status="rejected",
            result={"reason": exc.code, "message": exc.message},
        )
        db.commit()
        return {
            "event_id": str(event_id),
            "status": "rejected",
            "reason": exc.code,
        }
    except Exception:  # noqa: BLE001 — quarantine, never kill the batch
        logger.exception("sync event %s quarantined", event_id)
        db.rollback()
        _mark(
            db,
            row_id,
            status="quarantined",
            result={"reason": "internal_error"},
        )
        db.commit()
        return {
            "event_id": str(event_id),
            "status": "quarantined",
            "reason": "internal_error",
        }


def _batch_context(db: Session, user: User, batch: SyncBatchIn, ctx):
    """Context scoped to the tenant the batch was produced in (D-110)."""
    declared = getattr(batch, "organization_id", None)
    if declared is None:
        return ctx
    from app.modules.auth import repositories as auth_repo

    # Membership, not just possession of the id: a client must not be able to
    # aim a batch at a school it does not belong to and have the server resolve
    # content there. Matches `resolve_organization`'s rule for the header.
    if declared not in auth_repo.get_user_organizations(db, user.id):
        raise AppError(403, "forbidden", "Not a member of this organization")
    if ctx is None:
        from app.modules.auth.deps import RequestContext

        return RequestContext(ip=None, request_id=None, user_agent=None,
                              organization_id=declared)
    return replace(ctx, organization_id=declared)


def _new_id() -> UUID:
    from app.core.ids import uuid7

    return uuid7()


def _mark(
    db: Session, row_id: UUID, *, status: str, result: dict
) -> None:
    row = db.get(SyncEvent, row_id)
    if row is None:  # pragma: no cover — row committed before processing
        return
    row.status = status
    row.result = result
    row.processed_at = _now()
    db.flush()


def _touch_state(
    db: Session, user_id: UUID, device_id: str, seq: int
) -> None:
    now = _now()
    state = db.get(SyncState, (user_id, device_id))
    if state is None:
        state = SyncState(
            user_id=user_id,
            device_id=device_id,
            last_seq=seq,
            last_sync_at=now,
            server_watermark=now,
            client_state={},
        )
        db.add(state)
    else:
        state.last_seq = max(int(state.last_seq or 0), int(seq))
        state.last_sync_at = now
        state.server_watermark = now
    db.flush()


# ---------------------------------------------------------------------------
# ATTEMPT — offline answers through the existing engines
# ---------------------------------------------------------------------------


def _handle_attempt(db: Session, user: User, ev, ctx=None) -> dict:
    from app.modules.progress import service as progress

    try:
        payload = AttemptPayload.model_validate(ev.payload)
    except ValidationError as exc:
        raise AppError(
            400, "invalid_payload", "Invalid ATTEMPT payload",
            details=exc.errors()[:3],
        ) from None

    # ensure the (client-created, offline) session exists
    session = db.get(progress.PracticeSession, payload.session.id)
    if session is None:
        try:
            with db.begin_nested():
                session = progress.start_session(
                    db,
                    user,
                    mode=payload.session.mode,
                    level_id=payload.session.level_id,
                    node_id=payload.session.node_id,
                    session_id=payload.session.id,
                    source="offline",
                    # Same tenant scoping as the online route (D-105).
                    ctx=ctx,
                )
        except IntegrityError as exc:
            raise AppError(
                409, "session_conflict", "Session id already in use"
            ) from exc
    elif session.user_id != user.id:
        # never leak another user's session
        raise AppError(404, "not_found", "Session not found")

    attempt, _session, was_duplicate = progress.answer_question(
        db,
        user,
        session.id,
        question_id=payload.question_id,
        given=payload.answer_raw,
        time_spent_ms=payload.time_spent_ms or 0,
        event_id=ev.event_id,
        answered_at=ev.client_timestamp,
        source="offline",
    )
    detail: dict = {
        "session_id": str(session.id),
        "attempt_id": str(attempt.id),
        "attempt_duplicate": bool(was_duplicate),
        "completed": False,
    }

    if payload.session.complete:
        # Server decides completion — same engine as the online API.
        try:
            result = progress.complete_session(db, user, session.id)
        except AppError as exc:
            # attempt already committed; completion criteria unmet
            detail["completion_error"] = exc.code
        else:
            rewards = result.get("rewards") or {}
            detail["completed"] = True
            detail["rewards"] = {
                "xp_awarded": (
                    rewards["xp"].delta if rewards.get("xp") else 0
                ),
                "coin_awarded": (
                    rewards["coin"].delta if rewards.get("coin") else 0
                ),
                "duplicate": bool(rewards.get("duplicate")),
            }
            detail["new_badges"] = list(result.get("new_badges") or [])
            progress_row = result.get("progress")
            detail["level_completed"] = bool(
                progress_row and progress_row.status == "completed"
            )
    return detail


# ---------------------------------------------------------------------------
# PREFERENCE — small allowlist, validated server-side (D-037)
# ---------------------------------------------------------------------------


def _handle_preference(db: Session, user: User, ev) -> dict:
    try:
        pref = PreferencePayload.model_validate(ev.payload)
    except ValidationError as exc:
        raise AppError(
            400, "invalid_payload", "Invalid PREFERENCE payload",
            details=exc.errors()[:3],
        ) from None

    applied: list[str] = []
    if pref.timezone is not None:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(pref.timezone)
        except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
            raise AppError(
                400, "invalid_timezone", "Unknown timezone"
            ) from exc
        user.timezone = pref.timezone
        applied.append("timezone")

    if pref.preferred_language is not None:
        if not _LANGUAGE_RE.fullmatch(pref.preferred_language):
            raise AppError(
                400, "invalid_language", "Unsupported language tag"
            )
        user.preferred_language = pref.preferred_language
        applied.append("preferred_language")

    if pref.settings is not None:
        merged = dict(user.settings or {})
        merged.update(pref.settings)
        user.settings = merged
        applied.append("settings")

    if not applied:
        raise AppError(
            400, "invalid_payload", "No preference fields present"
        )
    db.flush()
    return {"applied": applied}


# ---------------------------------------------------------------------------
# Read APIs: status + changes
# ---------------------------------------------------------------------------


def status_payload(db: Session, user: User) -> dict:
    counts = dict(
        db.execute(
            select(SyncEvent.status, func.count())
            .where(SyncEvent.user_id == user.id)
            .group_by(SyncEvent.status)
        ).all()
    )
    states = db.execute(
        select(SyncState)
        .where(SyncState.user_id == user.id)
        .order_by(SyncState.device_id)
    ).scalars()
    return {
        "server_time": _now().isoformat(),
        "counts": {
            key: int(counts.get(key, 0))
            for key in ("received", "processed", "rejected", "quarantined")
        },
        "devices": [
            {
                "device_id": state.device_id,
                "last_seq": int(state.last_seq or 0),
                "last_sync_at": _iso(state.last_sync_at),
                "server_watermark": _iso(state.server_watermark),
            }
            for state in states
        ],
    }


def changes_payload(
    db: Session, user: User, since: str | None, organization_id=None
) -> dict:
    """Full per-user state (D-037): tiny payload, always consistent.

    `since` is the client's last watermark — echoed for audit; deltas
    are a later optimisation if payloads ever grow.
    """
    from app.modules.gamification import service as gamification
    from app.modules.progress.service import levels_payload

    levels = levels_payload(db, user, organization_id)
    unlocked = [
        level["id"] for level in levels if level.get("unlocked")
    ]

    # Narrowed to the active tenant (D-114). This is a version list, so it
    # disclosed the ids and versions of every other school's content too.
    if organization_id is None:
        node_scope = ContentNode.organization_id.is_(None)
        question_scope = Question.organization_id.is_(None)
    else:
        node_scope = ContentNode.organization_id.is_(None) | (
            ContentNode.organization_id == organization_id
        )
        question_scope = Question.organization_id.is_(None) | (
            Question.organization_id == organization_id
        )

    nodes = db.execute(
        select(ContentNode.id, ContentNode.content_version)
        .where(
            ContentNode.status == "published",
            ContentNode.deleted_at.is_(None),
            node_scope,
        )
        .order_by(ContentNode.id)
    ).all()
    questions = db.execute(
        select(Question.id, Question.content_version)
        .where(
            Question.status == "published",
            Question.deleted_at.is_(None),
            question_scope,
        )
        .order_by(Question.id)
    ).all()

    server_time = _now()
    return {
        "server_time": server_time.isoformat(),
        "watermark": server_time.isoformat(),
        "since": since,
        "levels": levels,
        "unlocked_level_ids": unlocked,
        "rewards": gamification.rewards_payload(
            db, user, organization_id
        ),
        "content_versions": {
            "nodes": [
                {"id": str(row.id), "content_version": row.content_version}
                for row in nodes
            ],
            "questions": [
                {"id": str(row.id), "content_version": row.content_version}
                for row in questions
            ],
        },
    }
