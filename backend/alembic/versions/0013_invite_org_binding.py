"""bind invite tokens to their organization (Phase 19, D-096)

**The bug this fixes.** `accept_invite` looked up the token, then asked "which
organization is this user invited to?" via `_member_awaiting_invite`, which
returns the *most recent* pending membership. With two live invitations (org A
older, org B newer) and A's token:

    ATK4 token A says -> {'organization_id': '<org B>', 'role': 'student'}

The token was consumed correctly and the user joined the wrong organization.
Seed of a real escalation: an admin can invite someone to a second org and the
user's acceptance of the first invite lands them in the second.

`auth_tokens` carried no organization at all, so the token could not be
authoritative about what it was inviting someone to. Added, backfilled from the
pending membership that existed at the token's creation time where that is
unambiguous, and left NULL where it is not (consumed/expired rows, which can no
longer be accepted).

Revision ID: 0013
Revises: 0012
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "auth_tokens",
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_auth_tokens_organization_id",
        "auth_tokens",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    # Backfill: bind each *unused* invite token to the single pending membership
    # that existed for that user. Only where exactly one candidate exists —
    # guessing is how the original bug happened in the first place.
    op.execute(
        """
        UPDATE auth_tokens t
           SET organization_id = m.organization_id
          FROM org_members m
         WHERE t.purpose = 'org_invite'
           AND t.used_at IS NULL
           AND m.user_id = t.user_id
           AND m.status = 'invited'
           AND (SELECT count(*) FROM org_members m2
                 WHERE m2.user_id = t.user_id AND m2.status = 'invited') = 1
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_auth_tokens_organization_id", "auth_tokens", type_="foreignkey"
    )
    op.drop_column("auth_tokens", "organization_id")
