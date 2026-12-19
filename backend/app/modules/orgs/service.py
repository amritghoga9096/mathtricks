"""Organization lifecycle rules (Phase 17, D-068 §3).

Two invariants are enforced here rather than in the router, because both are
easy to get subtly wrong and both are security-relevant:

1. **Roster and grants move together.** Adding a member writes `org_members`
   *and* the `user_roles` row scoped to that org; removing one deletes both.
   The old behaviour of granting a role without a roster entry is what made
   the D-067 escalation invisible.
2. **The last owner cannot be removed or demoted.** An org with no owner is
   unreachable — nobody can manage it again without platform intervention.
"""

import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import generate_opaque_token, hash_opaque_token
from app.db.models.auth import UserRole
from app.db.models.orgs import MEMBER_STATUSES
from app.modules.auth import repositories as auth_repo
from app.modules.email import outbox
from app.modules.orgs import repositories as repo
from app.modules.site.branding import branding_name

ASSIGNABLE_ROLES = ("org_owner", "org_admin", "teacher", "manager", "student")
OWNER_ROLES = ("org_owner",)

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def validate_slug(slug: str) -> str:
    slug = (slug or "").strip().lower()
    if not (3 <= len(slug) <= 40):
        raise AppError(400, "validation_error", "Slug must be 3–40 characters")
    if not SLUG_RE.match(slug):
        raise AppError(
            400,
            "validation_error",
            "Slug may use lower-case letters, digits and single hyphens",
        )
    return slug


def create_organization(
    db: Session,
    *,
    name: str,
    slug: str,
    plan_key: str | None,
    owner_user_id: uuid.UUID | None,
) -> "object":
    name = (name or "").strip()
    if not (2 <= len(name) <= 80):
        raise AppError(400, "validation_error", "Name must be 2–80 characters")
    slug = validate_slug(slug)
    if repo.get_organization_by_slug(db, slug) is not None:
        raise AppError(409, "slug_taken", "That slug is already in use")

    plan_id = None
    if plan_key:
        plan = repo.get_plan_by_key(db, plan_key)
        if plan is None:
            raise AppError(400, "validation_error", "Unknown plan")
        plan_id = plan.id

    org = repo.create_organization(db, name=name, slug=slug, plan_id=plan_id)
    if owner_user_id is not None:
        _ensure_user_exists(db, owner_user_id)
        add_member(
            db,
            org_id=org.id,
            user_id=owner_user_id,
            role_key="org_owner",
            invited_by=None,
            status="active",
        )
    return org


def _ensure_user_exists(db: Session, user_id: uuid.UUID) -> None:
    if auth_repo.get_user_by_id(db, user_id) is None:
        raise AppError(404, "not_found", "User not found")


def add_member(
    db: Session,
    *,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    role_key: str,
    invited_by: uuid.UUID | None,
    status: str = "active",
) -> "object":
    if role_key not in ASSIGNABLE_ROLES:
        raise AppError(400, "validation_error", "Unknown role")
    if status not in MEMBER_STATUSES:
        raise AppError(400, "validation_error", "Unknown membership status")
    _ensure_user_exists(db, user_id)

    joined_at = _now() if status == "active" else None
    member = repo.upsert_member(
        db,
        org_id=org_id,
        user_id=user_id,
        role_key=role_key,
        status=status,
        invited_by=invited_by,
        joined_at=joined_at,
    )
    # Roster + grants move together (invariant 1). A removed member keeps no
    # grants at all, which is what "removed" has to mean.
    _sync_grants(db, org_id=org_id, user_id=user_id, role_key=role_key, status=status)
    if status == "active":
        # `users.organization_id` is the denormalised "home tenant" the
        # leaderboard filters on (D-074). Set it for every active membership,
        # not only for people who arrived through an invitation — otherwise a
        # member added directly would never appear on their own school board.
        _point_home_tenant(db, user_id=user_id, org_id=org_id)
    return member


