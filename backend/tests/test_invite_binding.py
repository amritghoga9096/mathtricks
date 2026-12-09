"""Phase 19 (D-096): an invite token must be authoritative about its org.

**The bug.** `accept_invite` looked up the token, then asked "which organization
is this user invited to?" via `_member_awaiting_invite`, which returns the
*most recent* pending membership. With two live invitations the answer had
nothing to do with the token:

    token for org A -> joined org B

The token was consumed correctly along the way, so the org the admin invited
someone to lost the seat *and* the user landed somewhere else. Seed of a real
escalation: invite someone to a second org and their acceptance of the first
invite settles them in the second.

Phase 18's attack suites did not catch this. They tested *isolation* (can tenant
A read tenant B) and this is *authenticity* (does this token mean what it says).
Different question, different test.
"""

from __future__ import annotations

import re
import uuid

import pytest
from sqlalchemy import select

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.db.models.auth import AuthToken
from app.db.models.email_outbox import EmailOutbox
from app.db.models.orgs import OrgMember
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db


def _invite_token(db, org_id, email, inviter) -> str:
    """Invite and pull the token out of the queued email — the only place it exists."""
    org_service.invite_member(
        db, org_id=org_id, email=email, role_key="student", invited_by=inviter
    )
    db.commit()
    row = db.execute(
        select(EmailOutbox).order_by(EmailOutbox.created_at.desc()).limit(1)
    ).scalar_one()
    match = re.search(r"token=([A-Za-z0-9_\-]+)", row.body_text)
    assert match, "invite email must carry a token"
    return match.group(1)


def _victim(email: str) -> uuid.UUID:
    db = SessionLocal()
    try:
        user = User(
            id=uuid.uuid4(),
            email=email,
            password_hash=hash_password("Str0ng-Passw0rd!"),
            status="active",
            display_name="Invite Target",
        )
        db.add(user)
        db.commit()
        return user.id
    finally:
        db.close()


def _orgs_and_inviter():
    from tests.test_tenant_isolation import _make_org, _make_user

    return _make_org(), _make_org(), _make_user()[0]


def test_token_joins_the_org_it_was_issued_for_not_the_newest_one():
    """The regression: A's token used to land the user in B."""
    org_a, org_b, inviter = _orgs_and_inviter()
    email = f"v-{uuid.uuid4().hex[:8]}@example.com"
    victim = _victim(email)

    db = SessionLocal()
    try:
        token_a = _invite_token(db, org_a, email, inviter)
        _invite_token(db, org_b, email, inviter)  # newer => the old "most recent"

        result = org_service.accept_invite(db, token=token_a, user_id=victim)
        db.commit()

        assert result["organization_id"] == str(org_a), (
            "accepted org A's token but joined "
            f"{result['organization_id']} (A={org_a} B={org_b})"
        )
    finally:
        db.close()


def test_both_invites_can_be_accepted_independently():
    """Two invitations are two seats, not one ambiguous choice."""
    org_a, org_b, inviter = _orgs_and_inviter()
    email = f"v-{uuid.uuid4().hex[:8]}@example.com"
    victim = _victim(email)

    db = SessionLocal()
    try:
        token_a = _invite_token(db, org_a, email, inviter)
        token_b = _invite_token(db, org_b, email, inviter)

        first = org_service.accept_invite(db, token=token_b, user_id=victim)
        db.commit()
        assert first["organization_id"] == str(org_b)

        second = org_service.accept_invite(db, token=token_a, user_id=victim)
        db.commit()
        assert second["organization_id"] == str(org_a)

        memberships = {
            m.organization_id
            for m in db.execute(
                select(OrgMember).where(OrgMember.user_id == victim)
            ).scalars()
            if m.status == "active"
        }
        assert memberships == {org_a, org_b}
    finally:
        db.close()


def test_a_consumed_token_cannot_be_replayed():
    org_a, _org_b, inviter = _orgs_and_inviter()
    email = f"v-{uuid.uuid4().hex[:8]}@example.com"
    victim = _victim(email)

    db = SessionLocal()
    try:
        token = _invite_token(db, org_a, email, inviter)
        org_service.accept_invite(db, token=token, user_id=victim)
        db.commit()
        with pytest.raises(AppError):
            org_service.accept_invite(db, token=token, user_id=victim)
    finally:
        db.close()


def test_someone_elses_token_is_refused_and_not_consumed():
    """A stranger's attempt must not burn the real invitee's link (D-072)."""
    org_a, _org_b, inviter = _orgs_and_inviter()
    email = f"v-{uuid.uuid4().hex[:8]}@example.com"
    intended = _victim(email)
    stranger = _victim(f"v-{uuid.uuid4().hex[:8]}@example.com")

    db = SessionLocal()
    try:
        token = _invite_token(db, org_a, email, inviter)
        with pytest.raises(AppError):
            org_service.accept_invite(db, token=token, user_id=stranger)
        db.rollback()

        # The real invitee can still use it.
        result = org_service.accept_invite(db, token=token, user_id=intended)
        db.commit()
        assert result["organization_id"] == str(org_a)
    finally:
        db.close()


# --- atomicity (D-097) -------------------------------------------------------


def test_consuming_a_token_twice_in_parallel_only_succeeds_once():
    """`consume_auth_token` claimed to be atomic and was a read-then-write.

    Two threads, one token: before the fix both accepted and both joined, which
    means the invite was spent twice and an audit trail said one use. A
    conditional UPDATE makes the database enforce it instead of Python.
    """
    import threading

    org_a, _org_b, inviter = _orgs_and_inviter()
    email = f"race-{uuid.uuid4().hex[:8]}@example.com"
    victim = _victim(email)

    setup = SessionLocal()
    try:
        token = _invite_token(setup, org_a, email, inviter)
    finally:
        setup.close()

    outcomes: list[str] = []

    def accept() -> None:
        db = SessionLocal()
        try:
            org_service.accept_invite(db, token=token, user_id=victim)
            db.commit()
            outcomes.append("ok")
        except AppError:
            db.rollback()
            outcomes.append("refused")
        finally:
            db.close()

    threads = [threading.Thread(target=accept) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == ["ok", "refused"], outcomes


def test_a_token_is_never_left_usable_after_a_failed_attempt():
    """The atomic path must not mark a token consumed when it refuses it."""
    org_a, _org_b, inviter = _orgs_and_inviter()
    email = f"v-{uuid.uuid4().hex[:8]}@example.com"
    victim = _victim(email)
    stranger = _victim(f"v-{uuid.uuid4().hex[:8]}@example.com")

    db = SessionLocal()
    try:
        token = _invite_token(db, org_a, email, inviter)
        with pytest.raises(AppError):
            org_service.accept_invite(db, token=token, user_id=stranger)
        db.rollback()

        consumed = db.execute(
            select(AuthToken.used_at).where(
                AuthToken.user_id == victim, AuthToken.purpose == "org_invite"
            )
        ).scalar_one()
        assert consumed is None, "a refused attempt must not burn the token"
    finally:
        db.close()
