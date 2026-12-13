"""Transactional email outbox + account-completion pages (Phase 16, D-063).

Focus: mail never blocks or breaks a request, failures retry with backoff,
and the reset/verify links actually lead somewhere.
"""

import uuid
from datetime import timedelta

from sqlalchemy import delete, func, select

from app.core.security import hash_opaque_token, hash_password
from app.db.models.auth import AuthToken
from app.db.models.email_outbox import EmailOutbox
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from app.modules.email import outbox
from tests.conftest import requires_db

pytestmark = requires_db

PASSWORD = "Str0ng-Passw0rd!"


class RecordingSender:
    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []

    def send(self, *, to: str, subject: str, body: str) -> None:
        self.sent.append({"to": to, "subject": subject, "body": body})


class FailingSender:
    def __init__(self) -> None:
        self.calls = 0

    def send(self, *, to: str, subject: str, body: str) -> None:
        self.calls += 1
        raise RuntimeError("smtp unreachable")


def _cleanup(*, email: str | None = None) -> None:
    db = SessionLocal()
    try:
        if email:
            user = db.execute(
                select(User).where(User.email == email)
            ).scalar_one_or_none()
            if user is not None:
                db.execute(
                    delete(AuthToken).where(AuthToken.user_id == user.id)
                )
                db.delete(user)
        db.execute(
            delete(EmailOutbox).where(
                EmailOutbox.to_email.like("outbox-%@example.com")
            )
        )
        db.commit()
    finally:
        db.close()


def _make_user(email: str, password: str = PASSWORD) -> uuid.UUID:
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, email)
        if user is None:
            user = repo.create_user(
                db,
                email=email,
                password_hash=hash_password(password),
                display_name=email.split("@")[0],
                email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key="student")
            db.commit()
        return user.id
    finally:
        db.close()


def _purge_due_rows() -> None:
    """Remove every other queued row before a drain test.

    `drain()` is deliberately global — it exists to pick up whatever is due —
    so a test that leaves a queued row behind (invitations, contact form) can
    steal the drain's `limit` slot. Isolation belongs on this side: assert
    exactly what this test queued, not what the rest of the suite left lying
    around.
    """
    db = SessionLocal()
    try:
        db.execute(delete(EmailOutbox).where(EmailOutbox.status == "queued"))
        db.commit()
    finally:
        db.close()


def _enqueue_clean_row(*, status: str = "queued", attempts: int = 0):
    _purge_due_rows()
    db = SessionLocal()
    try:
        row = outbox.enqueue(
            db,
            to="outbox-target@example.com",
            subject="Outbox test",
            body="Body",
            template_key="test",
        )
        row.status = status
        row.attempts = attempts
        db.commit()
        return row.id
    finally:
        db.close()


def _get(email_id) -> EmailOutbox:
    db = SessionLocal()
    try:
        return db.execute(
            select(EmailOutbox).where(EmailOutbox.id == email_id)
        ).scalar_one()
    finally:
        db.close()


# --------------------------------------------------------------------------
# Enqueue semantics
# --------------------------------------------------------------------------


def test_enqueue_is_part_of_the_callers_transaction():
    """A rolled-back request leaves no email behind."""
    db = SessionLocal()
    try:
        outbox.enqueue(
            db, to="outbox-rollback@example.com", subject="S", body="B"
        )
        db.rollback()
    finally:
        db.close()

    db = SessionLocal()
    try:
        count = db.execute(
            select(func.count())
            .select_from(EmailOutbox)
            .where(EmailOutbox.to_email == "outbox-rollback@example.com")
        ).scalar_one()
        assert count == 0
    finally:
        db.close()


def test_forgot_password_survives_smtp_outage(client, monkeypatch):
    """The blocker regression: a broken SMTP must not fail the request."""
    email = f"outbox-forgot-{uuid.uuid4().hex[:8]}@example.com"
    _make_user(email)

    def boom():
        raise RuntimeError("smtp down")

    monkeypatch.setattr("app.modules.email.outbox.get_email_sender", boom)
    resp = client.post("/api/v1/auth/password/forgot", json={"email": email})
    assert resp.status_code == 200, resp.text

    db = SessionLocal()
    try:
        row = db.execute(
            select(EmailOutbox).where(EmailOutbox.to_email == email)
        ).scalar_one()
        assert row.template_key == "password_reset"
        assert row.status == "queued"
        # The link in the queued mail points at a page this app serves.
        assert "/reset-password?token=" in row.body_text
        assert "localhost:5173" not in row.body_text
        db.execute(delete(EmailOutbox).where(EmailOutbox.to_email == email))
        db.commit()
    finally:
        db.close()
    _cleanup(email=email)


