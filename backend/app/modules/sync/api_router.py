"""Sync API (Phase 9): batch ingest, status, changes — D-036."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user, get_request_context
from app.modules.sync import service
from app.modules.sync.schemas import SyncBatchIn

router = APIRouter(prefix="/api/v1/sync", tags=["sync"])


@router.post("/events")
def post_events(
    body: SyncBatchIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Drain a device's event queue. Idempotent per event_id;
    per-event results — one bad event never fails the batch.

    The request context is threaded through to `start_session` (D-105). Without
    it the offline path resolved `level_id`/`node_id` with no tenant, which
    matches only *platform* content — so a school's own level was `not_found`
    offline while the identical call succeeded online, and the failure surfaced
    as a per-event `rejected` the app shows as "couldn't sync".
    """
    return service.ingest_batch(db, user, body, get_request_context(request))


@router.get("/status")
def get_status(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Server watermark + per-device last_seq + event counts."""
    return service.status_payload(db, user)


@router.get("/changes")
def get_changes(
    request: Request,
    since: str | None = Query(
        default=None,
        description="client's last watermark (echoed; full state returned)",
    ),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Server truth for the client: progress, unlocks, rewards,
    content versions (full per-user snapshot, D-037)."""
    return service.changes_payload(
        db, user, since, getattr(request.state, "organization_id", None)
    )
