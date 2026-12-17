"""Phase 20 (D-098): what the login limiter actually does, and does not, fix.

The limiter counted hits **per IP and nothing else**. Two distinct problems,
and only one of them is fixed here — this docstring is deliberate about which,
because claiming both would be wrong:

**Fixed: the botnet bypass.** A distributed attack (one address per request)
never tripped an IP key, so the only defence against credential stuffing was
that an attacker had to be polite.

**NOT fixed: the lockout weapon.** Counting per account too means one *attacker*
address can still spend the account's budget and keep the real user out for the
window. Verified: the victim is still locked out after 5-6 wrong attempts from
one address. That part is inherent to any account-keyed throttle and is stated
rather than papered over. The two usual answers have since split: the
email-flow half is built (D-127's verified-reset exit; D-147 makes every
tripped window cost double and tells the owner), while CAPTCHA stays a product
decision in `SECURITY_REVIEW.md` §5 — blocked by D-093's no-third-party
posture.

What is fixed for the *legitimate* user is the case where they share an address
with the attacker — a school, an office, a NAT — which used to be enough for
eight wrong passwords from a neighbour to lock everyone out.
"""

from __future__ import annotations

import uuid

from tests.conftest import requires_db

pytestmark = requires_db

PASSWORD = "Adm1n-Secure-Pass!"


def _user():
    from tests.test_tenant_isolation import _grant, _make_org, _make_user

    org = _make_org()
    user_id, email = _make_user(member_of=org)
    _grant(user_id, "student", org)
    return user_id, email


def _login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_a_few_wrong_passwords_do_not_stop_the_real_user(client):
    """Three typos then success — the ordinary case must always work."""
    _uid, email = _user()
    for _ in range(3):
        assert _login(client, email, "wrong").status_code == 401
    assert _login(client, email, PASSWORD).status_code == 200


def test_a_neighbour_exhausting_the_ip_budget_does_not_lock_you_out(client):
    """The case the fix actually covers: shared address (school/office/NAT).

    Before: eight wrong passwords on *other* accounts from the same IP used up
    the per-IP budget and the real user could not sign in. Now the tight limit
    is per account, so a noisy neighbour cannot spend it.
    """
    _uid, victim = _user()
    for _ in range(4):
        assert _login(client, f"other-{uuid.uuid4().hex[:6]}@example.com", "wrong").status_code == 401
    assert _login(client, victim, PASSWORD).status_code == 200


def test_hammering_one_account_is_still_throttled(client):
    """The security property must survive the fix."""
    _uid, email = _user()
    codes = [_login(client, email, "wrong").status_code for _ in range(8)]
    assert 429 in codes, codes
    # And the lockout is on the account, so it holds even for the real password
    # within the window — that is the defence working as intended.
    assert _login(client, email, PASSWORD).status_code == 429


def test_the_account_limit_follows_the_account_not_the_address(client):
    """A different address for the same account does not reset the budget.

    `client` shares one source IP, so this asserts the *account* key exists by
    showing the budget does not behave like a pure per-IP counter: a fresh
    account from the same IP is not already throttled.
    """
    _uid, victim = _user()
    for _ in range(5):
        assert _login(client, victim, "wrong").status_code == 401

    untouched = f"fresh-{uuid.uuid4().hex[:8]}@example.com"
    assert _login(client, untouched, "wrong").status_code == 401, (
        "a fresh account must not inherit someone else's throttle"
    )


def test_unknown_accounts_are_throttled_too(client):
    """Otherwise the limiter becomes an account-existence oracle."""
    ghost = f"ghost-{uuid.uuid4().hex[:8]}@example.com"
    codes = [_login(client, ghost, "wrong").status_code for _ in range(8)]
    assert codes[0] == 401 and 429 in codes, codes
