"""Model introspection helpers (Phase 18).

`tenant_tables()` answers "which tables carry an `organization_id`" straight
from the mapped classes. The RLS migration keeps its own list (it must not
import application code that can change under it), and a test asserts the two
agree — that way a new tenant table cannot quietly ship without a policy.
"""

from sqlalchemy import inspect

from app.db.base import Base


def tenant_tables() -> list[str]:
    """Table names with a mapped `organization_id` column, sorted."""
    names: list[str] = []
    for table in Base.metadata.sorted_tables:
        if "organization_id" in table.columns:
            names.append(table.name)
    return sorted(names)


def fk_dependencies(table_name: str) -> list[str]:
    """Tables this one references — useful when ordering deletes in tests."""
    table = Base.metadata.tables[table_name]
    return sorted({fk.column.table.name for fk in table.foreign_keys})


def column_names(table_name: str) -> list[str]:
    inspector_target = Base.metadata.tables[table_name]
    return [column.name for column in inspector_target.columns]


__all__ = ["column_names", "fk_dependencies", "inspect", "tenant_tables"]
