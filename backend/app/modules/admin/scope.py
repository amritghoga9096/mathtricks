"""Which rows a tenant admin's permission actually reaches (D-135).

`require_admin_permission("users.view")` asks whether the caller holds the
permission **somewhere**. Every page behind it then treated that as "over the
whole product", which is right for platform staff and wrong for everyone else —
an `org_admin` and an `org_owner` hold both `users.view` and `users.manage`.

The two questions have to be asked together:

- *may this person do X at all?*  → the permission dependency (unchanged)
- *over which rows?*              → this module

"Everything" is spelled `None`, which is the same convention the repositories
already use for the platform view (`organization_id is None`), so a caller
cannot accidentally pass a value that means one thing here and another there.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.orgs import OrgMember


def visible_user_ids(db: Session, organization_id: uuid.UUID | None) -> set[uuid.UUID] | None:
    """User ids a caller in [organization_id] may act on, or None for all.

    `User` is not tenant-owned: it carries an organization pointer and a
    membership table, so "mine" cannot be a column comparison. It is membership —
    anyone who shares a tenant with the caller, at any status, because a suspended
    member is still a row the admin needs to see and act on.

    Returns `None` for platform staff (no active tenant). Callers must treat
    `None` as "no filter", not as "no rows", so an empty result is a real empty
    tenant rather than a silent privilege drop.

    Both signals are read because both exist in the schema and they are written
    at different times: `User.organization_id` is the pointer set when an account
    is created or moved, `OrgMember` is the row written when someone joins. A
    filter on only one of them hides colleagues from their own admin, which is
    the failure mode that makes people stop using the page.
    """
    if organization_id is None:
        return None
    from app.db.models.user import User

    members = set(
        db.execute(
            select(OrgMember.user_id).where(OrgMember.organization_id == organization_id)
        ).scalars()
    )
    pointed = set(
        db.execute(
            select(User.id).where(User.organization_id == organization_id)
        ).scalars()
    )
    return members | pointed


def visible_org_ids(db: Session, organization_id: uuid.UUID | None) -> set[uuid.UUID] | None:
    """Organization ids a caller may list, or None for all.

    A tenant admin reaches exactly one organization: their own. Creating a new
    one is platform work — it is not "editing my tenant", it is adding a tenant.
    """
    if organization_id is None:
        return None
    return {organization_id}
