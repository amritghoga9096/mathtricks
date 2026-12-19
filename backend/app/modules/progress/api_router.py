"""App-facing progress API — sessions, answers, unlocks (Phase 7).

Server-authoritative: correctness and completion are computed here;
clients only submit answers (D-029/D-030).
"""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.ratelimit import rate_limit_dependency
from app.db.models.progress import Attempt, PracticeSession, UserLevelProgress
from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user, get_request_context
from app.modules.progress import service

router = APIRouter(prefix="/api/v1/progress", tags=["progress"])


class StartSessionIn(BaseModel):
    mode: str
    level_id: uuid.UUID | None = None
    node_id: uuid.UUID | None = None


class AnswerIn(BaseModel):
    question_id: uuid.UUID
    # raw answer: letter/option text, number, bool, or {"option_keys": [...]}
    # extra fields (e.g. a forged is_correct) are ignored by Pydantic
    answer: Any
    time_spent_ms: int = 0
    event_id: uuid.UUID | None = None
    answered_at: datetime | None = None


def _session_payload(session: PracticeSession) -> dict:
    return {
        "id": str(session.id),
        "mode": session.mode,
        "level_id": str(session.level_id) if session.level_id else None,
        "node_id": str(session.node_id) if session.node_id else None,
        "status": session.status,
        "total_questions": session.total_questions,
        "answered": session.answered,
        "correct_count": session.correct_count,
        "score": session.score,
        "started_at": session.started_at.isoformat(),
        "ended_at": session.ended_at.isoformat() if session.ended_at else None,
        "duration_ms": session.duration_ms,
    }


def _attempt_payload(attempt: Attempt) -> dict:
    return {
        "id": str(attempt.id),
        "event_id": str(attempt.event_id),
        "question_id": str(attempt.question_id),
        "answer_given": attempt.answer_given,
        "is_correct": attempt.is_correct,
        "time_spent_ms": attempt.time_spent_ms,
        "content_version": attempt.content_version,
    }


def _progress_payload(row: UserLevelProgress | None) -> dict | None:
    if row is None:
        return None
    return {
        "level_id": str(row.level_id),
        "status": row.status,
        "attempts_count": row.attempts_count,
        "best_score": row.best_score,
        "best_accuracy_pct": row.best_accuracy_pct,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        "confirmed": row.confirmed,
    }


@router.get("/levels")
def levels(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    """Published levels in the active tenant, with unlock/completion state.

    The tenant comes from the request (D-114). It used to be absent entirely,
    so this listed every published level in the database.
    """
    return service.levels_payload(
        db, user, getattr(request.state, "organization_id", None)
    )


ad_unlock_limiter = rate_limit_dependency(
    "level_ad_unlock", limit=30, window_seconds=3600
)


@router.post("/levels/{level_id}/ad-unlock")
def ad_unlock(
    level_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _limit: None = Depends(ad_unlock_limiter),
) -> dict:
    """Unlock a level by watching a rewarded ad (D-169). Idempotent."""
    from app.modules.audit.service import write_audit
    from app.modules.progress import service

    result = service.ad_unlock_level(
        db, user, level_id, getattr(request.state, "organization_id", None)
    )
    write_audit(
        actor_user_id=str(user.id),
        action="level.ad_unlock",
        entity_type="level",
        entity_id=str(level_id),
    )
    return result


@router.post("/sessions", status_code=201)
def start_session(
    payload: StartSessionIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    session = service.start_session(
        db,
        user,
        mode=payload.mode,
        level_id=payload.level_id,
        node_id=payload.node_id,
        ctx=get_request_context(request),
    )
    return _session_payload(session)


@router.get("/sessions/{session_id}")
def session_detail(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    from app.modules.progress import repositories as repo

    session = repo.get_session(db, session_id)
    if session is None or session.user_id != user.id:
        raise AppError(404, "not_found", "Session not found")
    attempts = repo.session_attempts(db, session.id)
    return {
        **_session_payload(session),
        "attempts": [_attempt_payload(a) for a in attempts],
    }


@router.get("/sessions/{session_id}/questions")
def session_questions(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    """The session's question set, in a stable order (D-169).

    The same scope + selection the session was created with (descendants
    of the anchor node, oldest first, capped at total_questions), so a
    resume shows the same questions in the same order.
    """
    from app.modules.content.api_router import _question_payload
    from app.modules.progress import repositories as repo

    session = repo.get_session(db, session_id)
    if session is None or session.user_id != user.id:
        raise AppError(404, "not_found", "Session not found")
    scope = repo.descendant_node_ids(db, session.node_id)
    available = repo.published_questions_in(
        db, scope, organization_id=session.organization_id
    )
    ordered = sorted(available, key=lambda q: (q.created_at, str(q.id)))
    selected = ordered[: max(session.total_questions, 0)]
    return [_question_payload(q) for q in selected]


@router.post("/sessions/{session_id}/answer")
def submit_answer(
    session_id: uuid.UUID,
    payload: AnswerIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    attempt, session, duplicate = service.answer_question(
        db,
        user,
        session_id,
        question_id=payload.question_id,
        given=payload.answer,
        time_spent_ms=payload.time_spent_ms,
        event_id=payload.event_id,
        answered_at=payload.answered_at,
    )
    return {
        "duplicate": duplicate,
        "attempt": _attempt_payload(attempt),
        "session": _session_payload(session),
    }


@router.post("/sessions/{session_id}/complete")
def complete(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    result = service.complete_session(db, user, session_id)
    rewards = result.get("rewards") or {}
    return {
        "session": _session_payload(result["session"]),
        "progress": _progress_payload(result["progress"]),
        "newly_unlocked": result["newly_unlocked"],
        "rewards": {
            "xp_awarded": (
                rewards["xp"].delta if rewards.get("xp") else 0
            ),
            "coin_awarded": (
                rewards["coin"].delta if rewards.get("coin") else 0
            ),
            "duplicate": bool(rewards.get("duplicate")),
        },
        "new_badges": result.get("new_badges") or [],
    }


@router.post("/sessions/{session_id}/abandon")
def abandon(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    session = service.abandon_session(db, user, session_id)
    return _session_payload(session)
