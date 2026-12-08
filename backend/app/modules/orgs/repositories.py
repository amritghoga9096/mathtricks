"""Organization, membership and plan queries (Phase 17, D-068 §3–4)."""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.ids import uuid7
from app.db.models.organization import Organization
from app.db.models.orgs import OrgMember, SubscriptionPlan
from app.db.models.user import User

# --- organizations -----------------------------------------------------------

def list_organizations(db: Session) -> list[Organization]:
    return list(
        db.execute(select(Organization).order_by(Organization.name)).scalars().all()
    )


def get_organization(db: Session, org_id: uuid.UUID) -> Organization | None:
    return db.execute(
        select(Organization).where(Organization.id == org_id)
    ).scalar_one_or_none()


def get_organization_by_slug(db: Session, slug: str) -> Organization | None:
    return db.execute(
        select(Organization).where(Organization.slug == slug.lower())
    ).scalar_one_or_none()


def create_organization(
    db: Session, *, name: str, slug: str, plan_id: uuid.UUID | None
) -> Organization:
    org = Organization(
        id=uuid7(), name=name.strip(), slug=slug.strip().lower(), plan_id=plan_id
    )
    db.add(org)
    db.flush()
    return org


# --- membership --------------------------------------------------------------

def get_member(
    db: Session, org_id: uuid.UUID, user_id: uuid.UUID
) -> OrgMember | None:
    return db.execute(
        select(OrgMember).where(
            OrgMember.organization_id == org_id, OrgMember.user_id == user_id
        )
    ).scalar_one_or_none()


def list_members(
    db: Session, org_id: uuid.UUID, status: str | None = None
) -> list[tuple[OrgMember, User]]:
    stmt = (
        select(OrgMember, User)
        .join(User, User.id == OrgMember.user_id)
        .where(OrgMember.organization_id == org_id)
        .order_by(OrgMember.created_at)
    )
    if status:
        stmt = stmt.where(OrgMember.status == status)
    return [tuple(row) for row in db.execute(stmt).all()]


def count_members(db: Session, org_id: uuid.UUID, status: str | None = "active") -> int:
    stmt = select(func.count()).select_from(OrgMember).where(
        OrgMember.organization_id == org_id
    )
    if status:
        stmt = stmt.where(OrgMember.status == status)
    return int(db.execute(stmt).scalar_one())


def upsert_member(
    db: Session,
    *,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    role_key: str,
    status: str,
    invited_by: uuid.UUID | None,
    joined_at: datetime | None,
) -> OrgMember:
    member = get_member(db, org_id, user_id)
    if member is None:
        member = OrgMember(
            id=uuid7(),
            organization_id=org_id,
            user_id=user_id,
            role_key=role_key,
            status=status,
            invited_by=invited_by,
            joined_at=joined_at,
        )
        db.add(member)
    else:
        member.role_key = role_key
        member.status = status
        if joined_at is not None:
            member.joined_at = joined_at
    db.flush()
    return member


# --- plans -------------------------------------------------------------------

def list_plans(db: Session, active_only: bool = True) -> list[SubscriptionPlan]:
    stmt = select(SubscriptionPlan).order_by(SubscriptionPlan.price_cents)
    if active_only:
        stmt = stmt.where(SubscriptionPlan.is_active.is_(True))
    return list(db.execute(stmt).scalars().all())


def get_plan_by_key(db: Session, key: str) -> SubscriptionPlan | None:
    return db.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.key == key)
    ).scalar_one_or_none()
