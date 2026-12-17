"""D-147: account lockout backoff + owner notification.

Two halves:

- The escalation policy itself, with a fake clock (`ratelimit.time` is the
  module's own import, so patching it moves every window in the module and
  nothing else). A real-clock version of the escalation test would sleep for
  two minutes or prove nothing.
- The route-level consequence: six failed logins queue exactly one email to
  the account owner, a seventh inside the cooldown queues nothing, a ghost
  account queues nothing, and a notifier that blows up still returns 429.

Discriminators (both directions):
- Backoff removed -> `test_tripped_window_escalates_the_next_one` fails.
- Notification wiring removed -> `test_failed_logins_email_the_owner_once`
  fails (no outbox row).

D-144/145 restoration lesson: probes restore from file copies, never
`git checkout --`.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core import ratelimit
from app.core.ratelimit import (
    NOTIFY_COOLDOWN_SECONDS,
    rate_limit,
)
from app.db.models.email_outbox import EmailOutbox
from tests.test_login_lockout import _login, _user


class _Clock:
    """Stand-in for the `time` module: only `ratelimit.py` uses it."""

    def __init__(self, start: float = 1_000.0) -> None:
        self.now = start

    def monotonic(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    clk = _Clock()
    monkeypatch.setattr(ratelimit, "time", clk)
    return clk


def _req() -> SimpleNamespace:
    return SimpleNamespace(client=SimpleNamespace(host="9.9.9.9"))


def _trip(limit: int = 2, window: int = 60, subject: str = "victim@example.com", **kw) -> None:
    """One request that lands past the account budget (raises 429)."""
    with pytest.raises(HTTPException) as exc:
        rate_limit(_req(), "auth_login", limit, window, subject=subject, **kw)
    assert exc.value.status_code == 429
    return exc


def test_tripped_window_escalates_the_next_one(clock) -> None:
    """After a trip, the next window is twice as long — the flat 60s is gone."""
    subject = f"esc-{uuid.uuid4().hex[:8]}@example.com"
    # limit 2: attempts 1-2 pass, attempt 3 trips and bumps locks to 1.
    for _ in range(2):
        rate_limit(_req(), "auth_login", 2, 60, subject=subject)
    _trip(subject=subject)

    # Inside the *original* 60s window nothing may reset the counter...
    clock.advance(61)  # ...but the escalated window (120s) has NOT elapsed.
    exc = _trip(subject=subject)
    assert exc.value.headers["Retry-After"] == "120", (
        "the next window must be doubled, not reset at the base 60s"
    )


def test_escalation_is_capped(clock) -> None:
    """Locks pile up, but the window stops growing at 15 minutes (900s).

    `window=300` so the clamp actually binds (300 * 2**3 = 2400 > 900), and
    `limit=5` so the IP backstop (limit x 4) never trips before the account
    key does — a lower limit would make this test measure the wrong lock.
    """
    subject = f"cap-{uuid.uuid4().hex[:8]}@example.com"
    # Each cycle: five passes, then the sixth trips and bumps the lock count;
    # advancing past any window (901s > 900s cap) resets the counters so the
    # next cycle's trip is again exactly `count == limit + 1`.
    for _ in range(10):
        for _ in range(5):
            rate_limit(_req(), "auth_login", 5, 300, subject=subject)
        _trip(limit=5, window=300, subject=subject)
        clock.advance(901)
    for _ in range(5):
        rate_limit(_req(), "auth_login", 5, 300, subject=subject)
    exc = _trip(limit=5, window=300, subject=subject)
    retry_after = int(exc.value.headers["Retry-After"])
    assert retry_after == 900, "the window must clamp at BACKOFF_MAX_WINDOW"


def test_clear_wipes_the_escalation_state_too(clock) -> None:
    """The D-127 exit (password reset) must clear the longer windows as well."""
    subject = f"clr-{uuid.uuid4().hex[:8]}@example.com"
    lock_key = f"rl:auth_login:lock:acct:{subject}"
    for _ in range(2):  # warm the budget: attempts 1-2 pass, 3 trips
        rate_limit(_req(), "auth_login", 2, 60, subject=subject)
    _trip(subject=subject)
    assert ratelimit._get_locks(lock_key, ratelimit.LOCKOUT_LOCK_SECONDS) == 1
    ratelimit.clear(subject)  # same call the verified-reset exit uses
    assert ratelimit._get_locks(lock_key, ratelimit.LOCKOUT_LOCK_SECONDS) == 0


def test_redis_clear_targets_the_new_account_shapes() -> None:
    """D-143's lesson extended: Redis `clear()` must *yield* the shapes the
    code now reads — escalation and notification-cooldown keys included."""
    shapes = set(ratelimit._redis_subject_keys("Victim@Example.com", None))
    for bucket in ("auth_login", "admin_ui_login", "auth_mfa"):
        assert f"rl:{bucket}:acct:victim@example.com" in shapes
        assert f"rl:{bucket}:lock:acct:victim@example.com" in shapes
        assert f"rl:{bucket}:notified:acct:victim@example.com" in shapes


def test_notification_fires_once_per_cooldown(clock) -> None:
    """First trip notifies; later trips in the cooldown stay silent; after
    the cooldown the next fresh trip may notify again."""
    subject = f"ntf-{uuid.uuid4().hex[:8]}@example.com"
    seen: list[str] = []
    for _ in range(2):
        rate_limit(_req(), "auth_login", 2, 60, subject=subject)
    with pytest.raises(HTTPException):
        rate_limit(
            _req(), "auth_login", 2, 60, subject=subject,
            on_account_lockout=seen.append,
        )
    # Two more trips inside the cooldown: no repeat.
    clock.advance(61)
    for _ in range(2):
        with pytest.raises(HTTPException):
            rate_limit(
                _req(), "auth_login", 2, 60, subject=subject,
                on_account_lockout=seen.append,
            )
    assert seen == [subject], "exactly one notification per cooldown"

    # Cooldown over (and every counter window with it): notify once more.
    clock.advance(NOTIFY_COOLDOWN_SECONDS + 1)
    for _ in range(2):
        rate_limit(_req(), "auth_login", 2, 60, subject=subject)
    with pytest.raises(HTTPException):
        rate_limit(
            _req(), "auth_login", 2, 60, subject=subject,
            on_account_lockout=seen.append,
        )
    assert seen == [subject, subject]


def test_a_broken_notifier_cannot_break_the_lockout(clock) -> None:
    """The hook runs inside rate_limit; if it raises, the 429 must still be
    raised — a dead SMTP costs an email, never the throttle."""
    subject = f"brk-{uuid.uuid4().hex[:8]}@example.com"

    def boom(_subject: str) -> None:
        raise RuntimeError("smtp is on fire")

    for _ in range(2):
        rate_limit(
            _req(), "auth_login", 2, 60, subject=subject,
            on_account_lockout=boom,
        )
    with pytest.raises(HTTPException) as exc:
        rate_limit(
            _req(), "auth_login", 2, 60, subject=subject,
            on_account_lockout=boom,
        )
    assert exc.value.status_code == 429


# --------------------------------------------------------------------------
# Route-level: the email actually lands in the outbox, once.
# --------------------------------------------------------------------------


def test_failed_logins_email_the_owner_once(client) -> None:
    """Six failed logins (limit 5) -> the 429 arrives with exactly one
    queued notification; a seventh inside the cooldown adds nothing."""
    _uid, email = _user()

    for _ in range(6):
        _login(client, email, "wrong-password-1")

    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        queued = [
            r
            for r in db.query(EmailOutbox).filter(EmailOutbox.to_email == email).all()
            if r.template_key == "lockout_alert"
        ]
        assert len(queued) == 1, f"expected 1 lockout email, got {len(queued)}"
        assert "forgot-password" in queued[0].body_text
    finally:
        db.close()

    # Seventh attempt: still throttled, still exactly one email (cooldown).
    _login(client, email, "wrong-password-2")
    db = SessionLocal()
    try:
        queued = [
            r
            for r in db.query(EmailOutbox).filter(EmailOutbox.to_email == email).all()
            if r.template_key == "lockout_alert"
        ]
        assert len(queued) == 1, "the cooldown must suppress repeats"
    finally:
        db.close()


def test_ghost_accounts_are_throttled_but_never_emailed(client) -> None:
    """Anti-relay: the limiter answers identically for unknown accounts, and
    no outbox row is ever created for one — the throttle must not become a
    message pump aimed at any address."""
    email = f"ghost-{uuid.uuid4().hex[:8]}@example.com"

    for _ in range(6):
        _login(client, email, "wrong-password-1")

    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        rows = db.query(EmailOutbox).filter(EmailOutbox.to_email == email).all()
        assert rows == [], "ghost accounts must never be emailed"
    finally:
        db.close()


def test_unknown_addresses_behave_like_real_ones(client) -> None:
    """No account-existence oracle through status codes: a real account and a
    ghost both end at 429 after the same number of attempts."""
    _uid, real = _user()
    ghost = f"gho2-{uuid.uuid4().hex[:8]}@example.com"

    statuses_real = [_login(client, real, "wrong-password-1").status_code for _ in range(6)]
    statuses_ghost = [_login(client, ghost, "wrong-password-1").status_code for _ in range(6)]
    assert statuses_real == statuses_ghost
    assert statuses_real[-1] == 429
