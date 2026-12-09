"""Phase 21 (D-103): the invitation page must describe the invitation it accepts.

**The defect.** D-096 fixed *which org you join* — `accept_invite` resolves the
membership through `_member_for_invite(row.user_id, row.organization_id)`, the
token's own organization. The landing page was not part of that fix: it still
called `_member_awaiting_invite`, which returns the **most recent** pending
membership regardless of the token. With two live invitations:

    org A name = 'Org-09Daeaa3D5'   org B name = 'Org-D0Aa5224B4'
    token A headline -> org='Org-D0Aa5224B4' role='student'   (WRONG)
    token A SHOULD show: Org-09Daeaa3D5 / teacher
    accept(token A) actually joined: org A, role 'teacher'

So the page said "Join Org B as a student", the person typed their password into
it, and they became a **teacher** in **Org A**. That is a consent defect, not
cosmetic: the text on the page was not the thing that happened. The role
mismatch makes it worse than "wrong school" — the page understates the access
being granted.

The two halves now use one lookup, which is asserted directly below: a page that
*agrees* with acceptance is the actual requirement, and asserting it as an
invariant catches the next drift on either side rather than only this one.
"""

from __future__ import annotations

import re
import uuid

from app.core.security import hash_password
from app.db.models.email_outbox import EmailOutbox
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Invitee-Pass-1"


def _invite(org, *, email: str, role_key: str, invited_by) -> str:
    """Invite `email` to `org`; return the raw token from the queued mail."""
    db = SessionLocal()
    try:
        org_service.invite_member(
            db, org_id=org, email=email, role_key=role_key, invited_by=invited_by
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


def _two_invitations():
    """User invited to org A (teacher) first, then org B (student) — newer wins."""
    from tests.test_tenant_isolation import _make_org, _make_user

    org_a, org_b = _make_org(), _make_org()
    user_id, email = _make_user(member_of=None)
    inviter_a, _ = _make_user(member_of=org_a)
    inviter_b, _ = _make_user(member_of=org_b)

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        name_a = org_service.repo.get_organization(db, org_a).name
        name_b = org_service.repo.get_organization(db, org_b).name
    finally:
        db.close()

    token_a = _invite(org_a, email=email, role_key="teacher", invited_by=inviter_a)
    token_b = _invite(org_b, email=email, role_key="student", invited_by=inviter_b)
    return {
        "user_id": user_id,
        "email": email,
        "org_a": org_a,
        "org_b": org_b,
        "name_a": name_a,
        "name_b": name_b,
        "token_a": token_a,
        "token_b": token_b,
    }


def test_the_page_names_the_organization_the_token_is_for(db_session):
    """The reproduction: token A's page named org B."""
    ctx = _two_invitations()
    headline = org_service.invite_headline(db_session, ctx["token_a"])
    assert headline is not None
    assert headline["organization_name"] == ctx["name_a"]
    assert headline["organization_name"] != ctx["name_b"]
    assert headline["role_label"] == "teacher"


def test_each_token_shows_its_own_invitation(db_session):
    """Two tokens, two different answers — the case that was ambiguous."""
    ctx = _two_invitations()
    a = org_service.invite_headline(db_session, ctx["token_a"])
    b = org_service.invite_headline(db_session, ctx["token_b"])
    assert (a["organization_name"], a["role_label"]) == (ctx["name_a"], "teacher")
    assert (b["organization_name"], b["role_label"]) == (ctx["name_b"], "student")


def test_the_page_never_disagrees_with_what_accepting_does(db_session):
    """The invariant, asserted rather than derived.

    Anything the page promises is what acceptance must deliver. Stated this way
    it also covers the next divergence on either side, which is how this bug
    survived D-096: that phase changed one half and tested only that half.
    """
    ctx = _two_invitations()
    headline = org_service.invite_headline(db_session, ctx["token_a"])
    result = org_service.accept_invite(
        db_session, token=ctx["token_a"], user_id=ctx["user_id"]
    )
    db_session.commit()

    joined_org = org_service.repo.get_organization(
        db_session, uuid.UUID(result["organization_id"])
    )
    assert joined_org.name == headline["organization_name"]
    assert result["role"] == headline["role_label"].replace(" ", "_")


def test_a_consumed_token_stops_showing_a_headline(client):
    """Using the link once must also retire the page that advertises it."""
    ctx = _two_invitations()
    db = SessionLocal()
    try:
        org_service.accept_invite(db, token=ctx["token_a"], user_id=ctx["user_id"])
        db.commit()
        assert org_service.invite_headline(db, ctx["token_a"]) is None
        # The *other* invitation is untouched and still valid.
        assert org_service.invite_headline(db, ctx["token_b"]) is not None
    finally:
        db.close()


def test_the_landing_page_renders_the_right_organization(client):
    """End to end through the route, not just the service function."""
    ctx = _two_invitations()
    resp = client.get(f"/invite?token={ctx['token_a']}")
    assert resp.status_code == 200
    assert ctx["name_a"] in resp.text
    assert ctx["name_b"] not in resp.text