def test_forgot_password_enqueues_instead_of_sending(client, monkeypatch):
    email = f"outbox-enqueue-{uuid.uuid4().hex[:8]}@example.com"
    _make_user(email)
    sender = RecordingSender()
    monkeypatch.setattr(
        "app.modules.email.outbox.get_email_sender", lambda: sender
    )

    resp = client.post("/api/v1/auth/password/forgot", json={"email": email})
    assert resp.status_code == 200
    # Nothing was sent inline — the durable row is the record.
    assert sender.sent == []

    db = SessionLocal()
    try:
        row = db.execute(
            select(EmailOutbox).where(EmailOutbox.to_email == email)
        ).scalar_one()
        assert row.status == "queued"
        db.execute(delete(EmailOutbox).where(EmailOutbox.to_email == email))
        db.commit()
    finally:
        db.close()
    _cleanup(email=email)


# --------------------------------------------------------------------------
# Drain behaviour
# --------------------------------------------------------------------------


def test_drain_sends_due_email():
    email_id = _enqueue_clean_row()
    sender = RecordingSender()
    summary = outbox.drain(limit=10, sender_factory=lambda: sender)

    assert summary["sent"] >= 1
    row = _get(email_id)
    assert row.status == "sent"
    assert row.attempts == 1
    assert row.sent_at is not None
    assert row.last_error is None
    _cleanup()


def test_drain_failure_schedules_backoff():
    email_id = _enqueue_clean_row()
    failing = FailingSender()
    outbox.drain(limit=10, sender_factory=lambda: failing)

    row = _get(email_id)
    assert row.status == "queued"  # retried later, not dropped
    assert row.attempts == 1
    assert "smtp unreachable" in (row.last_error or "")
    assert row.next_attempt_at is not None
    _cleanup()


def test_drain_backs_off_before_retrying():
    """A row scheduled in the future is not due yet."""
    email_id = _enqueue_clean_row()
    db = SessionLocal()
    try:
        row = db.execute(
            select(EmailOutbox).where(EmailOutbox.id == email_id)
        ).scalar_one()
        row.next_attempt_at = func.now() + timedelta(minutes=30)
        db.commit()
    finally:
        db.close()

    sender = RecordingSender()
    outbox.drain(limit=10, sender_factory=lambda: sender)
    assert _get(email_id).status == "queued"
    _cleanup()


def test_drain_gives_up_after_max_attempts():
    email_id = _enqueue_clean_row(attempts=outbox.MAX_ATTEMPTS - 1)
    failing = FailingSender()
    outbox.drain(limit=10, sender_factory=lambda: failing)

    row = _get(email_id)
    assert row.status == "failed"
    assert row.attempts == outbox.MAX_ATTEMPTS
    _cleanup()


def test_drain_ignores_rows_over_the_attempt_cap():
    email_id = _enqueue_clean_row(attempts=outbox.MAX_ATTEMPTS)
    sender = RecordingSender()
    outbox.drain(limit=10, sender_factory=lambda: sender)
    assert _get(email_id).status == "queued"
    assert sender.sent == []
    _cleanup()


def test_backoff_grows_and_caps():
    assert outbox.backoff_for(1) < outbox.backoff_for(3)
    assert outbox.backoff_for(9) == outbox.backoff_for(99)


def test_retry_now_clears_backoff():
    email_id = _enqueue_clean_row(status="failed", attempts=3)
    db = SessionLocal()
    try:
        assert outbox.retry_now(db, email_id) is True
    finally:
        db.close()

    row = _get(email_id)
    assert row.status == "queued"
    assert row.attempts == 0
    assert row.next_attempt_at is None
    assert row.last_error is None
    _cleanup()


# --------------------------------------------------------------------------
# Account-completion pages
# --------------------------------------------------------------------------


