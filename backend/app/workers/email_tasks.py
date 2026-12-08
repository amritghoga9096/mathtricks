"""Celery tasks for the email outbox (Phase 16, D-063).

Registered via autodiscover_tasks(["app.workers"]). Beat runs every minute;
the drain is idempotent and safe to run concurrently (SKIP LOCKED).
"""

import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger("app.workers.email")


@celery_app.task(name="email.drain_outbox", ignore_result=True)
def drain_outbox(limit: int = 50) -> dict[str, int]:
    from app.modules.email import outbox

    summary = outbox.drain(limit=limit)
    if summary["sent"] or summary["failed"]:
        logger.info("outbox_drained %s", summary)
    return summary


celery_app.conf.beat_schedule = {
    **(celery_app.conf.beat_schedule or {}),
    "drain-email-outbox": {
        "task": "email.drain_outbox",
        "schedule": 60.0,
    },
}
