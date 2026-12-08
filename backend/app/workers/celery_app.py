"""Celery application — background jobs (email, sync packaging, analytics).

Broker/backend: Redis (D-011). arq rejected (maintenance-only).
"""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "mathtricks",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    beat_schedule={},  # scheduled tasks registered per phase (Phase 8+)
)

celery_app.autodiscover_tasks(["app.workers"])
