"""Question image URL — D-168 (aspirant quiz hub: visual questions)

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-18

A quiz for aspirants is not only text: diagrams, maps, figures. The column is
nullable and unbounded (an https URL; the admin form and the CSV/XLSX import
both validate the scheme), so existing rows need no backfill and the app
payload simply gains a key older clients ignore.
"""

import sqlalchemy as sa

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("image_url", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("questions", "image_url")