def _reset_token_for(user_id: uuid.UUID) -> str:
    """Create a real reset token and return its raw value."""
    db = SessionLocal()
    try:
        from datetime import datetime, timezone

        raw = uuid.uuid4().hex + uuid.uuid4().hex
        repo.create_auth_token(
            db,
            user_id=user_id,
            purpose="password_reset",
            token_hash=hash_opaque_token(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.commit()
        return raw
    finally:
        db.close()


def test_reset_page_renders_form(client):
    resp = client.get("/reset-password?token=abc123def456")
    assert resp.status_code == 200
    assert "Choose a new password" in resp.text
    assert 'name="password"' in resp.text
    # Account pages must never be indexed or leak the token into markup
    # outside the form field.
    assert "noindex" in resp.text


def test_reset_page_without_token_explains_itself(client):
    resp = client.get("/reset-password")
    assert resp.status_code == 400
    assert "incomplete" in resp.text


def test_reset_flow_changes_the_password(client):
    email = f"outbox-reset-{uuid.uuid4().hex[:8]}@example.com"
    user_id = _make_user(email)
    token = _reset_token_for(user_id)
    new_password = "Brand-New-Passw0rd!"

    resp = client.post(
        "/reset-password",
        data={"token": token, "password": new_password, "confirm": new_password},
    )
    assert resp.status_code == 200
    assert "Password updated" in resp.text

    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": new_password}
    )
    assert login.status_code == 200, login.text

    # The token is single-use.
    again = client.post(
        "/reset-password",
        data={"token": token, "password": new_password, "confirm": new_password},
    )
    assert again.status_code == 400
    assert "invalid or expired" in again.text
    _cleanup(email=email)


def test_reset_rejects_weak_and_mismatched_passwords(client):
    email = f"outbox-weak-{uuid.uuid4().hex[:8]}@example.com"
    user_id = _make_user(email)
    token = _reset_token_for(user_id)

    weak = client.post(
        "/reset-password",
        data={"token": token, "password": "12345678", "confirm": "12345678"},
    )
    assert weak.status_code == 400
    assert "only digits" in weak.text

    mismatch = client.post(
        "/reset-password",
        data={"token": token, "password": "Val1d-Passw0rd", "confirm": "Other"},
    )
    assert mismatch.status_code == 400
    assert "must match" in mismatch.text
    _cleanup(email=email)


def test_bad_token_shows_honest_error(client):
    resp = client.post(
        "/reset-password",
        data={
            "token": "not-a-real-token-at-all",
            "password": "Val1d-Passw0rd",
            "confirm": "Val1d-Passw0rd",
        },
    )
    assert resp.status_code == 400
    assert "invalid or expired" in resp.text


def test_verify_email_page_confirms_account(client):
    """D-138: the link renders a button; the button redeems the token.

    This test used to assert the opposite — that a plain GET verified the
    account — which is precisely the behaviour that let a mail scanner spend
    the token before the recipient clicked. The flow is now two steps, so the
    test is three: the GET changes nothing, the POST verifies, a replay fails.
    """
    email = f"outbox-verify-{uuid.uuid4().hex[:8]}@example.com"
    user_id = _make_user(email)

    db = SessionLocal()
    try:
        from datetime import datetime, timezone

        raw = uuid.uuid4().hex + uuid.uuid4().hex
        repo.create_auth_token(
            db,
            user_id=user_id,
            purpose="email_verify",
            token_hash=hash_opaque_token(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        user = repo.get_user_by_id(db, user_id)
        user.email_verified_at = None
        db.commit()
    finally:
        db.close()

    # 1. Fetching the link — what a mail scanner does — must not verify anyone.
    landing = client.get(f"/verify-email?token={raw}")
    assert landing.status_code == 200
    assert "Confirm my email" in landing.text
    db = SessionLocal()
    try:
        assert repo.get_user_by_id(db, user_id).email_verified_at is None, (
            "a plain GET verified the account"
        )
    finally:
        db.close()

    # 2. The person presses the button.
    resp = client.post("/verify-email", data={"token": raw})
    assert resp.status_code == 200
    assert "Email verified" in resp.text

    db = SessionLocal()
    try:
        user = repo.get_user_by_id(db, user_id)
        assert user.email_verified_at is not None
    finally:
        db.close()

    # 3. Replay: consumed, honest message.
    again = client.post("/verify-email", data={"token": raw})
    assert again.status_code == 400
    assert "invalid or expired" in again.text
    _cleanup(email=email)


def test_verify_page_without_token(client):
    resp = client.get("/verify-email")
    assert resp.status_code == 400
    assert "incomplete" in resp.text
