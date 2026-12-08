"""organizations, membership and plans — DATABASE_SCHEMA.md §2.5/§2.6 (Phase 17).

Membership is modelled twice on purpose, and the duplication is documented
rather than accidental:

- `user_roles.organization_id` is the *authorization* fact (what a person may
  do, enforced by `require_permission`).
- `org_members` is the *roster* fact (who belongs, when they joined, who
  invited them, and whether the invitation is still pending).

They are written together by `app/modules/orgs/service.py`. Keeping one
without the other is never meaningful: a roster entry with no role grants
nothing, and a role with no roster entry would be invisible on the members
page.
"""

import uuid as uuid_lib
from datetime import datetime

from sqlalchemy import TIMESTAMP, CheckConstraint, Index, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import uuid7
from app.db.base import Base

MEMBER_STATUSES = ("invited", "active", "suspended", "removed")


class OrgMember(Base):
    __tablename__ = "org_members"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    organization_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    role_key: Mapped[str] = mapped_column(Text, nullable=False, default="student")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")
    invited_by: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    joined_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("uq_org_members_org_user", "organization_id", "user_id", unique=True),
        Index("ix_org_members_user_id", "user_id"),
        Index("ix_org_members_org_status", "organization_id", "status"),
        CheckConstraint(
            "status IN ('invited','active','suspended','removed')",
            name="ck_org_members_status",
        ),
        CheckConstraint(
            "status <> 'active' OR joined_at IS NOT NULL",
            name="ck_org_members_joined",
        ),
    )


class SubscriptionPlan(Base):
    """Plan catalogue — no payment provider is wired (D-068 §4).

    `price_cents` is here so the admin page can show a price; nothing
    charges it. Publishing a plan without a billing integration would be a
    promise the system cannot keep, so the UI labels it "catalogue only".
    """

    __tablename__ = "subscription_plans"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    price_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    currency: Mapped[str] = mapped_column(
        Text, nullable=False, default="INR", server_default="INR"
    )
    seats: Mapped[int | None] = mapped_column(Integer, nullable=True)
    features: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=text("true"),
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )
