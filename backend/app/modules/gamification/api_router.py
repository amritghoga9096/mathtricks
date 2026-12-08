"""App-facing rewards endpoint — balances, streak, granted rewards."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user
from app.modules.gamification import service

router = APIRouter(prefix="/api/v1/me", tags=["me"])


@router.get("/rewards")
def my_rewards(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """XP/coin balances, streak, granted badges & achievements."""
    return service.rewards_payload(db, user)


# Separate router: the leaderboard is not a "/me" resource (D-050).
leaderboard_router = APIRouter(prefix="/api/v1", tags=["leaderboard"])


@leaderboard_router.get("/leaderboard")
def leaderboard(
    days: int = 7,
    limit: int = 10,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Top learners by recent XP — display names only (D-050)."""
    days = max(1, min(days, 30))
    limit = max(1, min(limit, 50))
    return {
        "days": days,
        "entries": service.leaderboard(db, days=days, limit=limit),
    }
