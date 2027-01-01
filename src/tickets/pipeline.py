import logging
import uuid

from src.ai.classifier import classify_ticket
from src.ai.guardrails.model_check import check_input_with_model
from src.core.config import settings
from src.db.session import session_scope
from src.tickets import service
from src.tickets.enums import PRIORITY_QUEUE_WEIGHT, Priority
from src.workflow.deps import get_deps
from src.workflow.graph import build_workflow

logger = logging.getLogger(__name__)


async def classify(ticket_id: str, claimer: str = "direct") -> int | None:
    """Run the model input check, then classify. Returns the queue weight, or None if the ticket
    is finished, held by another task, or blocked by the model check. `claimer` is the Celery task id."""
    deps = get_deps()
    async with session_scope() as session:
        if not await service.start_processing(uuid.UUID(ticket_id), claimer, session):
            logger.info("ticket %s finished or held by another task, skipping", ticket_id)
            return None
        ticket = await service.get_ticket(uuid.UUID(ticket_id), session)
        subject, content = ticket.subject, ticket.content
    if settings.MODEL_GUARDRAIL_ENABLED:
        check = await check_input_with_model(deps.guard_llm or deps.llm, subject, content)
        if not check.safe:
            async with session_scope() as session:
                await service.block_ticket(uuid.UUID(ticket_id), check, session)
            return None
    result = await classify_ticket(deps.llm, subject, content)
    async with session_scope() as session:
        await service.save_classification(
            uuid.UUID(ticket_id), result.issue_type, result.priority, result.wants_human, session
        )
    return PRIORITY_QUEUE_WEIGHT[Priority(result.priority)]


async def process(ticket_id: str) -> dict:
    """Run the routing workflow for a classified ticket and store the result."""
    deps = get_deps()
    async with session_scope() as session:
        ticket = await service.get_ticket(uuid.UUID(ticket_id), session)
        initial = {
            "subject": ticket.subject,
            "description": ticket.content,
            "wants_human": ticket.wants_human,
        }
    final_state = await build_workflow(deps).ainvoke(initial)
    async with session_scope() as session:
        await service.save_routing_result(uuid.UUID(ticket_id), final_state, session)
    logger.info(
        "ticket %s routed: %s (%s)", ticket_id, final_state["route"].value, final_state.get("reason")
    )
    return final_state
