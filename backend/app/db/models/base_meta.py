"""Model introspection helpers (Phase 18).

`tenant_tables()` answers "which tables carry an `organization_id`" straight
from the mapped classes. The RLS migration keeps its own list (it must not
import application code that can change under it), and a test asserts the two
agree — that way a new tenant table cannot quietly ship without a policy.
"""

from sqlalchemy import inspect

from app.db.base import Base

# Tables that carry an `organization_id` but must NOT be row-level secured
# (D-096), with the reason. The `tenant_tables()` contract is "a column means a
# policy", and these are the deliberate exceptions — asserting them here means
# the guard test in test_rls.py still catches a *new* tenant table while
# allowing these two to be reasoned about explicitly.
RLS_EXEMPT: dict[str, str] = {
    "auth_tokens": (
        "Invite tokens are looked up before the caller is authenticated, so "
        "there is no tenant GUC to bind. Scoping them by the *token's* org "
        "would make an unauthenticated request see nothing, and the token hash "
        "is already the capability: verification is by possession, not by "
        "tenant. The org on the row is what the token means, not who may read it."
    ),
}


def tenant_tables() -> list[str]:
    """Table names with a mapped `organization_id` that must be RLS-protected."""
    names: list[str] = []
    for table in Base.metadata.sorted_tables:
        if "organization_id" not in table.columns:
            continue
        if table.name in RLS_EXEMPT:
            continue
        names.append(table.name)
    return sorted(names)


def rls_exempt_tables() -> list[str]:
    """Tables with an organization_id that are deliberately not policed."""
    return sorted(RLS_EXEMPT)


def fk_dependencies(table_name: str) -> list[str]:
    """Tables this one references — useful when ordering deletes in tests."""
    table = Base.metadata.tables[table_name]
    return sorted({fk.column.table.name for fk in table.foreign_keys})


def column_names(table_name: str) -> list[str]:
    inspector_target = Base.metadata.tables[table_name]
    return [column.name for column in inspector_target.columns]


__all__ = [
    "RLS_EXEMPT",
    "column_names",
    "fk_dependencies",
    "inspect",
    "rls_exempt_tables",
    "tenant_tables",
]
