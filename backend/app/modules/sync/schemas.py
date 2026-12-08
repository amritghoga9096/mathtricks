"""Sync API contracts (Phase 9, D-036/D-037) — OFFLINE_SYNC_DESIGN §4."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SyncEventIn(BaseModel):
    """One queued client event (envelope)."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(description="client-generated idempotency key")
    type: Literal["ATTEMPT", "PROGRESS", "PREFERENCE", "ANALYTIC"]
    seq: int = Field(ge=0, description="per-device monotonic ordering")
    client_timestamp: datetime | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class SyncBatchIn(BaseModel):
    """POST /api/v1/sync/events body — one device's drained queue."""

    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(min_length=1, max_length=128)
    events: list[SyncEventIn] = Field(min_length=1, max_length=100)


class AttemptSessionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(description="client-generated session id")
    mode: Literal["level", "free"]
    level_id: UUID | None = None
    node_id: UUID | None = None
    complete: bool = Field(
        default=False,
        description="ask the server to run completion after this attempt",
    )


class AttemptPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session: AttemptSessionIn
    question_id: UUID
    answer_raw: str = Field(max_length=10_000)
    time_spent_ms: int | None = Field(default=None, ge=0, le=86_400_000)


class PreferencePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone: str | None = Field(default=None, max_length=64)
    preferred_language: str | None = Field(default=None, max_length=16)
    settings: dict[str, Any] | None = None
