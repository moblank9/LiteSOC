from celery import Celery

from backend.config import settings

celery_app = Celery(
    "litesoc",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "cleanup-old-events": {
            "task": "backend.tasks.scheduled.cleanup_old_events",
            "schedule": 86400.0,
        },
        "refresh-threat-feeds": {
            "task": "backend.tasks.scheduled.refresh_threat_feeds",
            "schedule": 3600.0,
        },
        "check-agent-health": {
            "task": "backend.tasks.scheduled.check_agent_health",
            "schedule": 300.0,
        },
        "generate-daily-report": {
            "task": "backend.tasks.scheduled.generate_daily_report",
            "schedule": 86400.0,
        },
        "update-asset-status": {
            "task": "backend.tasks.scheduled.update_asset_status",
            "schedule": 600.0,
        },
    },
)

celery_app.autodiscover_tasks(["backend.tasks"])
