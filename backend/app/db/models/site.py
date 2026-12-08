"""Public website CMS models (Phase 15 — D-059).

Platform-owned rows (no ``organization_id``): the public marketing site is
single-brand for now; tenant-branded sites remain a Phase 17 concern
(D-004). Markdown is rendered to HTML at write time and cached in
``body_html`` so requests never pay for parsing.
"""

import uuid as uuid_lib
from datetime import datetime

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import uuid7
from app.db.base import Base

_STATUS_CHECK = "status IN ('draft','published')"


class Page(Base):
    """A static marketing page — Home, Features, Pricing, … (system routes)."""

    __tablename__ = "pages"
    __table_args__ = (
        CheckConstraint(_STATUS_CHECK, name="ck_pages_status"),
        Index("uq_pages_slug", "slug", unique=True),
        Index("ix_pages_status_published", "status", "published_at"),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    meta_description: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    og_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    body_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_html: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="draft", server_default="draft"
    )
    # Launch pages are routes in the site shell — they can be edited but not
    # removed from the routing table.
    is_system: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    published_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )


class BlogPost(Base):
    """An article under /blog/{slug}."""

    __tablename__ = "blog_posts"
    __table_args__ = (
        CheckConstraint(_STATUS_CHECK, name="ck_blog_posts_status"),
        Index("uq_blog_posts_slug", "slug", unique=True),
        Index("ix_blog_posts_status_published", "status", "published_at"),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    meta_description: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    og_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    body_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_html: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="draft", server_default="draft"
    )
    author_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_blog_posts_author", ondelete="RESTRICT"),
        nullable=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )


class ContactMessage(Base):
    """A message sent from the public contact form (D-061).

    Stored first, emailed second: a mail outage must never swallow a
    learner's message, and the admin list is the durable record.
    """

    __tablename__ = "contact_messages"
    __table_args__ = (
        CheckConstraint(
            "status IN ('new','handled','spam')",
            name="ck_contact_messages_status",
        ),
        Index("ix_contact_messages_status_created", "status", "created_at"),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="new", server_default="new"
    )
    # Honeypot: bots fill every field they can see; humans never see this one.
    source_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    emailed_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
