import asyncio
import logging
import uuid

from celery import Task

from src.db.session import session_scope
from src.tickets import pipeline, service
from src.tickets.celery_config import celery_app

logger = logging.getLogger(__name__)

_loop: asyncio.AbstractEventLoop | None = None


def run_async(coroutine):
    """One long-lived loop per worker process. A new loop per task breaks pooled connections."""
    global _loop
    if _loop is None or _loop.is_closed():
        _loop = asyncio.new_event_loop()
    return _loop.run_until_complete(coroutine)


class TicketTask(Task):
    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        ticket_id = args[0]
        logger.error("task %s failed for ticket %s: %s", self.name, ticket_id, type(exc).__name__)

        async def mark() -> None:
            async with session_scope() as session:
                await service.mark_failed(uuid.UUID(ticket_id), type(exc).__name__, session)

        run_async(mark())


@celery_app.task(
    name="tasks.classify_ticket",
    base=TicketTask,
    bind=True,
    max_retries=3,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def classify_ticket_task(self, ticket_id: str) -> None:
    weight = run_async(pipeline.classify(ticket_id, claimer=self.request.id))
    if weight is None:
        return
    process_ticket_task.apply_async(args=[ticket_id], queue="processing", priority=weight)


@celery_app.task(
    name="tasks.process_ticket",
    base=TicketTask,
    max_retries=3,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def process_ticket_task(ticket_id: str) -> None:
    run_async(pipeline.process(ticket_id))


@celery_app.task(name="tasks.recover_pending_tickets")
def recover_pending_tickets() -> int:
    async def find() -> list[str]:
        async with session_scope() as session:
            return await service.find_stuck_ticket_ids(session)

    ticket_ids = run_async(find())
    for ticket_id in ticket_ids:
        classify_ticket_task.apply_async(args=[ticket_id], queue="classification")
    return len(ticket_ids)
