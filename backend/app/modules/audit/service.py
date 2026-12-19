"""Audit logging — append-only, independent transaction so security events
persist even when the request transaction rolls back (failed logins etc.)."""

import logging
import re
from typing import Any

from app.db.models.auth import AuditLog
from app.db.session import session_scope

logger = logging.getLogger("app.audit")


def humanize_action(action: str | None) -> str:
    """Audit key → readable label for the admin panel (D-173 follow-up).

    ``content.question_published`` → "Content question published",
    ``branding_updated`` → "Branding updated" — every action renders as
    one plain phrase instead of a machine token.
    """
    text = re.sub(r"[._]+", " ", (action or "")).strip()
    if not text:
        return "—"
    return text[0].upper() + text[1:].lower()


def write_audit(
    *,
    action: str,
    actor_user_id: str | None = None,
    actor_ip: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> None:
    try:
        with session_scope() as db:
            db.add(
                AuditLog(
                    actor_user_id=actor_user_id,
                    actor_ip=actor_ip,
                    action=action,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    before=before,
                    after=after,
                    request_id=request_id,
                )
            )
    except Exception:  # noqa: BLE001 — auditing must never break the request
        logger.exception("audit_write_failed action=%s", action)
