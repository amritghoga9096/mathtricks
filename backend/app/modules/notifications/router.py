"""Device token registration — D-172 (FCM plumbing).

The app POSTs its FCM token here whenever a signed-in user reaches the
home screen. Sending is a separate concern (needs the Firebase
service-account key); storing tokens is safe and key-less.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ratelimit import rate_limit_dependency
from app.db.models.device import DeviceToken
from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user

router = APIRouter(prefix="/api/v1/push", tags=["push"])

register_limiter = rate_limit_dependency(
    "push_register", limit=30, window_seconds=3600
)
test_limiter = rate_limit_dependency("push_test", limit=10, window_seconds=3600)


class Ok(BaseModel):
    ok: bool = True


@router.post("/register", response_model=Ok, dependencies=[Depends(register_limiter)])
def register_device(
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Ok:
    """Upsert the caller's device token. Re-registering the same token
    re-points it (shared device / re-login) instead of failing."""
    token = str(payload.get("token") or "").strip()
    if not token or len(token) > 4096:
        raise HTTPException(status_code=400, detail="invalid token")
    platform = str(payload.get("platform") or "android").strip()[:32] or "android"
    existing = db.scalar(select(DeviceToken).where(DeviceToken.token == token))
    if existing is None:
        db.add(DeviceToken(user_id=user.id, token=token, platform=platform))
    else:
        existing.user_id = user.id
        existing.platform = platform
        existing.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    return Ok()


@router.post("/test", dependencies=[Depends(test_limiter)])
def send_test_push(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Fire a test notification at the caller's own devices (D-172b).

    503 until the Firebase service-account key is configured — the
    sender never makes a network call without it.
    """
    from app.modules.notifications import fcm
    from app.modules.site.branding import branding_name

    summary = fcm.send_to_user(
        db,
        user.id,
        f"{branding_name()} test",
        "Push is working — you are all set.",
        data={"kind": "test", "route": "/"},
    )
    return {
        **summary,
        "devices": summary["sent"] + summary["failed"] + summary["pruned"],
    }
