"""Transactional email outbox (Phase 16, D-063).

Two halves:

- ``enqueue`` — called inside a request transaction. It only inserts a
  row; SMTP is never touched on the request path. Because the insert shares
  the caller's transaction, a mail and the token it carries commit (or roll
  back) together.
- ``drain`` — called by a worker (Celery beat) or a script. It claims due
  rows with ``FOR UPDATE SKIP LOCKED`` (safe to run concurrently), sends
  them with the pluggable sender, and records the outcome with exponential
  backoff.

Backoff: 1m → 5m → 15m → 1h → 6h, then a row is marked ``failed`` after
``MAX_ATTEMPTS`` so it shows up in ``/admin/outbox`` instead of retrying
forever.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.db.models.email_outbox import EmailOutbox
from app.db.session import SessionLocal
from app.modules.email.sender import get_email_sender

logger = logging.getLogger("app.email.outbox")

MAX_ATTEMPTS = 5
# Indexed by attempt number (1-based); the last value repeats.
_BACKOFF_MINUTES = (1, 5, 15, 60, 360)


def backoff_for(attempts: int) -> timedelta:
    index = min(max(attempts, 1), len(_BACKOFF_MINUTES)) - 1
    return timedelta(minutes=_BACKOFF_MINUTES[index])


def enqueue(
    db: Session,
    *,
    to: str,
    subject: str,
    body: str,
    template_key: str = "generic",
) -> EmailOutbox:
    """Add an email to the caller's transaction. The caller commits."""
    row = EmailOutbox(
        to_email=to,
        subject=subject,
        body_text=body,
        template_key=template_key,
        status="queued",
        attempts=0,
        next_attempt_at=None,  # null ⇒ due immediately
    )
    db.add(row)
    return row


# A row claimed as `sending` whose process died is indistinguishable, from the
# database alone, from one that is being sent right now. `updated_at` does not
# exist on this table, so age is the only signal available — and a claim older
# than this window is not a live send by any reading of the code below (the
# claim is committed, SMTP runs, and the row is updated in the same call).
STALE_CLAIM_MINUTES = 15


def _recover_stale_claims(db) -> int:
    """Return orphaned `sending` rows to the queue. Returns how many.

    **The defect (D-109).** `drain` commits `status="sending"` *before* calling
    the sender, and only the `except` arm puts the row back:

    ```python
    row.status = "sending"; row.attempts += 1; db.commit()
    try:
        sender.send(...)
    except Exception:
        row.status = "queued"   # <- never runs if the process dies
    ```

    `os._exit`, a SIGKILL, a container eviction or a worker restart during the
    SMTP call skips that arm, and the row stays `sending` forever: `drain`
    only selects `queued`/`failed`, so it is never picked up again. The admin
    retry button does not rescue it either — it lists the row under the
    `sending` filter but never resets a live send.

    For a verification or password-reset mail this is a user locked out with no
    error anywhere. Fixed by ageing the claim out. Deliberately **not** fixed by
    adding a heartbeat column for this one state: the window only has to be
    longer than the slowest SMTP call, and 15 minutes is comfortably past that.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=STALE_CLAIM_MINUTES)
    result = db.execute(
        update(EmailOutbox)
        .where(
            EmailOutbox.status == "sending",
            EmailOutbox.created_at < cutoff,
        )
        .values(status="queued", next_attempt_at=None)
        .execution_options(synchronize_session=False)
    )
    return int(result.rowcount or 0)


def _due_filter(now_sql):
    return or_(
        EmailOutbox.next_attempt_at.is_(None),
        EmailOutbox.next_attempt_at <= now_sql,
    )


def drain(limit: int = 50, *, sender_factory=get_email_sender) -> dict[str, int]:
    """Send up to ``limit`` due emails. Returns a small summary."""
    summary = {"sent": 0, "failed": 0, "skipped": 0, "recovered": 0}

    # Requeue anything orphaned by a dead process before claiming new work, so
    # a single crash cannot permanently strand a user's verification mail.
    recovery_db = SessionLocal()
    try:
        summary["recovered"] = _recover_stale_claims(recovery_db)
        recovery_db.commit()
    except Exception:  # noqa: BLE001 — recovery must not stop the drain
        recovery_db.rollback()
        logger.exception("outbox_stale_recovery_failed")
    finally:
        recovery_db.close()

    sender = None

    # Claim + send in short transactions so one slow SMTP call does not hold
    # locks. SKIP LOCKED keeps concurrent workers from double-sending.
    db = SessionLocal()
    try:
        ids = [
            email_id
            for email_id in db.execute(
                select(EmailOutbox.id)
                .where(
                    EmailOutbox.status.in_(("queued", "failed")),
                    EmailOutbox.attempts < MAX_ATTEMPTS,
                    _due_filter(func.now()),
                )
                .order_by(EmailOutbox.created_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            .scalars()
            .all()
        ]
        db.rollback()  # release the claim; the update below re-checks state
    finally:
        db.close()

    for email_id in ids:
        db = SessionLocal()
        try:
            row = db.execute(
                select(EmailOutbox)
                .where(EmailOutbox.id == email_id)
                .with_for_update(skip_locked=True)
            ).scalar_one_or_none()
            if row is None or row.status not in ("queued", "failed"):
                db.rollback()
                summary["skipped"] += 1
                continue
            if row.attempts >= MAX_ATTEMPTS:
                db.rollback()
                summary["skipped"] += 1
                continue

            row.status = "sending"
            row.attempts += 1
            db.commit()

            try:
                if sender is None:
                    sender = sender_factory()
                sender.send(
                    to=row.to_email,
                    subject=row.subject,
                    body=row.body_text,
                )
            except Exception as error:  # noqa: BLE001 — recorded, then retried
                row.status = (
                    "failed" if row.attempts >= MAX_ATTEMPTS else "queued"
                )
                row.last_error = f"{type(error).__name__}: {error}"[:500]
                row.next_attempt_at = func.now() + backoff_for(row.attempts)
                db.commit()
                summary["failed"] += 1
                logger.warning(
                    "outbox_send_failed id=%s attempts=%s error=%s",
                    row.id,
                    row.attempts,
                    type(error).__name__,
                )
            else:
                row.status = "sent"
                row.sent_at = func.now()
                row.last_error = None
                db.commit()
                summary["sent"] += 1
        except Exception:  # noqa: BLE001 — one bad row must not stop the run
            db.rollback()
            logger.exception("outbox_drain_row_failed id=%s", email_id)
            summary["failed"] += 1
        finally:
            db.close()

    return summary


def retry_now(db: Session, email_id) -> bool:
    """Clear backoff on a failed row so the next drain picks it up."""
    row = db.execute(
        select(EmailOutbox).where(EmailOutbox.id == email_id)
    ).scalar_one_or_none()
    if row is None:
        return False
    if row.status == "sent":
        return False
    row.status = "queued"
    row.next_attempt_at = None
    row.attempts = 0
    row.last_error = None
    db.commit()
    return True
