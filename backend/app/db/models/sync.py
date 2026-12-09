"""Offline sync tables (Phase 9) — DATABASE_SCHEMA §9.1/§9.2."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SyncEvent(Base):
    """Ingest log: one row per client event, deduped on (user, event)."""

    __tablename__ = "sync_events"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID] = mapped_column(nullable=False)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    device_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    client_timestamp: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="received", server_default="received"
    )
    result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("user_id", "event_id", name="uq_sync_events_user_event"),
        CheckConstraint(
            "type IN ('ATTEMPT','PROGRESS','ANALYTIC','PREFERENCE')",
            name="ck_sync_events_type",
        ),
        CheckConstraint(
            "status IN ('received','processed','rejected','quarantined')",
            name="ck_sync_events_status",
        ),
        # These two were created by migration 0007 but never mirrored in the
        # model, so autogenerate reported them as "to be removed" on every
        # run — drift that would have dropped them for real (D-084).
        Index("ix_sync_events_user_status_received", "user_id", "status", "received_at"),
        Index("ix_sync_events_user_seq", "user_id", "seq"),
        # Phase 18 (D-084): the worker drain is global ("next pending events
        # for anyone"), which the user_id-leading indexes above cannot serve.
        Index(
            "ix_sync_events_pending",
            "status",
            "received_at",
            postgresql_where=text("status = 'received'"),
        ),
    )


class SyncState(Base):
    """Per (user, device) sync watermark — §9.2."""

    __tablename__ = "sync_state"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    device_id: Mapped[str] = mapped_column(Text, nullable=False)
    last_seq: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    last_sync_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    server_watermark: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    client_state: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )

    __table_args__ = (
        PrimaryKeyConstraint("user_id", "device_id", name="pk_sync_state"),
    )
