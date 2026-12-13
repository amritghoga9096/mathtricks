"""Phase 34 (D-138): the verification link burned itself on a plain GET.

All three links this product emails — password reset, organization invite and
email verification — are single-use tokens. Two of the three already answer the
*first* request without spending the token:

    GET  /reset-password?token=...   renders a form; POST spends it
    GET  /invite?token=...           renders "Join <school>?"; POST spends it

`/verify-email` did not. It called `auth_service.verify_email(...)` from the GET
handler, so the first HTTP GET spent the token and marked the account verified.

**Why that matters, and it is not theoretical.** Mail-security gateways,
sandboxing engines and chat link previews fetch the URLs in an arriving message
before the recipient opens it, to decide whether the destination is safe. A
single-use token redeemed by GET is therefore spent by the scanner. The person
then clicks the same link and is told:

    "This verification link is invalid or expired"

Support sees a working email and a "broken" link; the log shows two GETs, the
first from an address nobody recognises. Microsoft Defender for Office 365 Safe
Links, Proofpoint, Mimecast and Gmail's link checks all behave this way, and it
is the documented reason magic-link/password-reset flows are expected to keep
the first GET read-only and redeem only on an explicit submission.

The consequences here are bounded — `POST /api/v1/auth/resend-verification`
exists and issues a fresh token, and the *login* path refuses an unverified
account with a clear message rather than silently accepting it — so this is a
functional/reliability defect with a privacy side-effect, not an escalation:

- the verified state transitions on a request the account owner did not make;
- delivery infrastructure observed control of the link, and the account is
  marked "email confirmed" on that observation;
- the human who was asked to confirm their address never gets to.

Note the asymmetry in who gets hit: only people behind a scanning gateway
(company and school mailboxes) — the same population that reports it as a bug.

**Fixed** by making the GET read-only and the POST the thing that redeems:

    GET  /verify-email?token=...  ->  confirmation page, token untouched
    POST /verify-email            ->  redeems, verifies, shows the result

A scanner that fetches URLs does not submit forms, so the token survives until
a person presses the button. This is the same shape `/reset-password` and
`/invite` already use — the fix is adopting the house rule, not inventing one.
"""

from __future__ import annotations

import ast
import pathlib
import uuid
from datetime import datetime, timedelta, timezone

from app.core.security import hash_opaque_token
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from tests.conftest import requires_db

pytestmark = requires_db

BACKEND = pathlib.Path(__file__).resolve().parents[1]


def _make_user_with_token(purpose: str = "email_verify"):
    from tests.test_outbox import _make_user

    email = f"prefetch-{uuid.uuid4().hex[:10]}@example.com"
    user_id = _make_user(email)

    db = SessionLocal()
    try:
        raw = uuid.uuid4().hex + uuid.uuid4().hex
        repo.create_auth_token(
            db,
            user_id=user_id,
            purpose=purpose,
            token_hash=hash_opaque_token(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        user = repo.get_user_by_id(db, user_id)
        user.email_verified_at = None
        db.commit()
    finally:
        db.close()
    return user_id, email, raw


def _verified(user_id) -> bool:
    db = SessionLocal()
    try:
        return repo.get_user_by_id(db, user_id).email_verified_at is not None
    finally:
        db.close()


def _token_spent(raw: str, purpose: str = "email_verify") -> bool:
    db = SessionLocal()
    try:
        row = repo.get_auth_token(db, hash_opaque_token(raw), purpose)
        return row is None or row.used_at is not None
    finally:
        db.close()


# ---------------------------------------------------------------------------
# The defect: fetching the link is enough to spend it
# ---------------------------------------------------------------------------


def test_fetching_the_verification_link_does_not_spend_it(client):
    """A mail scanner's GET must not redeem the token. This is the whole bug."""
    user_id, email, raw = _make_user_with_token()

    resp = client.get(f"/verify-email?token={raw}")

    assert resp.status_code == 200, "the landing page should render"
    assert not _token_spent(raw), (
        "a plain GET spent the single-use token — a mail scanner that fetches "
        "the link has just consumed the recipient's verification"
    )
    assert not _verified(user_id), (
        "the account was marked verified by a request the owner did not make"
    )


def test_fetching_the_link_twice_still_leaves_it_usable(client):
    """Scanners retry, and some gateways fetch, then fetch again on click."""
    user_id, email, raw = _make_user_with_token()

    client.get(f"/verify-email?token={raw}")
    resp = client.get(f"/verify-email?token={raw}")

    assert resp.status_code == 200
    assert not _token_spent(raw)
    assert not _verified(user_id)


def test_the_landing_page_offers_a_button_to_confirm(client):
    """The page has to be actionable, or the fix is just a broken link."""
    user_id, email, raw = _make_user_with_token()

    resp = client.get(f"/verify-email?token={raw}")

    assert resp.status_code == 200
    assert 'method="post"' in resp.text.lower(), "no form on the confirmation page"
    assert 'action="/verify-email"' in resp.text.lower()
    assert raw in resp.text, "the token must travel in the form, not be lost"


# ---------------------------------------------------------------------------
# The legitimate path still works, exactly once
# ---------------------------------------------------------------------------


def test_confirming_by_post_verifies_the_account(client):
    user_id, email, raw = _make_user_with_token()

    resp = client.post("/verify-email", data={"token": raw})

    assert resp.status_code == 200
    assert "Email verified" in resp.text
    assert _verified(user_id)
    assert _token_spent(raw)


def test_the_posted_token_is_single_use(client):
    user_id, email, raw = _make_user_with_token()

    client.post("/verify-email", data={"token": raw})
    again = client.post("/verify-email", data={"token": raw})

    assert again.status_code == 400
    assert "invalid or expired" in again.text


def test_a_wrong_token_is_refused_without_verifying_anything(client):
    user_id, email, raw = _make_user_with_token()

    resp = client.post("/verify-email", data={"token": "not-a-real-token"})

    assert resp.status_code == 400
    assert "invalid or expired" in resp.text
    assert not _verified(user_id)


def test_a_missing_token_is_a_400_not_a_crash(client):
    for response in (
        client.get("/verify-email"),
        client.post("/verify-email", data={}),
    ):
        assert response.status_code == 400
        assert "incomplete" in response.text.lower()


# ---------------------------------------------------------------------------
# The guard: every emailed link keeps its first GET read-only
# ---------------------------------------------------------------------------
# This is the third D-126-shaped finding — a rule applied to two of the three
# places it applies. The guard states the rule once, over all the link
# endpoints, so the next one cannot be added without it.

#: Handlers that serve a URL arriving from an email. Each must have a GET that
#: changes nothing and a POST that does the work.
EMAIL_LINK_ENDPOINTS = ("/reset-password", "/invite", "/verify-email")

#: Functions that spend a token or flip state. None may be *called* from a GET.
#: Matched on the call expression, not on text: a docstring that names one of
#: these (as the fixed handler's does, to explain the fix) is not an offender.
STATE_CHANGING = (
    "verify_email",
    "reset_password",
    "accept_invite",
    "consume_auth_token",
)


def _handlers(source: str):
    tree = ast.parse(source)
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        methods: set[str] = set()
        for deco in fn.decorator_list:
            if (
                isinstance(deco, ast.Call)
                and isinstance(deco.func, ast.Attribute)
                and deco.func.attr in ("get", "post", "put", "patch", "delete")
            ):
                methods.add(deco.func.attr.upper())
        if methods:
            yield fn, methods


def _state_changing_calls(fn) -> list[str]:
    """Calls inside [fn] that spend a token, by name, ignoring docstrings."""
    hits: list[str] = []
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name in STATE_CHANGING:
            hits.append(f"{name}() at line {node.lineno}")
    return hits


def _get_bodies() -> dict[str, str]:
    """Path → source of its GET handler, for the emailed-link endpoints."""
    found: dict[str, str] = {}
    for path in sorted((BACKEND / "app").rglob("*.py")):
        for fn, methods in _handlers(path.read_text()):
            if "GET" not in methods:
                continue
            for deco in fn.decorator_list:
                if not isinstance(deco, ast.Call) or not deco.args:
                    continue
                route = getattr(deco.args[0], "value", None)
                if route in EMAIL_LINK_ENDPOINTS:
                    found[f"{route}:{fn.name}"] = ast.unparse(fn)
    return found


def test_every_emailed_link_has_a_read_only_get():
    bodies = _get_bodies()
    for endpoint in EMAIL_LINK_ENDPOINTS:
        assert any(k.startswith(endpoint + ":") for k in bodies), (
            f"{endpoint} has no GET handler — the guard is looking at nothing"
        )

    offenders: list[str] = []
    for path in sorted((BACKEND / "app").rglob("*.py")):
        for fn, methods in _handlers(path.read_text()):
            if "GET" not in methods:
                continue
            routes = [
                getattr(d.args[0], "value", None)
                for d in fn.decorator_list
                if isinstance(d, ast.Call) and d.args
            ]
            if not any(r in EMAIL_LINK_ENDPOINTS for r in routes):
                continue
            calls = _state_changing_calls(fn)
            if calls:
                offenders.append(f"{fn.name}: {', '.join(calls)}")
    assert not offenders, (
        "these emailed-link GET handlers call a state-changing function, so a "
        "mail scanner that merely fetches the URL redeems the single-use token "
        "before the person clicks:\n  " + "\n  ".join(offenders)
    )


def test_the_read_only_get_guard_can_actually_fail():
    """A guard that cannot fail is a comment. Also proves it is not text-matching."""
    broken = '''
@router.get("/verify-email", response_class=HTMLResponse)
def verify_email_page(request: Request, token: str = ""):
    """Spends the token, exactly like the defect."""
    auth_service.verify_email(None, token, None)
    return _render(request, "auth_message.html", state="success")
'''
    fn = next(f for f in ast.parse(broken).body if isinstance(f, ast.FunctionDef))
    hits = _state_changing_calls(fn)
    assert hits, "the guard does not recognise a GET that verifies"
    assert "verify_email()" in hits[0]

    # And the converse: a docstring that merely *names* the function is clean,
    # which is what the fixed handler relies on.
    documented = '''
def verify_email_page(request: Request, token: str = ""):
    """Nothing is redeemed here — see auth_service.verify_email for the POST."""
    return _render(request, "verify_email_confirm.html", token=token)
'''
    fn = next(f for f in ast.parse(documented).body if isinstance(f, ast.FunctionDef))
    assert not _state_changing_calls(fn), (
        "the guard flags a docstring that mentions the function — it is matching "
        "text, not calls"
    )
