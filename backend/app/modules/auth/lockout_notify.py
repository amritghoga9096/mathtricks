"""D-147: tell the account owner when their sign-in budget trips.

Wired into the login limiters as the limiter's `on_account_lockout` hook, so
`app.core.ratelimit` never imports the email modules — core counts, this
module decides *whom* to tell and says so through the outbox (D-063: queued
on the request path, drained by a worker).

Two policies live here, both learned from the failures around them:

- **Only real accounts are emailed.** Ghost accounts are throttled on purpose
  (D-098: the limiter must not be an account-existence oracle), but emailing
  them would turn the throttle into a relay — one message per window to any
  address an attacker names. The response stays identical either way; only the
  outbox row differs, and nothing observable to the attacker changes.
- **The lookup runs inside `identity_scope`.** The login lookups do (D-140);
  outside it the tenant policies can hide the row, the notifier would read
  "no such user", and the feature would be silently dead in production while
  every test — running without the RLS role — stayed green.
"""

from __future__ import annotations

from app.core.config import get_settings
from app.modules.site.branding import branding_name


def _body() -> str:
    settings = get_settings()
    return (
        f"We throttled sign-in attempts on your {branding_name()} account after "
        "several attempts in a short period.\n\n"
        "If this was you: wait a few minutes and try again. Repeated "
        "lockouts make the wait longer (up to 15 minutes); it returns to "
        "normal within a day, or immediately after you verify a password "
        "reset.\n\n"
        "If this was not you: someone may be trying to guess your password. "
        f"Reset it at {settings.public_site_url}/forgot-password — a "
        "verified reset also clears the throttle.\n\n"
        f"— {branding_name()} security"
    )


def queue_lockout_email(subject: str) -> None:
    """Queue one notification for `subject` (the login email address).

    Called by the rate limiter on the first trip of a window; the limiter
    wraps this in its own try/except, so a failure here costs the email, never
    the lockout.
    """
    from app.db.rls import identity_scope
    from app.db.session import SessionLocal
    from app.modules.auth import repositories as repo
    from app.modules.email import outbox

    db = SessionLocal()
    try:
        with identity_scope(db):
            user = repo.get_user_by_email(db, subject)
            if user is None or user.status != "active" or user.deleted_at is not None:
                return
        outbox.enqueue(
            db,
            to=subject,
            subject=f"Sign-in attempts were throttled on your {branding_name()} account",
            body=_body(),
            template_key="lockout_alert",
        )
        db.commit()
    finally:
        db.close()
