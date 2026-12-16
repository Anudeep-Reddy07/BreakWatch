from celery import Celery

from app.config import settings

celery_app = Celery(
    "breakwatch",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.worker.tasks"],
)
celery_app.conf.update(
    task_track_started=True,
    result_expires=3600,
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 5},
    result_backend_transport_options={"retry_policy": {"max_retries": 1}},
    beat_schedule={
        "sync-all-packages": {
            "task": "app.worker.tasks.sync_all_packages",
            "schedule": 15 * 60,
        }
    },
)
