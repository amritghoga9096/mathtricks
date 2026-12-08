"""public website CMS: pages + blog_posts + contact_messages (Phase 15)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-08

Two platform-owned tables (no organization_id — the public site is
single-brand until tenant sites in Phase 17, D-004).

- pages: the eight launch routes (home, features, pricing, about, contact,
  faq, privacy, terms). ``is_system`` marks rows that map to a route in the
  site shell: they stay editable but are never deleted by the CMS.
- blog_posts: articles under /blog/{slug}, with an optional author FK.

Both cache rendered HTML (``body_html``) so markdown is parsed at write
time, never per request. ``status`` is draft|published; only published rows
are ever queried by the public routes or the sitemap.

- contact_messages: submissions from the public contact form (D-061).
  Message is persisted first and emailed second, so a mail outage never
  loses an enquiry; admins triage from /admin/messages.

The ``cms.manage`` permission used by the admin editor was already seeded
in 0002 (ROLE_PERMS grants it to platform admins), so no permission data
changes are needed here.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_STATUS_SQL = "('draft','published')"


def upgrade() -> None:
    op.create_table(
        "pages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column(
            "meta_description", sa.Text(), nullable=False, server_default=""
        ),
        sa.Column("og_image_url", sa.Text(), nullable=True),
        sa.Column("body_md", sa.Text(), nullable=False, server_default=""),
        sa.Column("body_html", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="draft"
        ),
        sa.Column(
            "is_system",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "published_at", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(f"status IN {_STATUS_SQL}", name="ck_pages_status"),
    )
    op.create_index("uq_pages_slug", "pages", ["slug"], unique=True)
    op.create_index(
        "ix_pages_status_published", "pages", ["status", "published_at"]
    )

    op.create_table(
        "blog_posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "meta_description", sa.Text(), nullable=False, server_default=""
        ),
        sa.Column("og_image_url", sa.Text(), nullable=True),
        sa.Column("body_md", sa.Text(), nullable=False, server_default=""),
        sa.Column("body_html", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="draft"
        ),
        sa.Column(
            "author_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey(
                "users.id", name="fk_blog_posts_author", ondelete="RESTRICT"
            ),
            nullable=True,
        ),
        sa.Column(
            "published_at", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            f"status IN {_STATUS_SQL}", name="ck_blog_posts_status"
        ),
    )
    op.create_index("uq_blog_posts_slug", "blog_posts", ["slug"], unique=True)
    op.create_index(
        "ix_blog_posts_status_published",
        "blog_posts",
        ["status", "published_at"],
    )


    op.create_table(
        "contact_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="new"
        ),
        sa.Column("source_path", sa.Text(), nullable=True),
        sa.Column("ip_hash", sa.Text(), nullable=True),
        sa.Column(
            "emailed_at", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('new','handled','spam')",
            name="ck_contact_messages_status",
        ),
    )
    op.create_index(
        "ix_contact_messages_status_created",
        "contact_messages",
        ["status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_contact_messages_status_created", table_name="contact_messages"
    )
    op.drop_table("contact_messages")
    op.drop_index("ix_blog_posts_status_published", table_name="blog_posts")
    op.drop_index("uq_blog_posts_slug", table_name="blog_posts")
    op.drop_table("blog_posts")
    op.drop_index("ix_pages_status_published", table_name="pages")
    op.drop_index("uq_pages_slug", table_name="pages")
    op.drop_table("pages")
