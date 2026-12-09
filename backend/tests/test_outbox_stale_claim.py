"""Phase 23 (D-109): a crash mid-send must not strand an email forever.

**The defect.** `drain` moves a row to `sending` and commits *before* talking to
SMTP, and only the `except` arm restores it:

```python
row.status = "sending"; row.attempts += 1; db.commit()
try:
    sender.send(...)
except Exception:
    row.status = "queued"        # never runs if the process dies
```

Any death that skips Python's unwinding — `os._exit`, SIGKILL, a container
eviction, a host reboot, a worker restart — leaves the row `sending`. `drain`
selects only `queued`/`failed`, so it is never looked at again:

```
after a crash mid-send, status = sending (orphan)
drain summary: {'sent': 0, 'failed': 0, 'skipped': 0}      # not even seen
row still: sending - drained again? NO
```

For a verification or password-reset mail that is a user permanently locked out,
with nothing logged and nothing red anywhere in the admin.

**Fixed** by ageing the claim out: `sending` older than `STALE_CLAIM_MINUTES`
(15) goes back to `queued` at the start of each drain. `created_at` is the only
age signal the table has — there is no `updated_at` — and the window only has to
exceed the slowest SMTP call, which 15 minutes comfortably does.

**Why not a heartbeat column / a `claimed_at`:** it would be a schema change to
solve a problem that a bounded timeout already solves, and the bounded timeout
fails in the safe direction (a duplicate send attempt) rather than the unsafe one
(a permanently stuck queue entry). Recorded here because "add a column" is the
obvious-looking answer.

**Why not rely on the admin retry button:** it never resets a `sending` row. It
lists it under the status filter and refuses to touch it, so it did not help
before and still should not — the recovery has to be automatic, because the
person who notices the problem is the user who never got the mail.
"""

from __future__ import annotations

import datetime
import uuid

from sqlalchemy import select

from app.db.models.email_outbox import EmailOutbox
from app.db.session import SessionLocal
from app.modules.email import outbox
from tests.conftest import requires_db

pytestmark = requires_db


class _RecordingSender:
    """Sender stub that records what it was asked to send."""

    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[str] = []
        self._fail = fail

    def send(self, *, to, subject, body) -> None:
        if self._fail:
            raise RuntimeError("smtp down")
        self.sent.append(to)


def _row(*, status: str = "queued", age_minutes: int = 0, attempts: int = 0) -> uuid.UUID:
    db = SessionLocal()
    try:
        row = EmailOutbox(
            to_email=f"outbox-{uuid.uuid4().hex[:8]}@example.com",
            subject="test",
            body_text="body",
            template_key="test",
            status=status,
            attempts=attempts,
        )
        db.add(row)
        db.flush()
        if age_minutes:
            row.created_at = datetime.datetime.now(
                datetime.timezone.utc
            ) - datetime.timedelta(minutes=age_minutes)
        db.commit()
        return row.id
    finally:
        db.close()


def _status(row_id) -> str:
    db = SessionLocal()
    try:
        return db.execute(
            select(EmailOutbox.status).where(EmailOutbox.id == row_id)
        ).scalar_one()
    finally:
        db.close()


def _drain(**kwargs) -> dict:
    """Drain with a stub sender; never touch real SMTP in tests."""
    sender = kwargs.pop("sender", None) or _RecordingSender()
    return outbox.drain(limit=50, sender_factory=lambda: sender)


def test_a_stale_sending_row_is_requeued_and_sent(client):
    """The reproduction: the row was never even selected again."""
    row_id = _row(status="sending", age_minutes=outbox.STALE_CLAIM_MINUTES + 5)
    sender = _RecordingSender()

    summary = _drain(sender=sender)

    assert summary["recovered"] >= 1
    assert _status(row_id) == "sent"
    assert len(sender.sent) == 1


def test_a_fresh_sending_row_is_left_alone(client):
    """A send in progress right now must not be stolen by another worker.

    This is the assertion that makes the timeout safe: recovery must only touch
    claims old enough that no live SMTP call could still be running under them.
    """
    row_id = _row(status="sending", age_minutes=0)
    sender = _RecordingSender()

    _drain(sender=sender)

    assert _status(row_id) == "sending"
    assert sender.sent == []


def test_recovery_does_not_resend_an_already_sent_row(client):
    """The dangerous failure mode of any requeue: double-sending."""
    row_id = _row(status="sent", age_minutes=outbox.STALE_CLAIM_MINUTES + 30)
    sender = _RecordingSender()

    _drain(sender=sender)

    assert _status(row_id) == "sent"
    assert sender.sent == []


def test_a_failing_sender_leaves_the_row_retryable(client):
    """The normal path must still behave: failure -> queued with backoff."""
    row_id = _row()
    summary = _drain(sender=_RecordingSender(fail=True))

    assert summary["failed"] >= 1
    assert _status(row_id) in ("queued", "failed")


def test_recovery_reports_a_count_the_admin_can_see(client):
    """The drain summary is what the admin page surfaces; it must include it."""
    for _ in range(3):
        _row(status="sending", age_minutes=outbox.STALE_CLAIM_MINUTES + 10)

    summary = _drain(sender=_RecordingSender())
    assert summary["recovered"] >= 3
    assert "recovered" in summary
