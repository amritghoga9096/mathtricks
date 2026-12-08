"""Transactional email outbox (Phase 16, D-063).

Request handlers never talk to SMTP: they insert a row inside their own
transaction (so the mail and the token it carries commit together), and a
drain worker delivers it with retry/backoff. A mail outage can delay an
email but can never lose it — or turn a password reset into a 500.
"""

import uuid as uuid_lib
from datetime import datetime

from sqlalchemy import (
    TIMESTAMP,
    CheckConstraint,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import uuid7
from app.db.base import Base

_STATUS_CHECK = "status IN ('queued','sending','sent','failed')"


class EmailOutbox(Base):
    __tablename__ = "email_outbox"
    __table_args__ = (
        CheckConstraint(_STATUS_CHECK, name="ck_email_outbox_status"),
        Index("ix_email_outbox_status_due", "status", "next_attempt_at"),
        Index("ix_email_outbox_created", "created_at"),
    )

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    to_email: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    # Coarse label for support ("email_verify", "password_reset", "contact")
    template_key: Mapped[str] = mapped_column(
        Text, nullable=False, default="generic"
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="queued", server_default="queued"
    )
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    next_attempt_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )
