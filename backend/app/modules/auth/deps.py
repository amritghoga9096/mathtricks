"""Auth dependencies: current user resolution + RBAC enforcement."""

import uuid
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import decode_token
from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth import repositories as repo

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

PRIVILEGED_ROLES = {
    "platform_super_admin",
    "platform_admin",
    "org_owner",
    "org_admin",
    "teacher",
    "manager",
}


@dataclass
class RequestContext:
    ip: str | None
    request_id: str | None
    user_agent: str | None

    @property
    def device_info(self) -> dict:
        return {"user_agent": self.user_agent} if self.user_agent else None


def get_request_context(request: Request) -> RequestContext:
    return RequestContext(
        ip=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
        user_agent=request.headers.get("User-Agent"),
    )


def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validates access token, user status, and live session family."""
    claims = decode_token(token, expected_type="access")
    try:
        user_id = uuid.UUID(claims["sub"])
    except (KeyError, ValueError):
        raise AppError(401, "unauthorized", "Invalid or expired token") from None
    user = repo.get_user_by_id(db, user_id)
    if user is None or user.status != "active" or user.deleted_at is not None:
        raise AppError(401, "unauthorized", "Invalid or expired token")
    family_id = claims.get("sid")
    try:
        fam = uuid.UUID(str(family_id))
    except (TypeError, ValueError):
        raise AppError(401, "unauthorized", "Invalid or expired token") from None
    # Immediate revocation: access tokens die with their refresh family.
    if not repo.family_has_active_token(db, fam, user.id):
        raise AppError(401, "unauthorized", "Session revoked")
    return user


def require_roles(*role_keys: str):
    def _dep(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        keys = set(repo.get_user_role_keys(db, user.id))
        if not keys.intersection(role_keys):
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _dep


def require_privileged():
    def _dep(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        keys = set(repo.get_user_role_keys(db, user.id))
        if not keys.intersection(PRIVILEGED_ROLES):
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _dep


def require_permission(*permission_keys: str):
    def _dep(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        perms = set(repo.get_user_permission_keys(db, user.id))
        if not perms.intersection(permission_keys):
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _dep


def user_out(db: Session, user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "email_verified": user.email_verified_at is not None,
        "mfa_enabled": bool(user.mfa_enabled),
        "roles": sorted(repo.get_user_role_keys(db, user.id)),
        "permissions": repo.get_user_permission_keys(db, user.id),
    }
