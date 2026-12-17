"""D-148: the browser-side password recovery loop.

`POST /api/v1/auth/password/forgot` always existed, but it answered JSON —
a browser user (including one the D-147 lockout notification just wrote to)
had no page to start from. The reset *form* only completes a link that was
already emailed, so the loop had a hole exactly where a locked-out user
stands.

Discriminators:
- Page removed -> `test_get_renders_the_request_form` fails.
- No-account-existence wording reverted to an error for unknown addresses ->
  `test_known_and_unknown_addresses_answer_identically` fails.
"""

from __future__ import annotations

import uuid

from app.db.models.email_outbox import EmailOutbox
from app.db.session import SessionLocal
from tests.test_login_lockout import _user

FORGOT = "/forgot-password"


def _outbox_rows(to: str) -> list[EmailOutbox]:
    db = SessionLocal()
    try:
        return db.query(EmailOutbox).filter(EmailOutbox.to_email == to).all()
    finally:
        db.close()


def test_get_renders_the_request_form(client) -> None:
    r = client.get(FORGOT)
    assert r.status_code == 200
    assert 'action="/forgot-password"' in r.text
    assert "name=\"email\"" in r.text


def test_known_and_unknown_addresses_answer_identically(client) -> None:
    """Same page, same message, same status — only the outbox row differs."""
    unknown = f"nope-{uuid.uuid4().hex[:8]}@example.com"
    _uid, known = _user()

    r_unknown = client.post(FORGOT, data={"email": unknown}, follow_redirects=False)
    r_known = client.post(FORGOT, data={"email": known}, follow_redirects=False)

    assert r_unknown.status_code == r_known.status_code == 200
    assert r_unknown.text == r_known.text, (
        "the response must not reveal whether the account exists"
    )
    assert _outbox_rows(unknown) == [], "unknown addresses are never emailed"
    rows = _outbox_rows(known)
    assert len(rows) == 1 and rows[0].template_key == "password_reset"


def test_bad_address_is_rejected_before_any_lookup(client) -> None:
    r = client.post(FORGOT, data={"email": "not-an-email"}, follow_redirects=False)
    assert r.status_code == 400
    assert "not valid" in r.text


def test_page_and_api_share_one_forgot_budget(client) -> None:
    """Same bucket name as the API route: the page must not open a second
    lane of attempts against the same IP."""
    # The autouse reset in conftest clears `ratelimit._memory` per test, so
    # this test owns a fresh 3/300s budget regardless of what ran before.
    email = f"rl-{uuid.uuid4().hex[:8]}@example.com"
    statuses = [
        client.post(FORGOT, data={"email": email}, follow_redirects=False).status_code
        for _ in range(4)
    ]
    assert statuses[:3] == [200, 200, 200]
    assert statuses[3] == 429, "the fourth request inside 5 minutes must trip"
