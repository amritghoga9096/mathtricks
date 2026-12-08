"""mathematics content engine: nodes, questions, versions (Phase 6)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-08
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "content_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("difficulty", sa.Text(), nullable=True),
        sa.Column("estimated_minutes", sa.Integer(), nullable=True),
        sa.Column(
            "display_order", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="draft"
        ),
        sa.Column(
            "language", sa.Text(), nullable=False, server_default="en"
        ),
        sa.Column(
            "content_version", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.Column("deleted_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["content_nodes.id"], name="fk_content_nodes_parent",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"],
            name="fk_content_nodes_organization", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_content_nodes_created_by",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"], ["users.id"], name="fk_content_nodes_updated_by",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "type IN ('category','subcategory','topic','subtopic')",
            name="ck_content_nodes_type",
        ),
        sa.CheckConstraint(
            "status IN ('draft','published','archived')",
            name="ck_content_nodes_status",
        ),
        sa.CheckConstraint(
            "difficulty IS NULL OR difficulty IN ('beginner','intermediate','advanced','expert')",
            name="ck_content_nodes_difficulty",
        ),
    )
    op.create_index(
        "uq_content_nodes_parent_slug",
        "content_nodes",
        ["parent_id", "slug"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_index(
        "ix_content_nodes_parent_order", "content_nodes", ["parent_id", "display_order"]
    )
    op.create_index(
        "ix_content_nodes_org_status_type",
        "content_nodes",
        ["organization_id", "status", "type"],
    )

    op.create_table(
        "questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("answer", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("hint", sa.Text(), nullable=True),
        sa.Column("difficulty", sa.Text(), nullable=True),
        sa.Column("time_limit_seconds", sa.Integer(), nullable=True),
        sa.Column(
            "marks", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
        sa.Column(
            "scoring",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("status", sa.Text(), nullable=False, server_default="draft"),
        sa.Column(
            "language", sa.Text(), nullable=False, server_default="en"
        ),
        sa.Column(
            "content_version", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "source", sa.Text(), nullable=False, server_default="manual"
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.Column("deleted_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["node_id"], ["content_nodes.id"], name="fk_questions_node",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"],
            name="fk_questions_organization", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_questions_created_by",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"], ["users.id"], name="fk_questions_updated_by",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "type IN ('mcq','numeric','true_false','missing_number','calc_challenge')",
            name="ck_questions_type",
        ),
        sa.CheckConstraint(
            "status IN ('draft','published','archived')",
            name="ck_questions_status",
        ),
        sa.CheckConstraint(
            "difficulty IS NULL OR difficulty IN ('beginner','intermediate','advanced','expert')",
            name="ck_questions_difficulty",
        ),
        sa.CheckConstraint("marks > 0", name="ck_questions_marks_positive"),
    )
    op.create_index("ix_questions_node_status", "questions", ["node_id", "status"])
    op.create_index(
        "ix_questions_org_status", "questions", ["organization_id", "status"]
    )
    op.create_index("ix_questions_type", "questions", ["type"])

    op.create_table(
        "question_versions",
        sa.Column("question_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("content_version", sa.Integer(), primary_key=True),
        sa.Column(
            "snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("changed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "changed_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["question_id"], ["questions.id"], name="fk_question_versions_question",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "content_node_versions",
        sa.Column("node_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("content_version", sa.Integer(), primary_key=True),
        sa.Column(
            "snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("changed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "changed_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["node_id"], ["content_nodes.id"], name="fk_node_versions_node",
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    op.drop_table("content_node_versions")
    op.drop_table("question_versions")
    op.drop_table("questions")
    op.drop_table("content_nodes")
