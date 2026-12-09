"""single-use TOTP steps (Phase 21, D-101)

**The bug this fixes.** A TOTP code is valid for its 30-second step, and both
verification paths pass `valid_window=1`, so the same six digits authenticate
for roughly 90 seconds. Nothing recorded that a step had been *spent*:

    challenge #1 (legit):        200 session family issued: True
    challenge #2 (SAME code):    200 session family issued: True
    replayed session can call /auth/me: 200

Two independent session families from one code, and the `mfa_pending` token is
valid for 5 minutes — so the same eavesdropped code, or the same phished code,
or the same code typed once in front of someone, could be replayed many times.

A code is a one-time password. It has to die once used, which needs a place to
record "spent" that survives across processes. Primary key is (user_id, step):
claiming a step is an INSERT that can only succeed once — the same
database-arbitrated shape as D-097/D-099, chosen for the same reason.

No backfill: the table starts empty, which is correct — no step has been
recorded as spent yet, and the worst case for an in-flight code is that its
first use after deploy is still free.

Revision ID: 0014
Revises: 0013
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mfa_used_steps",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("user_id", "step", name="pk_mfa_used_steps"),
    )
    # Housekeeping: expired steps are pruned by age, not by user.
    op.create_index("ix_mfa_used_steps_created_at", "mfa_used_steps", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_mfa_used_steps_created_at", table_name="mfa_used_steps")
    op.drop_table("mfa_used_steps")
