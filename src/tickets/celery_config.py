from celery import Celery
from celery.schedules import crontab
from kombu import Queue

from src.core.config import settings

celery_app = Celery(
    "ticket_router",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    broker_connection_retry_on_startup=True,
    include=["src.tickets.tasks"],
)

celery_app.conf.update(
    task_default_priority=5,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    result_expires=3600,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_routes={
        "tasks.classify_ticket": {"queue": "classification"},
        "tasks.process_ticket": {"queue": "processing"},
        "tasks.recover_pending_tickets": {"queue": "classification"},
    },
    task_queues=(
        Queue("classification", routing_key="classification"),
        Queue("processing", routing_key="processing", queue_arguments={"x-max-priority": 10}),
    ),
    beat_schedule={
        "recover-pending-tickets": {
            "task": "tasks.recover_pending_tickets",
            "schedule": crontab(minute="*/30"),
        },
    },
)
