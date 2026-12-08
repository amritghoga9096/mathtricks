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
from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.models.auth import UserRole
from app.db.models.orgs import MEMBER_STATUSES
from app.modules.auth import repositories as auth_repo
from app.modules.orgs import repositories as repo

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
    return member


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
    if status in ("active", "invited"):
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
