"""D-148: the browser-side password recovery loop.

`POST /api/v1/auth/password/forgot` always existed, but it answered JSON —
a browser user (including one the D-147 lockout notification just wrote to)
had no page to start from. The reset *form* only completes a link that was
already emailed, so the loop had a hole exactly where a locked-out user
stands.

Also covers D-151: the nav's `Sign in` / `Get started` links (`/login`,
`/register`) used to 404 on every page — they now redirect to the Flutter
app, with guards for the two ways that hop can be broken.

Discriminators:
- Page removed -> `test_get_renders_the_request_form` fails.
- No-account-existence wording reverted to an error for unknown addresses ->
  `test_known_and_unknown_addresses_answer_identically` fails.
- Redirect removed -> `test_sign_in_and_get_started_redirect_to_the_app`
  fails; either guard removed -> its test fails (honest page vs hop).
"""

from __future__ import annotations

import uuid

import pytest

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


# ---------------------------------------------------------------------------
# D-151: Sign in / Get started must not be a 404
# ---------------------------------------------------------------------------


@pytest.fixture
def set_app_url():
    """Point `frontend_base_url` somewhere, restoring after the test.

    The same save/patch/restore pattern as the MFA gate tests: `get_settings`
    is cached, so the instance is patched directly.
    """
    from app.core.config import get_settings

    settings = get_settings()
    previous = settings.frontend_base_url

    def _set(url: str) -> None:
        object.__setattr__(settings, "frontend_base_url", url)

    yield _set
    object.__setattr__(settings, "frontend_base_url", previous)


def test_sign_in_and_get_started_redirect_to_the_app(client, set_app_url) -> None:
    """The configured case: the app lives on its own origin."""
    set_app_url("http://app.example:5173")
    login = client.get("/login", follow_redirects=False)
    register = client.get("/register", follow_redirects=False)
    assert login.status_code == register.status_code == 302
    assert login.headers["location"] == "http://app.example:5173/login"
    assert register.headers["location"] == "http://app.example:5173/register"


def test_nav_targets_are_no_longer_404(client) -> None:
    """The defect itself: with default settings the links must resolve.

    Default `frontend_base_url` is loopback (`localhost:5173`) while the
    request arrives from a real host — the production default left in place.
    That hop would land the user on their own machine, so the guard renders
    the honest page instead. Either way: not a 404.
    """
    login = client.get("/login", follow_redirects=False)
    register = client.get("/register", follow_redirects=False)
    assert login.status_code != 404, "the nav's Sign in link must resolve"
    assert register.status_code != 404, "the nav's Get started link must resolve"
    assert "location" not in login.headers, "a loopback app URL must not hop"
    assert "MathTricks app" in login.text


def test_a_self_referential_app_url_does_not_loop(client, set_app_url) -> None:
    """`frontend_base_url` pointing at this server would 302 forever."""
    set_app_url("http://testserver")
    r = client.get("/login", follow_redirects=False)
    assert r.status_code == 200
    assert "location" not in r.headers
    assert "MathTricks app" in r.text
