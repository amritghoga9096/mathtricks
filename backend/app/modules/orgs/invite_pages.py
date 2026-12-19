"""Invitation landing page — GET/POST /invite?token=… (Phase 17, D-072).

The website has no end-user session (people sign in through the app), and the
invitation token was mailed to an address, not to a browser. So the page asks
for the account's email + password **on the page itself** and accepts on the
spot.

That is deliberately the same credential path as everywhere else — no new
"set a password from a link" mechanism, no second way to authenticate. The
token only ever decides *which* invitation, never *who* you are: the password
check does that, and the two must agree (`accept_invite` refuses a token
belonging to another account).
"""

from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from starlette.templating import Jinja2Templates

from app.core.exceptions import AppError
from app.core.ratelimit import rate_limit_dependency
from app.core.security import verify_password
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from app.modules.auth import service as auth_service
from app.modules.orgs import service
from app.modules.site.branding import install_branding

router = APIRouter(tags=["invite"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "site"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)

# Same shape as the other auth limiters: per-IP, generous enough for a typo.
invite_login_limiter = rate_limit_dependency("invite_accept", limit=10, window_seconds=300)


def _render(request: Request, state: str, message: str = "", **extra) -> HTMLResponse:
    ctx = {"request": request, "state": state, "message": message, **extra}
    status = 400 if state in ("missing", "error") else 200
    return templates.TemplateResponse(request, "invite.html", ctx, status_code=status)


@router.get("/invite", response_class=HTMLResponse)
def invite_landing(request: Request, token: str | None = None):
    if not token:
        return _render(request, "missing", "This invitation link is missing its token.")
    db = SessionLocal()
    try:
        # D-140: no session, no tenant, three identity reads (token, membership,
        # org). Without the window this said "invalid or expired" to a valid
        # invitation, which is what a real invitee saw on the deployed role.
        heading = service.invite_headline_unbound(db, token)
    finally:
        db.close()
    if heading is None:
        return _render(
            request,
            "error",
            "This invitation link is invalid or has expired. "
            "Ask an administrator to send a new one.",
        )
    return _render(request, "confirm", token=token, **heading)


@router.post("/invite", response_class=HTMLResponse)
def invite_accept(
    request: Request,
    token: str = Form(default=""),
    email: str = Form(default=""),
    password: str = Form(default=""),
    _limit: None = Depends(invite_login_limiter),
):
    if not token:
        return _render(request, "missing", "This invitation link is missing its token.")

    # D-140: the invitee has no session, so every read below is pre-tenant.
    from app.db.rls import identity_scope

    db = SessionLocal()
    try:
        # Deliberately generic failure text: this page must not become an
        # account-existence oracle for a token someone else's mail carried.
        with identity_scope(db):
            user = auth_repo.get_user_by_email(db, (email or "").strip())
        if user is None:
            # Burn the same Argon2 work before answering (Phase 21, D-102).
            # `verified` below is False either way, so the *response* was
            # already identical — but the timing was not: 113 ms for a real
            # account against 8.8 ms for an unknown one, a 12.8x gap that
            # turns this page into the account-existence oracle its own
            # docstring says it must not be. Same equaliser the login and
            # admin-login paths already use, for the same reason.
            auth_service._timing_dummy_verify(password or "")
            verified = False
        else:
            verified = verify_password(user.password_hash or "", password or "")
        if not verified:
            heading = service.acceptance_headline_unbound(db, token) or {}
            return _render(
                request,
                "confirm",
                "Email or password is incorrect.",
                token=token,
                **heading,
            )
        try:
            result = service.accept_invite_unbound(db, token=token, user_id=user.id)
            db.commit()
        except AppError as exc:
            db.rollback()
            return _render(request, "error", exc.message)
        return _render(
            request,
            "done",
            "You have joined the organization.",
            organization_id=result["organization_id"],
            role=result["role"],
        )
    finally:
        db.close()


@router.post("/invite/decline", response_class=HTMLResponse)
def invite_decline(request: Request, token: str = Form(default="")):
    """Declining is silent: the token is left to expire (7 days)."""
    return _render(
        request,
        "declined",
        "No problem — nothing has been changed. This link expires in 7 days.",
    )
