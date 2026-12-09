"""Organization invitations — /admin/orgs/{id}/invite + /invite (D-072).

The invitation is a promise made by email, so the tests check the three ways
that promise can break: the mail is not queued, the link grants access
without the account proving itself, or the token is accepted by the wrong
person.
"""

import uuid

import pytest
from sqlalchemy import delete

from app.core.security import hash_password
from app.db.models.email_outbox import EmailOutbox
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from app.modules.auth import repositories as repo
from app.modules.orgs import repositories as org_repo
from tests.conftest import requires_db

pytestmark = requires_db


@pytest.fixture(autouse=True)
def _no_queued_mail():
    yield
    _cleanup_outbox()

PW = "Adm1n-Secure-Pass!"
ADMIN_EMAIL = "invite-admin@example.com"


def _uniq(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _make_user(email: str | None = None) -> tuple[uuid.UUID, str]:
    db = SessionLocal()
    try:
        address = email or f"{_uniq('invitee')}@example.com"
        user = repo.create_user(
            db,
            email=address,
            password_hash=hash_password(PW),
            display_name=address.split("@")[0],
            email_verified=True,
        )
        db.commit()
        return user.id, address
    finally:
        db.close()


def _platform_admin() -> str:
    db = SessionLocal()
    try:
        user = repo.get_user_by_email(db, ADMIN_EMAIL)
        if user is None:
            user = repo.create_user(
                db,
                email=ADMIN_EMAIL,
                password_hash=hash_password(PW),
                display_name="Invite Admin",
                email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key="platform_admin")
            db.commit()
        return ADMIN_EMAIL
    finally:
        db.close()


def _login(client) -> None:
    resp = client.post(
        "/admin/login",
        data={"email": _platform_admin(), "password": PW},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text


def _org(client, name: str = "Invite High"):
    slug = _uniq("invite")
    client.post(
        "/admin/orgs",
        data={"name": name, "slug": slug, "plan_key": "", "owner_email": ""},
        follow_redirects=False,
    )
    db = SessionLocal()
    try:
        org = org_repo.get_organization_by_slug(db, slug)
        assert org is not None
        db.expunge(org)
        return org
    finally:
        db.close()


def _invite(client, org_id, email: str, role: str = "teacher"):
    return client.post(
        f"/admin/orgs/{org_id}/invite",
        data={"email": email, "role_key": role},
        follow_redirects=False,
    )


def _cleanup_outbox() -> None:
    """Invitations queue mail; don't leave it for whichever test drains next."""
    db = SessionLocal()
    try:
        db.execute(
            delete(EmailOutbox).where(EmailOutbox.template_key == "org_invite")
        )
        db.commit()
    finally:
        db.close()


def _token_from_outbox(to_email: str) -> str:
    db = SessionLocal()
    try:
        row = (
            db.query(EmailOutbox)
            .filter(
                EmailOutbox.to_email == to_email,
                EmailOutbox.template_key == "org_invite",
            )
            .order_by(EmailOutbox.created_at.desc())
            .first()
        )
        assert row is not None, "no invitation email was queued"
        marker = "token="
        idx = row.body_text.index(marker) + len(marker)
        return row.body_text[idx:].split()[0].strip()
    finally:
        db.close()


def test_invite_queues_mail_and_marks_roster_invited(client):
    _login(client)
    org = _org(client)
    user_id, email = _make_user()

    resp = _invite(client, org.id, email)
    assert resp.status_code == 303

    db = SessionLocal()
    try:
        member = org_repo.get_member(db, org.id, user_id)
        assert member is not None
        assert member.status == "invited"
        assert member.role_key == "teacher"
        assert member.joined_at is None
        # Pending invitations grant NOTHING — that is the whole point.
        assert repo.get_user_permission_keys(db, user_id, org.id) == []
    finally:
        db.close()

    assert _token_from_outbox(email)  # mail queued with a usable link


def test_invite_link_accepts_with_the_right_password(client):
    _login(client)
    org = _org(client)
    user_id, email = _make_user()
    _invite(client, org.id, email)
    token = _token_from_outbox(email)

    landing = client.get(f"/invite?token={token}")
    assert landing.status_code == 200
    assert org.name in landing.text
    assert 'name="password"' in landing.text

    accepted = client.post(
        "/invite", data={"token": token, "email": email, "password": PW}
    )
    assert accepted.status_code == 200
    assert "You're in" in accepted.text

    db = SessionLocal()
    try:
        member = org_repo.get_member(db, org.id, user_id)
        assert member.status == "active"
        assert member.joined_at is not None
        # Now — and only now — the role grants permissions.
        assert "content.manage" in repo.get_user_permission_keys(db, user_id, org.id)
    finally:
        db.close()


def test_wrong_password_does_not_consume_the_invitation(client):
    _login(client)
    org = _org(client)
    user_id, email = _make_user()
    _invite(client, org.id, email)
    token = _token_from_outbox(email)

    bad = client.post(
        "/invite", data={"token": token, "email": email, "password": "wrong-password"}
    )
    assert bad.status_code == 200
    assert "Email or password is incorrect" in bad.text

    db = SessionLocal()
    try:
        assert org_repo.get_member(db, org.id, user_id).status == "invited"
    finally:
        db.close()

    # ...so the real invitee can still use the link.
    ok = client.post(
        "/invite", data={"token": token, "email": email, "password": PW}
    )
    assert "You're in" in ok.text


def test_invitation_cannot_be_accepted_by_another_account(client):
    _login(client)
    org = _org(client)
    _, invitee_email = _make_user()
    _, other_email = _make_user()
    _invite(client, org.id, invitee_email)
    token = _token_from_outbox(invitee_email)

    # Someone else's credentials must not spend the invitee's token.
    resp = client.post(
        "/invite", data={"token": token, "email": other_email, "password": PW}
    )
    assert resp.status_code == 400
    # The page deliberately does not say "this invite is for someone else" —
    # that would confirm a stranger's address holds an invitation.
    assert "This invitation is for another account" not in resp.text
    assert "invalid or expired" in resp.text.lower()

    # The invitee can still accept.
    ok = client.post(
        "/invite", data={"token": token, "email": invitee_email, "password": PW}
    )
    assert "You're in" in ok.text


def test_token_is_single_use(client):
    _login(client)
    org = _org(client)
    _, email = _make_user()
    _invite(client, org.id, email)
    token = _token_from_outbox(email)

    first = client.post("/invite", data={"token": token, "email": email, "password": PW})
    assert "You're in" in first.text
    second = client.post("/invite", data={"token": token, "email": email, "password": PW})
    assert second.status_code == 400
    # Replaying a consumed token now reports the *membership* reason, not the
    # token reason: the token is found and valid, but the pending invite it
    # refers to is gone (D-096 reordered these checks so the token decides the
    # org). Either message is honest; what matters is that it is refused and
    # that the page does not reveal anything about another account.
    body = second.text.lower()
    assert "invalid or expired" in body or "no longer valid" in body


def test_unknown_token_shows_an_honest_error(client):
    page = client.get("/invite?token=not-a-real-token")
    assert page.status_code == 400
    assert "invalid or has expired" in page.text

    missing = client.get("/invite")
    assert missing.status_code == 400
    assert "missing its token" in missing.text


def test_inviting_an_unknown_address_is_refused_with_guidance(client):
    _login(client)
    org = _org(client)
    resp = _invite(client, org.id, f"{_uniq('nobody')}@example.com")
    assert resp.status_code == 303
    location = resp.headers["location"]
    # No ghost user is invented; the admin is told what to do instead.
    assert "sign%20up" in location or "sign+up" in location


def test_existing_active_member_is_not_invited_twice(client):
    _login(client)
    org = _org(client)
    _, email = _make_user()
    assert client.post(
        f"/admin/orgs/{org.id}/members",
        data={"email": email, "role_key": "student"},
        follow_redirects=False,
    ).status_code == 303

    resp = _invite(client, org.id, email)
    assert "already" in resp.headers["location"].lower()


def test_declining_changes_nothing(client):
    _login(client)
    org = _org(client)
    user_id, email = _make_user()
    _invite(client, org.id, email)
    token = _token_from_outbox(email)

    resp = client.post("/invite/decline", data={"token": token})
    assert resp.status_code == 200
    assert "nothing has been changed" in resp.text

    db = SessionLocal()
    try:
        assert org_repo.get_member(db, org.id, user_id).status == "invited"
    finally:
        db.close()


def test_invite_requires_org_manage(client):
    user_id, email = _make_user()
    db = SessionLocal()
    try:
        repo.assign_role(db, user_id=user_id, role_key="student")
        db.commit()
    finally:
        db.close()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": PW})
    assert login.status_code == 200
    resp = client.post(
        f"/admin/orgs/{uuid.uuid4()}/invite",
        data={"email": email, "role_key": "teacher"},
        follow_redirects=False,
    )
    assert resp.status_code == 303  # no admin cookie → login redirect


def test_expired_invitation_is_refused(client):
    """An expired link must show an honest error and grant nothing."""
    from datetime import datetime, timedelta, timezone

    from app.core.security import hash_opaque_token

    _login(client)
    org = _org(client)
    user_id, email = _make_user()
    _invite(client, org.id, email)
    token = _token_from_outbox(email)

    # Age the token past its 7-day window.
    db = SessionLocal()
    try:
        row = auth_repo.get_auth_token(
            db, hash_opaque_token(token), "org_invite"
        )
        assert row is not None
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    page = client.get(f"/invite?token={token}")
    assert page.status_code == 400
    assert "invalid or has expired" in page.text

    # No headline means no accept form; and a direct POST is refused too.
    resp = client.post("/invite", data={"token": token, "email": email, "password": PW})
    assert resp.status_code == 400
    assert "invalid or expired" in resp.text.lower()

    db = SessionLocal()
    try:
        assert org_repo.get_member(db, org.id, user_id).status == "invited"
    finally:
        db.close()
