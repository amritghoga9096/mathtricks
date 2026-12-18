"""D-154: the admin-search trgm index exists if and only if the extension can.

`0017_pg_trgm_admin_search` creates a GIN trigram index on `questions.statement`
only when `pg_available_extensions` offers pg_trgm — the embedded PG bundle the
suite defaults to has no contrib, production's `postgres:18` image and CI's
test service both do.

Discrimination, stated honestly because it is split across environments:

- **skip-branch** (extension absent — every local run): the migration must be
  a clean no-op and the index must be *absent by availability*, not by
  oversight. Removing the availability check from the migration fails this
  test locally (the CREATE INDEX would raise against the bundle);
- **create-branch** (extension present — CI's Docker PG 18): the index and the
  extension must both exist. Removing the CREATE INDEX statement fails this
  test in CI, which is where that half is proven.

The assertion is one equivalence — `index present == extension available` —
so neither environment can pass by being merely lucky: a deployment that has
pg_trgm but no index is drift, and an embedded run that somehow grew an index
without the extension is corruption.
"""

from sqlalchemy import text

from app.db.session import SessionLocal


def test_the_admin_search_index_matches_extension_availability() -> None:
    with SessionLocal() as db:
        available = db.execute(
            text(
                "SELECT count(*) FROM pg_available_extensions "
                "WHERE name = 'pg_trgm'"
            )
        ).scalar()
        index = db.execute(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE indexname = 'ix_questions_statement_trgm'"
            )
        ).scalar()
        extension = db.execute(
            text(
                "SELECT count(*) FROM pg_extension "
                "WHERE extname = 'pg_trgm'"
            )
        ).scalar()

    assert bool(index) == bool(available), (
        f"pg_trgm available={bool(available)} but index "
        f"{'present' if index else 'absent'} — migration 0017 and the "
        f"server disagree"
    )
    if available:
        # The create-branch did both halves: extension installed *and* the
        # index is the right one, on the right column, of the right access
        # method (a renamed or repurposed index would not serve ILIKE).
        assert extension, "extension available but not created by 0017"
        assert "USING gin" in index and "statement" in index, index
    else:
        # Skip-branch: absent everywhere, and the extension itself never
        # smuggled in behind the index's back.
        assert index is None and extension == 0
