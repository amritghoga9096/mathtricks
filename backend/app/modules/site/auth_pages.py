"""Server-rendered account-completion pages (Phase 16, D-062).

The auth service mails links to ``/reset-password?token=…`` and
``/verify-email?token=…``. Before this module those URLs pointed at a
frontend that does not exist, so a user who forgot a password had no way
back in — the release blocker this phase closes.

These are plain HTML pages (same design system as Phase 15) that call the
existing auth service. Token handling itself is untouched: no new token
logic, no parallel auth path.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.core.exceptions import AppError
from app.core.ratelimit import rate_limit
from app.db.session import get_db
from app.modules.auth import service as auth_service
from app.modules.auth.deps import get_request_context
from app.modules.auth.schemas import password_problem, password_rules_text

logger = logging.getLogger("app.site.auth_pages")

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "site"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["site-auth"])

# Never echo a token back into the page — it would leak through history,
# screenshots and referrers.
def _render(
    request: Request,
    template: str,
    *,
    status_code: int = 200,
    **ctx: object,
) -> HTMLResponse:
    from app.modules.site import seo

    payload = {
        "request": request,
        "site_name": seo.SITE_NAME,
        "nav_links": [],
        "default_description": "Manage your MathTricks account.",
        "canonical": seo.canonical,
        "absolute": seo.absolute,
        "noindex": True,  # account pages must never be indexed
        **ctx,
    }
    return templates.TemplateResponse(
        request, template, payload, status_code=status_code
    )


# --------------------------------------------------------------------------
# Password reset
# --------------------------------------------------------------------------


@router.get("/reset-password", response_class=HTMLResponse, include_in_schema=False)
def reset_form(
    request: Request,
    token: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if not token.strip():
        return _render(
            request,
            "auth_message.html",
            status_code=400,
            state="invalid",
            heading="This reset link is incomplete",
            message=(
                "The link is missing its token. Request a new email from "
                "the app and use the most recent link."
            ),
            show_request_link=True,
        )
    _ = db  # token validation happens on submit (single-use, transactional)
    return _render(
        request,
        "reset_form.html",
        token=token,
        error=None,
        rules=password_rules_text(),
    )


@router.post(
    "/reset-password",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def reset_submit(
    request: Request,
    token: str = Form(""),
    password: str = Form(""),
    confirm: str = Form(""),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    rate_limit(request, "password_reset_submit", limit=10, window_seconds=3600)

    problem = password_problem(password) or (
        "Both passwords must match." if password != confirm else None
    )
    if problem is not None:
        return _render(
            request,
            "reset_form.html",
            status_code=400,
            token=token,
            error=problem,
            rules=password_rules_text(),
        )

    try:
        auth_service.reset_password(
            db, token, password, get_request_context(request)
        )
    except AppError as error:
        return _render(
            request,
            "auth_message.html",
            status_code=400,
            state="invalid",
            heading="This reset link is invalid or expired",
            message=str(error.message),
            show_request_link=True,
        )

    return _render(
        request,
        "auth_message.html",
        state="success",
        heading="Password updated",
        message=(
            "You can now sign in with your new password. For safety we "
            "signed out every device."
        ),
        show_signin=True,
    )


# --------------------------------------------------------------------------
# Email verification
# --------------------------------------------------------------------------


@router.get("/verify-email", response_class=HTMLResponse, include_in_schema=False)
def verify_email_page(
    request: Request,
    token: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if not token.strip():
        return _render(
            request,
            "auth_message.html",
            status_code=400,
            state="invalid",
            heading="This verification link is incomplete",
            message=(
                "The link is missing its token. Open the most recent "
                "verification email, or request a new one from the app."
            ),
        )

    try:
        auth_service.verify_email(db, token, get_request_context(request))
    except AppError:
        return _render(
            request,
            "auth_message.html",
            status_code=400,
            state="invalid",
            heading="This verification link is invalid or expired",
            message=(
                "Verification links are single-use and last 24 hours. "
                "Request a fresh one from the sign-in screen."
            ),
        )

    return _render(
        request,
        "auth_message.html",
        state="success",
        heading="Email verified",
        message="Thanks — your account is confirmed. You can sign in now.",
        show_signin=True,
    )
