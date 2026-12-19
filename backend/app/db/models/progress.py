"""Progress & level unlock engine models (Phase 7 — DATABASE_SCHEMA §4).

`levels.badge_id` deferred to Phase 8 (badges table not yet created).
"""

import uuid as uuid_lib
from datetime import datetime

from sqlalchemy import (
    TIMESTAMP,
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import uuid7
from app.db.base import Base


class Level(Base):
    __tablename__ = "levels"
    __table_args__ = (
        CheckConstraint(
            "min_accuracy_pct >= 0 AND min_accuracy_pct <= 100",
            name="ck_levels_min_accuracy",
        ),
        CheckConstraint(
            "min_passing_score >= 0", name="ck_levels_min_passing",
        ),
        CheckConstraint("question_count >= 1", name="ck_levels_question_count"),
        CheckConstraint(
            "availability IN ('always','scheduled')",
            name="ck_levels_availability",
        ),
        CheckConstraint(
            "status IN ('draft','published')", name="ck_levels_status",
        ),
        Index("ix_levels_node_order", "node_id", "display_order"),
        Index("ix_levels_org_status", "organization_id", "status"),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    node_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_nodes.id", name="fk_levels_node",
                   ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    question_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default=text("10")
    )
    time_limit_seconds: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    min_accuracy_pct: Mapped[int] = mapped_column(
        Integer, nullable=False, default=70, server_default=text("70")
    )
    min_passing_score: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    required_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    max_retries: Mapped[int | None] = mapped_column(Integer, nullable=True)
    xp_reward: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default=text("0")
    )
    coin_reward: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default=text("0")
    )
    # {"mode": "prerequisites", "levels": [...]} or
    # {"mode": "score", "level_id": ..., "min_score": ...}; {} = always
    unlock_rule: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    availability: Mapped[str] = mapped_column(
        Text, nullable=False, default="always", server_default="always"
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="draft", server_default="draft"
    )
    content_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    organization_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", name="fk_levels_organization",
                   ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"),
        onupdate=text("now()"),
    )


class LevelPrerequisite(Base):
    __tablename__ = "level_prerequisites"
    __table_args__ = (
        CheckConstraint(
            "level_id <> prereq_level_id", name="ck_level_prereq_self",
        ),
    )

    level_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("levels.id", name="fk_level_prereq_level",
                   ondelete="CASCADE"),
        primary_key=True,
    )
    prereq_level_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("levels.id", name="fk_level_prereq_prereq",
                   ondelete="CASCADE"),
        primary_key=True,
    )


class PracticeSession(Base):
    __tablename__ = "practice_sessions"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('level','free','sprint','daily_challenge')",
            name="ck_sessions_mode",
        ),
        CheckConstraint(
            "status IN ('in_progress','completed','abandoned')",
            name="ck_sessions_status",
        ),
        CheckConstraint(
            "source IN ('online','offline')", name="ck_sessions_source",
        ),
        Index("ix_sessions_user_started", "user_id",
              text("started_at DESC")),
        Index("ix_sessions_mode_started", "mode", text("started_at DESC")),
        Index("ix_sessions_org_started", "organization_id",
              text("started_at DESC")),
        # Phase 18 (D-084): every session start looks for the one active
        # session; partial so finished sessions do not bloat the index.
        Index(
            "ix_sessions_user_active",
            "user_id",
            "started_at",
            postgresql_where=text("status = 'in_progress'"),
        ),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_sessions_user", ondelete="RESTRICT"),
        nullable=False,
    )
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    level_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("levels.id", name="fk_sessions_level", ondelete="SET NULL"),
        nullable=True,
    )
    node_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_nodes.id", name="fk_sessions_node",
                   ondelete="SET NULL"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="in_progress", server_default="in_progress"
    )
    total_questions: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    answered: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    correct_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    score: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    duration_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source: Mapped[str] = mapped_column(
        Text, nullable=False, default="online", server_default="online"
    )
    organization_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", name="fk_sessions_organization",
                   ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint(
            "source IN ('online','offline')", name="ck_attempts_source",
        ),
        CheckConstraint(
            "validation_status IN ('accepted','rejected','quarantined')",
            name="ck_attempts_validation_status",
        ),
        # duplicate-sync guard (OFFLINE_SYNC_DESIGN §5)
        UniqueConstraint(
            "user_id", "event_id", name="uq_attempts_user_event",
        ),
        Index("ix_attempts_user_answered", "user_id",
              text("answered_at DESC")),
        Index("ix_attempts_question", "question_id"),
        Index("ix_attempts_session", "session_id"),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    event_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_attempts_user", ondelete="RESTRICT"),
        nullable=False,
    )
    session_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("practice_sessions.id", name="fk_attempts_session",
                   ondelete="SET NULL"),
        nullable=True,
    )
    question_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", name="fk_attempts_question",
                   ondelete="RESTRICT"),
        nullable=False,
    )
    answer_given: Mapped[dict] = mapped_column(
        JSONB, nullable=False
    )
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    time_spent_ms: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default=text("0")
    )
    answered_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )
    client_timestamp: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    processed_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
    source: Mapped[str] = mapped_column(
        Text, nullable=False, default="online", server_default="online"
    )
    content_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    validation_status: Mapped[str] = mapped_column(
        Text, nullable=False, default="accepted", server_default="accepted"
    )
    organization_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", name="fk_attempts_organization",
                   ondelete="SET NULL"),
        nullable=True,
    )


class UserLevelProgress(Base):
    __tablename__ = "user_level_progress"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress','completed')",
            name="ck_progress_status",
        ),
        Index("ix_progress_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_progress_user", ondelete="RESTRICT"),
        primary_key=True,
    )
    level_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("levels.id", name="fk_progress_level", ondelete="CASCADE"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="in_progress", server_default="in_progress"
    )
    attempts_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    best_score: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    best_accuracy_pct: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    # server-authored rows are confirmed; offline provisional rows (Phase 9)
    # are inserted with confirmed=false until sync confirms them
    confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"),
        onupdate=text("now()"),
    )


class LevelAdUnlock(Base):
    """A level the learner unlocked by watching a rewarded ad (D-169).

    Unlock state is derived from rules + progress on read; this table is
    the one stored exception, unique per (user, level).
    """

    __tablename__ = "user_level_ad_unlocks"
    __table_args__ = (UniqueConstraint("user_id", "level_id", name="uq_ad_unlock_user_level"),)

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    level_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("levels.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )
