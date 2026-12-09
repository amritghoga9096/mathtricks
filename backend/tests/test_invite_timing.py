"""Phase 21 (D-102): the invite page must not be an account-existence oracle.

**The defect.** `/invite` asks for the invitee's email and password on the page
itself. Its docstring is explicit about why the *response* is generic — "this
page must not become an account-existence oracle for a token someone else's
mail carried" — and the response text is indeed identical. The status code and
the page are identical. But the work was not:

    REAL  account, wrong password:  median 113.12 ms
    GHOST account, same password:   median   8.83 ms
    DELTA = 104.29 ms   RATIO = 12.8x

Argon2 only runs when there is a hash to check. An unknown address skips it and
answers in the time it takes to render a template. Anyone with a live invite
token, or any page that posts here, could sort their list of candidate addresses
into "has an account" and "does not" with a single request each — which is the
enumeration the generic text was written to prevent. Consistency in what you
say is not the same as consistency in what you do.

**Fixed** with the same dummy-verify equaliser the login and admin-login paths
already use (`auth_service._timing_dummy_verify`), because a second
implementation of a timing defence is a second thing to forget.

This file is a *behaviour* test: it drives the endpoint and measures. The
threshold is deliberately loose (the gap being fixed was 12x) because a tight
bound would be flaky on a loaded CI box and would fail for the wrong reason.
"""

from __future__ import annotations

import re
import statistics
import uuid

from app.core.security import hash_password
from app.db.models.email_outbox import EmailOutbox
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Invitee-Pass-1"


def _org_with_token(invitee_email: str) -> str:
    from tests.test_tenant_isolation import _make_org, _make_user

    org = _make_org()
    admin_id, _ = _make_user(member_of=org)
    db = SessionLocal()
    try:
        org_service.invite_member(
            db,
            org_id=org,
            email=invitee_email,
            role_key="student",
            invited_by=admin_id,
        )
        db.commit()
        row = (
            db.query(EmailOutbox)
            .filter(EmailOutbox.template_key == "org_invite")
            .order_by(EmailOutbox.created_at.desc())
            .first()
        )
        return re.search(r"token=([A-Za-z0-9_\-]+)", row.body_text).group(1)
    finally:
        db.close()


def _make_account(email: str) -> None:
    db = SessionLocal()
    try:
        db.add(
            User(
                email=email,
                password_hash=hash_password(PW),
                display_name=email.split("@")[0],
            )
        )
        db.commit()
    finally:
        db.close()


def _reset_limiter() -> None:
    """The page allows 10 posts per 5 minutes per IP; samples must not 429."""
    from app.core import ratelimit

    ratelimit._memory._hits.clear()


def _timings(client, email: str, attempts: int = 6) -> list[float]:
    out: list[float] = []
    for _ in range(attempts):
        _reset_limiter()
        resp = client.post(
            "/invite",
            data={"token": "x" * 32, "email": email, "password": "Wrong-Pass-1"},
        )
        assert resp.status_code == 200, resp.text
        out.append(resp.elapsed.total_seconds() * 1000)
    return out


def test_an_unknown_email_does_not_answer_faster_than_a_known_one(client):
    """The oracle: real accounts took 12.8x longer than ghost accounts."""
    email = f"timing-real-{uuid.uuid4().hex[:8]}@example.com"
    _make_account(email)
    ghost = f"timing-ghost-{uuid.uuid4().hex[:8]}@example.com"

    real = _timings(client, email)
    unknown = _timings(client, ghost)

    real_ms, unknown_ms = statistics.median(real), statistics.median(unknown)
    # Before the fix this ratio was ~12.8; after, ~1.1. A 3x bound separates
    # the two without pretending to police millisecond noise.
    assert real_ms / unknown_ms < 3.0, (
        f"timing gap looks like an existence oracle: "
        f"real={real_ms:.1f}ms unknown={unknown_ms:.1f}ms "
        f"ratio={real_ms / unknown_ms:.1f}x"
    )


def test_the_response_is_still_identical_either_way(client):
    """Guard the other half: equalising timing must not change the answer.

    A fix that made the two cases distinguishable in the body would trade a
    timing leak for a textual one.
    """
    email = f"same-real-{uuid.uuid4().hex[:8]}@example.com"
    _make_account(email)
    ghost = f"same-ghost-{uuid.uuid4().hex[:8]}@example.com"

    _reset_limiter()
    real = client.post(
        "/invite", data={"token": "y" * 32, "email": email, "password": "nope-1"}
    )
    _reset_limiter()
    unknown = client.post(
        "/invite", data={"token": "y" * 32, "email": ghost, "password": "nope-1"}
    )

    assert real.status_code == unknown.status_code == 200
    assert real.text == unknown.text


def test_a_wrong_invite_token_does_not_leak_the_account_either(client):
    """Same question asked with a token that never existed.

    The enumeration does not depend on holding a valid token — this page
    checks the password before it consults the token at all.
    """
    email = f"badtoken-real-{uuid.uuid4().hex[:8]}@example.com"
    _make_account(email)
    ghost = f"badtoken-ghost-{uuid.uuid4().hex[:8]}@example.com"

    real = _timings(client, email, attempts=4)
    unknown = _timings(client, ghost, attempts=4)
    real_ms, unknown_ms = statistics.median(real), statistics.median(unknown)
    assert real_ms / unknown_ms < 3.0, (
        f"real={real_ms:.1f}ms unknown={unknown_ms:.1f}ms"
    )
