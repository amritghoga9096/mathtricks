"""Phase 18 (D-084): partial indexes for active rows.

These are cheap assertions about *structure*, not benchmarks: the point is
that the index exists, is partial, and has the predicate the query needs. A
dropped index degrades silently — nothing fails, everything just gets slower
years later, which is exactly the kind of regression no other test catches.

`DATABASE_SCHEMA.md` §11 names the three hot slices: refresh tokens, published
content, pending sync events.
"""

from __future__ import annotations

from sqlalchemy import text

from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _index_def(db, name: str) -> str:
    row = db.execute(
        text("select indexdef from pg_indexes where indexname = :n"), {"n": name}
    ).first()
    assert row is not None, f"index {name} is missing"
    return row[0]


def test_pending_sync_events_have_a_partial_index():
    db = SessionLocal()
    try:
        definition = _index_def(db, "ix_sync_events_pending")
    finally:
        db.close()
    assert "WHERE" in definition.upper(), "must be partial, not a full index"
    assert "received" in definition, "predicate must select only pending rows"


def test_active_sessions_have_a_partial_index():
    db = SessionLocal()
    try:
        definition = _index_def(db, "ix_sessions_user_active")
    finally:
        db.close()
    assert "WHERE" in definition.upper()
    assert "in_progress" in definition


def test_published_content_has_a_partial_index():
    db = SessionLocal()
    try:
        definition = _index_def(db, "ix_content_nodes_published")
    finally:
        db.close()
    assert "WHERE" in definition.upper()
    # Deleted rows must stay out of the index as well as drafts.
    assert "published" in definition
    assert "deleted_at" in definition


def test_refresh_tokens_keep_their_partial_active_index():
    """D-006 created this; assert nobody quietly replaced it."""
    db = SessionLocal()
    try:
        definition = _index_def(db, "ix_refresh_tokens_active")
    finally:
        db.close()
    assert "WHERE" in definition.upper()
    assert "revoked_at" in definition


def test_the_pending_index_is_actually_used_by_the_planner():
    """An index the planner never picks is decoration.

    `enable_seqscan = off` only makes a plan comparing index access possible;
    it does not change which index. If the predicate or column order were
    wrong, this would still show a sequential scan.
    """
    db = SessionLocal()
    try:
        db.execute(text("set local enable_seqscan = off"))
        plan = db.execute(
            text(
                "explain select id from sync_events "
                "where status = 'received' order by received_at limit 50"
            )
        ).all()
    finally:
        db.close()
    text_plan = " ".join(line[0] for line in plan)
    assert "ix_sync_events_pending" in text_plan, text_plan
