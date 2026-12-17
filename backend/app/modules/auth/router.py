"""Auth endpoints — /api/v1/auth/*.

Route handlers are thin: validation (schemas) + auth deps + service call.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.ratelimit import rate_limit_dependency
from app.db.session import get_db
from app.modules.auth import service
from app.modules.auth.deps import (
    get_current_user,
    get_request_context,
    require_privileged,
    user_out,
)
from app.modules.auth.lockout_notify import queue_lockout_email
from app.modules.auth.schemas import (
    AdminLoginIn,
    ForgotPasswordIn,
    GoogleLoginIn,
    LoginIn,
    LogoutIn,
    MessageOut,
    MfaChallengeIn,
    MfaCodeIn,
    RefreshIn,
    RegisterIn,
    ResendVerificationIn,
    ResetPasswordIn,
    VerifyEmailIn,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

# Conservative defaults — per-IP, per-endpoint (Redis in prod, memory fallback)
# Per IP *and* per account (D-098). The per-IP budget alone was a lockout
# weapon: five wrong passwords for someone else's address and they could not
# sign in with the right one.
login_limiter = rate_limit_dependency(
    "auth_login",
    limit=5,
    window_seconds=60,
    subject_field="email",
    on_account_lockout=queue_lockout_email,  # D-147
)
register_limiter = rate_limit_dependency("auth_register", limit=5, window_seconds=3600)
forgot_limiter = rate_limit_dependency("auth_forgot", limit=3, window_seconds=300)
# D-126: keyed by account as well as address. The subject is the `mfa_token`
# (an opaque handle for one account), so five wrong codes against one token no
# longer spend the budget for every admin behind the same NAT.
mfa_limiter = rate_limit_dependency(
    "auth_mfa", limit=5, window_seconds=60, subject_field="mfa_token"
)
google_limiter = rate_limit_dependency("auth_google", limit=10, window_seconds=60)


@router.post("/register", status_code=201)
def register(
    data: RegisterIn,
    request: Request,
    db: Session = Depends(get_db),
    _limit: None = Depends(register_limiter),
) -> dict:
    return service.register(db, data.model_dump(), get_request_context(request))


@router.post("/verify-email", response_model=MessageOut)
def verify_email(
    data: VerifyEmailIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    return service.verify_email(db, data.token, get_request_context(request))


@router.post("/resend-verification", response_model=MessageOut)
def resend_verification(
    data: ResendVerificationIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    return service.resend_verification(db, data.email, get_request_context(request))


@router.post("/login")
def login(
    data: LoginIn,
    request: Request,
    db: Session = Depends(get_db),
    _limit: None = Depends(login_limiter),
) -> dict:
    return service.login(db, data.model_dump(), get_request_context(request))


@router.post("/refresh")
def refresh(
    data: RefreshIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    return service.refresh(db, data.refresh_token, get_request_context(request))


@router.post("/logout", response_model=MessageOut)
def logout(
    data: LogoutIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    return service.logout(db, data.refresh_token, get_request_context(request))


@router.post("/logout-all", response_model=MessageOut)
def logout_all(
    request: Request,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return service.logout_all(db, user, get_request_context(request))


@router.post("/password/forgot", response_model=MessageOut)
def forgot_password(
    data: ForgotPasswordIn,
    request: Request,
    db: Session = Depends(get_db),
    _limit: None = Depends(forgot_limiter),
) -> dict:
    return service.forgot_password(db, data.email, get_request_context(request))


@router.post("/password/reset", response_model=MessageOut)
def reset_password(
    data: ResetPasswordIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    return service.reset_password(
        db, data.token, data.new_password, get_request_context(request)
    )


@router.post("/google")
def google_login(
    data: GoogleLoginIn,
    request: Request,
    db: Session = Depends(get_db),
    _limit: None = Depends(google_limiter),
) -> dict:
    return service.google_login(db, data.id_token, get_request_context(request))


@router.post("/admin/login")
def admin_login(
    data: AdminLoginIn,
    request: Request,
    db: Session = Depends(get_db),
    _limit: None = Depends(login_limiter),
) -> dict:
    return service.admin_login(db, data.model_dump(), get_request_context(request))


@router.post("/admin/mfa/challenge")
def mfa_challenge(
    data: MfaChallengeIn,
    request: Request,
    db: Session = Depends(get_db),
    _limit: None = Depends(mfa_limiter),
) -> dict:
    return service.mfa_challenge(db, data.model_dump(), get_request_context(request))


@router.get("/me")
def me(
    request: Request,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    # Reports the tenant this request acts in (D-068) so the app can tell
    # "my school's content" apart from platform content.
    return user_out(db, user, getattr(request.state, "organization_id", None))


@router.get("/sessions")
def sessions(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return service.list_sessions(db, user)


@router.delete("/sessions/{family_id}", response_model=MessageOut)
def revoke_session(
    family_id: str,
    request: Request,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return service.revoke_session(db, user, family_id, get_request_context(request))


# --- MFA management (privileged roles only) ---


@router.post("/admin/mfa/setup")
def mfa_setup(
    request: Request,
    user=Depends(require_privileged()),
    db: Session = Depends(get_db),
) -> dict:
    return service.mfa_setup(db, user, get_request_context(request))


@router.post("/admin/mfa/enable", response_model=MessageOut)
def mfa_enable(
    data: MfaCodeIn,
    request: Request,
    user=Depends(require_privileged()),
    db: Session = Depends(get_db),
) -> dict:
    return service.mfa_enable(db, user, data.code, get_request_context(request))


@router.post("/admin/mfa/disable", response_model=MessageOut)
def mfa_disable(
    data: MfaCodeIn,
    request: Request,
    user=Depends(require_privileged()),
    db: Session = Depends(get_db),
) -> dict:
    return service.mfa_disable(db, user, data.code, get_request_context(request))