def _point_home_tenant(db: Session, *, user_id: uuid.UUID, org_id: uuid.UUID) -> None:
    """Home tenant for filtering; never overwrites an existing different one.

    A person can belong to several orgs, but the "home" pointer is single —
    whichever they joined first wins, so the pointer is stable rather than
    flipping with unrelated admin edits.
    """
    user = auth_repo.get_user_by_id(db, user_id)
    if user is not None and user.organization_id is None:
        user.organization_id = org_id


def _sync_grants(
    db: Session,
    *,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    role_key: str,
    status: str,
) -> None:
    db.execute(
        delete(UserRole).where(
            UserRole.user_id == user_id, UserRole.organization_id == org_id
        )
    )
    # Only an accepted membership grants anything. `invited` deliberately
    # holds no permission: the invitee has not agreed yet, and a pending row
    # that already grants access would be a hole if an admin typo'd an email.
    if status == "active":
        auth_repo.assign_role(
            db, user_id=user_id, role_key=role_key, organization_id=org_id
        )


def remove_member(
    db: Session, *, org_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    member = repo.get_member(db, org_id, user_id)
    if member is None:
        raise AppError(404, "not_found", "Member not found")
    if member.role_key in OWNER_ROLES:
        _guard_last_owner(db, org_id, exclude_user_id=user_id)
    repo.upsert_member(
        db,
        org_id=org_id,
        user_id=user_id,
        role_key=member.role_key,
        status="removed",
        invited_by=member.invited_by,
        joined_at=None,
    )
    _sync_grants(
        db, org_id=org_id, user_id=user_id, role_key=member.role_key, status="removed"
    )
    # The users table carries a denormalised pointer for convenience; clear it
    # only when it still points at this org.
    user = auth_repo.get_user_by_id(db, user_id)
    if user is not None and user.organization_id == org_id:
        user.organization_id = None


def _guard_last_owner(
    db: Session, org_id: uuid.UUID, *, exclude_user_id: uuid.UUID
) -> None:
    others = [
        m
        for m, _ in repo.list_members(db, org_id, status="active")
        if m.role_key in OWNER_ROLES and m.user_id != exclude_user_id
    ]
    if not others:
        raise AppError(
            409,
            "last_owner",
            "An organization must keep at least one owner",
        )


def change_role(
    db: Session, *, org_id: uuid.UUID, user_id: uuid.UUID, role_key: str
) -> None:
    if role_key not in ASSIGNABLE_ROLES:
        raise AppError(400, "validation_error", "Unknown role")
    member = repo.get_member(db, org_id, user_id)
    if member is None:
        raise AppError(404, "not_found", "Member not found")
    if member.role_key in OWNER_ROLES and role_key not in OWNER_ROLES:
        _guard_last_owner(db, org_id, exclude_user_id=user_id)
    repo.upsert_member(
        db,
        org_id=org_id,
        user_id=user_id,
        role_key=role_key,
        status=member.status,
        invited_by=member.invited_by,
        joined_at=member.joined_at,
    )
    _sync_grants(
        db,
        org_id=org_id,
        user_id=user_id,
        role_key=role_key,
        status=member.status,
    )


def set_status(db: Session, *, org_id: uuid.UUID, status: str) -> None:
    if status not in ("active", "trial", "suspended"):
        raise AppError(400, "validation_error", "Unknown organization status")
    org = repo.get_organization(db, org_id)
    if org is None:
        raise AppError(404, "not_found", "Organization not found")
    org.status = status


def set_plan(db: Session, *, org_id: uuid.UUID, plan_key: str | None) -> None:
    org = repo.get_organization(db, org_id)
    if org is None:
        raise AppError(404, "not_found", "Organization not found")
    if not plan_key:
        org.plan_id = None
        return
    plan = repo.get_plan_by_key(db, plan_key)
    if plan is None:
        raise AppError(400, "validation_error", "Unknown plan")
    org.plan_id = plan.id


# --- invitations (Phase 17 slice 4, D-072) -----------------------------------

INVITE_TTL = timedelta(days=7)


def invite_member(
    db: Session,
    *,
    org_id: uuid.UUID,
    email: str,
    role_key: str,
    invited_by: uuid.UUID,
) -> "object":
    """Invite by email: roster row `invited` + a single-use token + one mail.

    The roster row, the token and the queued email are written in the caller's
    transaction, so a member can never appear as invited without a usable link
    (D-063's rule, applied to invitations).

    An address without an account gets an account-less invitation: the token
    row needs a `user_id`, and inventing one would create ghost users, so the
    invite is refused with a clear message instead. That keeps the data model
    honest — the admin adds the account first (register page) and then invites.
    """
    if role_key not in ASSIGNABLE_ROLES:
        raise AppError(400, "validation_error", "Unknown role")
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise AppError(400, "validation_error", "Enter a valid email address")

    org = repo.get_organization(db, org_id)
    if org is None:
        raise AppError(404, "not_found", "Organization not found")

    user = auth_repo.get_user_by_email(db, email)
    if user is None:
        raise AppError(
            400,
            "validation_error",
            "No account with that email yet — ask them to sign up first",
        )

    existing = repo.get_member(db, org_id, user.id)
    if existing is not None and existing.status == "active":
        raise AppError(409, "already_member", "That person is already a member")

    member = add_member(
        db,
        org_id=org_id,
        user_id=user.id,
        role_key=role_key,
        invited_by=invited_by,
        status="invited",
    )
    raw = generate_opaque_token()
    auth_repo.create_auth_token(
        db,
        user_id=user.id,
        purpose="org_invite",
        token_hash=hash_opaque_token(raw),
        expires_at=_now() + INVITE_TTL,
        # The token must be authoritative about which org it invites to (D-096).
        organization_id=org_id,
    )
    settings = get_settings()
    outbox.enqueue(
        db,
        to=user.email,
        subject=f"You are invited to {org.name} on {branding_name()}",
        body=(
            f"{org.name} invited you to join as {role_key.replace('_', ' ')}.\n\n"
            f"Accept the invitation:\n"
            f"{settings.public_site_url}/invite?token={raw}\n\n"
            "This link expires in 7 days and can be used once. "
            "If you were not expecting this, you can ignore this email."
        ),
        template_key="org_invite",
    )
    return member


def invite_headline_unbound(db: Session, token: str) -> dict | None:
    """`invite_headline` for a visitor who has no session yet (D-140).

    The landing page is reached from a link in an email, by someone who is not
    signed in -- so there is no tenant to bind, and every read below is an
    identity read: the token, the membership it points at, the org it names.
    Under RLS all three are invisible, and the page told the visitor their
    **valid** invitation had expired.

    Same function, one narrow window, nothing else changed.
    """
    from app.db.rls import identity_scope

    with identity_scope(db):
        return invite_headline(db, token)


def acceptance_headline_unbound(db: Session, token: str) -> dict | None:
    """`invite_headline` for the failed-POST message on the same page.

    Without it the re-render after a bad password showed "You have been invited
    as ." -- a blank organization and a blank role, which is D-103's consent
    defect (the page must describe what you are agreeing to) arriving by a
    different route.
    """
    from app.db.rls import identity_scope

    with identity_scope(db):
        return invite_headline(db, token)


def accept_invite_unbound(db: Session, *, token: str, user_id: uuid.UUID) -> dict:
    """`accept_invite` for the invitee, who is by definition un-tenanted (D-140).

    The membership being accepted is the row the policy hides: `org_members` and
    `user_roles` are tenant-scoped, and the person accepting is not yet in the
    tenant. Called inside one window so the join is atomic with the reads that
    justify it; the caller commits outside.
    """
    from app.db.rls import identity_scope

    with identity_scope(db):
        return accept_invite(db, token=token, user_id=user_id)


def invite_headline(db: Session, token: str) -> dict | None:
    """Who/what this invitation is for — for the landing page, nothing else.

    Takes the caller's session (no hidden connection) and reads only what the
    page shows; it never mutates and never consumes the token.

    Resolved through `_member_for_invite` on the token's own organization, not
    `_member_awaiting_invite` (D-103). The latter returns the *most recent*
    pending membership, so with two live invitations this page named one org
    and `accept_invite` joined another — the token for org A showed "Join org
    B" and then made the person a member of org A, in this case in a higher
    role than the one displayed. A page that misstates what someone is
    agreeing to is not a cosmetic bug; D-096 fixed the join and left the
    sentence describing it wrong.
    """
    row = auth_repo.get_auth_token(db, hash_opaque_token(token), "org_invite")
    if row is None or row.used_at is not None:
        return None
    if row.expires_at <= _now():
        return None
    member = _member_for_invite(db, row.user_id, row.organization_id)
    if member is None:
        return None
    org = repo.get_organization(db, member.organization_id)
    user = auth_repo.get_user_by_id(db, row.user_id)
    if org is None:
        return None
    return {
        "organization_name": org.name,
        "role_label": member.role_key.replace("_", " "),
        "invitee_email": user.email if user else "",
    }


def accept_invite(db: Session, *, token: str, user_id: uuid.UUID) -> dict:
    """Consume an invitation token; only the invited account may accept it."""
    row = auth_repo.get_auth_token(db, hash_opaque_token(token), "org_invite")
    if row is None:
        raise AppError(400, "invalid_token", "This invitation link is invalid or expired")
    if row.user_id != user_id:
        # Do NOT consume someone else's token — the real invitee may still
        # have it. The message stays generic on purpose: a specific "this is
        # for another account" would let a stranger confirm that an address
        # they typed holds a live invitation (D-072).
        raise AppError(
            400, "invalid_token", "This invitation link is invalid or expired"
        )
    # The token says which org it is for (D-096). Falling back to "whatever is
    # pending" is what joined users to the wrong org when they held two live
    # invitations; the fallback exists only for tokens minted before the column.
    member = _member_for_invite(db, user_id, row.organization_id)
    if member is None:
        raise AppError(
            400,
            "invalid_token",
            "This invitation is no longer valid — ask an admin to resend it",
        )
    if not auth_repo.consume_auth_token(db, row):
        raise AppError(400, "invalid_token", "This invitation link is invalid or expired")
    repo.upsert_member(
        db,
        org_id=member.organization_id,
        user_id=user_id,
        role_key=member.role_key,
        status="active",
        invited_by=member.invited_by,
        joined_at=_now(),
    )
    _sync_grants(
        db,
        org_id=member.organization_id,
        user_id=user_id,
        role_key=member.role_key,
        status="active",
    )
    user = auth_repo.get_user_by_id(db, user_id)
    if user is not None and user.organization_id is None:
        user.organization_id = member.organization_id
    return {"organization_id": str(member.organization_id), "role": member.role_key}


def _member_for_invite(
    db: Session, user_id: uuid.UUID, organization_id: uuid.UUID | None
):
    """The pending membership this specific invite token refers to (D-096).

    `organization_id` comes from the token. Only when the token predates the
    column (NULL) do we fall back to the old "most recent pending" behaviour,
    and even that is limited to the case where it cannot be ambiguous.
    """
    if organization_id is not None:
        for member, _ in _all_members_of(db, user_id):
            if member.organization_id == organization_id and member.status == "invited":
                return member
        return None
    return _member_awaiting_invite(db, user_id)


def _member_awaiting_invite(db: Session, user_id: uuid.UUID):
    """Most recent pending invitation for this user, if any."""
    pending = [
        m
        for m, _ in _all_members_of(db, user_id)
        if m.status == "invited"
    ]
    if not pending:
        return None
    return sorted(pending, key=lambda m: m.created_at)[-1]


def _all_members_of(db: Session, user_id: uuid.UUID):
    from app.db.models.orgs import OrgMember
    from app.db.models.user import User

    rows = db.execute(
        select(OrgMember, User)
        .join(User, User.id == OrgMember.user_id)
        .where(OrgMember.user_id == user_id)
    ).all()
    return [tuple(r) for r in rows]
