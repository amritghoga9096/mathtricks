"""Content engine tables — DATABASE_SCHEMA.md §3."""

import uuid as uuid_lib
from datetime import datetime

from sqlalchemy import (
    TIMESTAMP,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import uuid7
from app.db.base import Base


class ContentNode(Base):
    __tablename__ = "content_nodes"
    __table_args__ = (
        CheckConstraint(
            "type IN ('category','subcategory','topic','subtopic')",
            name="ck_content_nodes_type",
        ),
        CheckConstraint(
            "status IN ('draft','published','archived')",
            name="ck_content_nodes_status",
        ),
        CheckConstraint(
            "difficulty IS NULL OR difficulty IN "
            "('beginner','intermediate','advanced','expert')",
            name="ck_content_nodes_difficulty",
        ),
        Index(
            "uq_content_nodes_parent_slug",
            "parent_id",
            "slug",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_content_nodes_parent_order", "parent_id", "display_order"),
        # Phase 18 (D-084): student browsing reads only the published slice.
        Index(
            "ix_content_nodes_published",
            "organization_id",
            "type",
            "display_order",
            postgresql_where=text("status = 'published' AND deleted_at IS NULL"),
        ),
        Index(
            "ix_content_nodes_org_status_type",
            "organization_id",
            "status",
            "type",
        ),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    parent_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_nodes.id", name="fk_content_nodes_parent", ondelete="RESTRICT"),
        nullable=True,
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    content: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    difficulty: Mapped[str | None] = mapped_column(Text, nullable=True)
    estimated_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="draft", server_default="draft"
    )
    language: Mapped[str] = mapped_column(
        Text, nullable=False, default="en", server_default="en"
    )
    content_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    organization_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", name="fk_content_nodes_organization",
                   ondelete="SET NULL"),
        nullable=True,
    )
    # column is "metadata" (schema); attribute named `meta` — `metadata` is
    # reserved by SQLAlchemy declarative.
    meta: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )
    created_by: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_content_nodes_created_by", ondelete="SET NULL"),
        nullable=True,
    )
    updated_by: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_content_nodes_updated_by", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint(
            "type IN ('mcq','numeric','true_false','missing_number','calc_challenge')",
            name="ck_questions_type",
        ),
        CheckConstraint(
            "status IN ('draft','published','archived')",
            name="ck_questions_status",
        ),
        CheckConstraint(
            "difficulty IS NULL OR difficulty IN "
            "('beginner','intermediate','advanced','expert')",
            name="ck_questions_difficulty",
        ),
        CheckConstraint("marks > 0", name="ck_questions_marks_positive"),
        Index("ix_questions_node_status", "node_id", "status"),
        Index("ix_questions_org_status", "organization_id", "status"),
        Index("ix_questions_type", "type"),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    node_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_nodes.id", name="fk_questions_node", ondelete="RESTRICT"),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[dict] = mapped_column(JSONB, nullable=False)
    options: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    # D-168: visual questions (diagrams/maps). https URL only — validated in
    # the admin form and the CSV/XLSX import, not at the DB layer.
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str | None] = mapped_column(Text, nullable=True)
    time_limit_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    marks: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    scoring: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="draft", server_default="draft"
    )
    language: Mapped[str] = mapped_column(
        Text, nullable=False, default="en", server_default="en"
    )
    content_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    organization_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", name="fk_questions_organization",
                   ondelete="SET NULL"),
        nullable=True,
    )
    source: Mapped[str] = mapped_column(
        Text, nullable=False, default="manual", server_default="manual"
    )
    meta: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )
    created_by: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_questions_created_by", ondelete="SET NULL"),
        nullable=True,
    )
    updated_by: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_questions_updated_by", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )


class QuestionVersion(Base):
    __tablename__ = "question_versions"

    question_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", name="fk_question_versions_question",
                   ondelete="CASCADE"),
        primary_key=True,
    )
    content_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    changed_by: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    changed_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )


class ContentNodeVersion(Base):
    __tablename__ = "content_node_versions"

    node_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_nodes.id", name="fk_node_versions_node",
                   ondelete="CASCADE"),
        primary_key=True,
    )
    content_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    changed_by: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    changed_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
