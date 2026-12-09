"""App-facing rewards endpoint — balances, streak, granted rewards."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user
from app.modules.gamification import service

router = APIRouter(prefix="/api/v1/me", tags=["me"])


@router.get("/rewards")
def my_rewards(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """XP/coin balances, streak, granted badges & achievements in the active
    tenant (D-115)."""
    return service.rewards_payload(
        db, user, getattr(request.state, "organization_id", None)
    )


# Separate router: the leaderboard is not a "/me" resource (D-050).
leaderboard_router = APIRouter(prefix="/api/v1", tags=["leaderboard"])


@leaderboard_router.get("/leaderboard")
def leaderboard(
    request: Request,
    days: int = 7,
    limit: int = 10,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Top learners by recent XP — display names only (D-050).

    Scoped to the caller's tenant (D-074): showing every school's learners on
    one board leaks the existence and activity of other customers' students,
    and makes "top of the school" impossible to express.
    """
    days = max(1, min(days, 30))
    limit = max(1, min(limit, 50))
    org_id = getattr(request.state, "organization_id", None)
    return {
        "days": days,
        "organization_id": str(org_id) if org_id else None,
        "entries": service.leaderboard(
            db, days=days, limit=limit, organization_id=org_id
        ),
    }
