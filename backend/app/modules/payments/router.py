"""Learner premium purchases — /api/v1/payments/* (D-171, Razorpay).

Bearer-authenticated only: the server-rendered site has no session
(D-151 — its Sign in link hands off to the app), so checkout lives in the
Flutter app and these endpoints back it.

Flow: order (server creates the Razorpay order and a `created`
entitlement) -> client opens Razorpay Checkout -> verify (HMAC over
order|payment, then the row walks to `paid` with an expiry) -> webhook as
the async safety net (idempotent, signature over the raw body).

Every path is idempotent on the order id: Razorpay retries webhooks and
users double-tap verify.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.ids import uuid7
from app.core.ratelimit import rate_limit_dependency
from app.db.models.payment import UserEntitlement
from app.db.models.user import User
from app.db.session import get_db
from app.modules.audit.service import write_audit
from app.modules.auth.deps import get_current_user, get_request_context
from app.modules.payments import gateway
from app.modules.site.branding import branding_name

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])

# Learner plans. Amounts are paise and MUST match the site's pricing cards
# (templates/site/pricing.html: Plus = Rs 99/month).
PLANS: dict[str, dict] = {
    "plus_monthly": {
        "amount_paise": 9900,
        "currency": "INR",
        "days": 30,
    },
}


def plan_display_name(plan_key: str) -> str:
    """Branded plan name, computed at call time.

    D-173: the admin panel can rename the brand live — a module-level
    f-string here would freeze the old name at import (and hit the DB
    during app import).
    """
    if plan_key == "plus_monthly":
        return f"{branding_name()} Plus"
    return f"{branding_name()} {plan_key}"

order_limiter = rate_limit_dependency("payment_order", 10, 60)
verify_limiter = rate_limit_dependency("payment_verify", 30, 60)


class OrderIn(BaseModel):
    plan_key: str


class VerifyIn(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


def _active_entitlement(db: Session, user_id) -> UserEntitlement | None:
    now = datetime.now(timezone.utc)
    rows = db.execute(
        select(UserEntitlement)
        .where(
            UserEntitlement.user_id == user_id,
            UserEntitlement.status == "paid",
        )
        .order_by(UserEntitlement.created_at.desc())
        .limit(5)
    ).scalars().all()
    for row in rows:  # newest first; ignore expired leftovers
        if row.expires_at is None or row.expires_at > now:
            return row
    return None


def _mark_paid(
    db: Session,
    entitlement: UserEntitlement,
    *,
    payment_id: str | None,
    request: Request | None = None,
) -> None:
    if entitlement.status == "paid":
        return  # idempotent: webhook + verify can both land
    plan = PLANS.get(entitlement.plan_key)
    days = plan["days"] if plan else 30
    entitlement.status = "paid"
    entitlement.razorpay_payment_id = payment_id
    entitlement.expires_at = datetime.now(timezone.utc) + timedelta(days=days)
    db.add(entitlement)
    db.commit()
    if request is not None:
        ctx = get_request_context(request)
        write_audit(
            action="payment.completed",
            actor_user_id=str(entitlement.user_id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
            entity_type="entitlement",
            entity_id=str(entitlement.id),
            after={"plan_key": entitlement.plan_key, "amount": entitlement.amount},
        )


@router.post("/order")
def create_payment_order(
    body: OrderIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _limit: None = Depends(order_limiter),
):
    plan = PLANS.get(body.plan_key)
    if plan is None:
        raise AppError(404, "unknown_plan", "Unknown plan")

    entitlement = UserEntitlement(
        id=uuid7(),
        user_id=user.id,
        plan_key=body.plan_key,
        status="created",
        amount=plan["amount_paise"],
        currency=plan["currency"],
        meta={"plan_name": plan_display_name(body.plan_key)},
    )
    order = gateway.create_order(
        amount_paise=plan["amount_paise"],
        currency=plan["currency"],
        receipt=f"ent-{entitlement.id.hex[:16]}",
        notes={
            "plan": body.plan_key,
            "user": str(user.id),
            "entitlement": str(entitlement.id),
        },
    )
    entitlement.razorpay_order_id = order["id"]
    db.add(entitlement)
    db.commit()

    from app.core.config import get_settings

    return {
        "order_id": order["id"],
        "amount": plan["amount_paise"],
        "currency": plan["currency"],
        "key_id": get_settings().razorpay_key_id,
        "plan_key": body.plan_key,
        "plan_name": plan_display_name(body.plan_key),
        "entitlement_id": str(entitlement.id),
    }


@router.post("/verify")
def verify_payment(
    body: VerifyIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _limit: None = Depends(verify_limiter),
):
    entitlement = db.execute(
        select(UserEntitlement).where(
            UserEntitlement.razorpay_order_id == body.razorpay_order_id,
            UserEntitlement.user_id == user.id,
        )
    ).scalar_one_or_none()
    if entitlement is None:
        raise AppError(404, "not_found", "Order not found")

    if not gateway.verify_signature(
        order_id=body.razorpay_order_id,
        payment_id=body.razorpay_payment_id,
        signature=body.razorpay_signature,
    ):
        if entitlement.status != "paid":
            entitlement.status = "failed"
            db.add(entitlement)
            db.commit()
        raise AppError(400, "invalid_signature", "Payment verification failed")

    _mark_paid(
        db, entitlement, payment_id=body.razorpay_payment_id, request=request
    )
    return {
        "status": "paid",
        "plan_key": entitlement.plan_key,
        "premium_until": entitlement.expires_at.isoformat()
        if entitlement.expires_at
        else None,
    }


@router.get("/entitlement")
def current_entitlement(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    entitlement = _active_entitlement(db, user.id)
    if entitlement is None:
        return {"premium": False, "plan_key": None, "premium_until": None}
    return {
        "premium": True,
        "plan_key": entitlement.plan_key,
        "premium_until": entitlement.expires_at.isoformat()
        if entitlement.expires_at
        else None,
    }


@router.post("/webhook")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Async safety net: signature over the RAW body, then idempotent mark."""
    body = await request.body()
    if not gateway.webhook_signature(
        body=body, signature=x_razorpay_signature or ""
    ):
        raise AppError(400, "invalid_signature", "Invalid webhook signature")

    try:
        event = json.loads(body)
    except ValueError:
        raise AppError(400, "invalid_payload", "Invalid webhook payload") from None

    if event.get("event") == "payment.captured":
        entity = (event.get("payload") or {}).get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment_id = entity.get("id")
        if order_id:
            entitlement = db.execute(
                select(UserEntitlement).where(
                    UserEntitlement.razorpay_order_id == order_id
                )
            ).scalar_one_or_none()
            if entitlement is not None:
                _mark_paid(db, entitlement, payment_id=payment_id, request=request)
    #200 for every well-signed event — Razorpay retries anything else.
    return {"status": "ok"}
