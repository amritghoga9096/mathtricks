"""Self-service organizations — /api/v1/orgs (Phase 17, D-075).

Until now only a platform admin could create an organization, which means a
teacher had to email someone to get a school. This is the app-facing path.

Deliberate choices:
- **A trial, not a purchase.** Created orgs start `trial` with the free plan.
  Nothing charges anyone (D-068 §4), so "trial" is honest: it expires into a
  conversation, not a bill.
- **One org per account, at least for now.** `users.organization_id` is a
  single home tenant, and the leaderboard uses it; letting one click create
  five schools would leave four unreachable. A second request is refused with
  a clear message instead of silently creating an orphan.
- **The creator is the owner.** Same roster+grant transaction as the admin
  page — there is no path that creates an org nobody can administer.
"""

import uuid

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.models.user import User
from app.db.session import get_db
from app.modules.audit.service import write_audit
from app.modules.auth import repositories as auth_repo
from app.modules.auth.deps import get_current_user, get_request_context
from app.modules.orgs import repositories as repo
from app.modules.orgs import service

router = APIRouter(prefix="/api/v1/orgs", tags=["orgs"])

TRIAL_PLAN = "free"


class CreateOrgIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    slug: str = Field(min_length=3, max_length=40)

    @field_validator("name", "slug")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


def _org_payload(db: Session, org, role: str) -> dict:
    plan = repo.get_plan_by_key(db, TRIAL_PLAN)
    return {
        "id": str(org.id),
        "name": org.name,
        "slug": org.slug,
        "status": org.status,
        "plan": plan.name if plan and org.plan_id == plan.id else None,
        "role": role,
    }


@router.post("", status_code=201)
def create_org(
    payload: CreateOrgIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    ctx = get_request_context(request)

    existing = auth_repo.get_user_organizations(db, user.id)
    if existing:
        raise AppError(
            409,
            "already_in_org",
            "This account already belongs to an organization",
        )

    plan = repo.get_plan_by_key(db, TRIAL_PLAN)
    org = service.create_organization(
        db,
        name=payload.name,
        slug=payload.slug,
        plan_key=TRIAL_PLAN if plan else None,
        owner_user_id=user.id,
    )
    # Honest state: a self-serve org is a trial until someone looks at it.
    org.status = "trial"
    db.commit()
    org_id = str(org.id)

    write_audit(
        action="org.self_service_created",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"slug": org.slug, "plan": TRIAL_PLAN},
    )
    return _org_payload(db, org, role="org_owner")


@router.get("")
def my_orgs(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    ids = auth_repo.get_user_organizations(db, user.id)
    orgs = [repo.get_organization(db, oid) for oid in ids]
    return {
        "organizations": [
            _org_payload(db, org, role=_role_in(db, org.id, user.id))
            for org in orgs
            if org is not None
        ]
    }


def _role_in(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> str:
    member = repo.get_member(db, org_id, user_id)
    return member.role_key if member else ""
