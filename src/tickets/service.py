import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from src.ai.guardrails.validator import validate_input
from src.tickets import repository
from src.tickets.enums import Route, RoutingReason, Status
from src.tickets.exceptions import TicketNotFound
from src.tickets.models import Ticket
from src.tickets.schemas import TicketCreate

logger = logging.getLogger(__name__)

STUCK_AFTER_MINUTES = 30

Enqueue = Callable[[str], None]


def _apply_block(ticket: Ticket, check) -> None:
    ticket.status = Status.blocked.value
    ticket.route = Route.blocked.value
    ticket.blocked_reason = check.reason
    ticket.blocked_category = check.category


async def block_ticket(ticket_id: uuid.UUID, check, session: AsyncSession) -> Ticket:
    """Block a ticket a worker found unsafe after it was accepted (the model input check)."""
    ticket = await get_ticket(ticket_id, session)
    _apply_block(ticket, check)
    await session.commit()
    return ticket


async def submit_ticket(data: TicketCreate, enqueue: Enqueue, session: AsyncSession) -> Ticket:
    check = validate_input(data.subject, data.content)
    ticket = Ticket(subject=data.subject, content=data.content, email=data.email, name=data.name)
    if not check.safe:
        _apply_block(ticket, check)
        logger.warning("ticket blocked (%s)", check.category)
    await repository.add(ticket, session)
    await session.commit()
    if check.safe:
        enqueue(str(ticket.id))
    return ticket


async def get_ticket(ticket_id: uuid.UUID, session: AsyncSession) -> Ticket:
    ticket = await repository.get(ticket_id, session)
    if ticket is None:
        raise TicketNotFound(f"ticket {ticket_id} not found")
    return ticket


async def list_tickets(
    route: str | None, status: str | None, limit: int, offset: int, session: AsyncSession
) -> tuple[list[Ticket], int]:
    return await repository.list_page(route, status, limit, offset, session)


async def start_processing(ticket_id: uuid.UUID, claimer: str, session: AsyncSession) -> bool:
    """Claim the ticket for one worker task and mark it `processing`. False if it is already
    finished or another task is actively working on it, so a duplicate message does no second
    round of model calls."""
    await get_ticket(ticket_id, session)
    idle_since = datetime.now(timezone.utc) - timedelta(minutes=STUCK_AFTER_MINUTES)
    claimed = await repository.claim(ticket_id, claimer, idle_since, session)
    await session.commit()
    return claimed


async def save_classification(
    ticket_id: uuid.UUID, issue_type: str, priority: str, wants_human: bool, session: AsyncSession
) -> Ticket:
    ticket = await get_ticket(ticket_id, session)
    ticket.issue_type, ticket.priority, ticket.wants_human = issue_type, priority, wants_human
    await session.commit()
    return ticket


async def save_routing_result(ticket_id: uuid.UUID, state: dict, session: AsyncSession) -> Ticket:
    ticket = await get_ticket(ticket_id, session)
    reason = state.get("reason")
    verdict = state.get("verdict")
    strength = state.get("strength")
    ticket.route = state["route"].value
    ticket.reason = reason.value if reason else None
    ticket.match_strength = strength.value if strength else None
    ticket.top_score = state.get("top_score")
    ticket.score_kind = state.get("score_kind")
    ticket.verdict = verdict.value if verdict else None
    ticket.search_query = state.get("search_query")
    ticket.sources = state.get("sources")
    ticket.draft_response = state.get("draft")
    ticket.error = state.get("error")
    ticket.status = Status.completed.value
    await session.commit()
    return ticket


async def mark_failed(ticket_id: uuid.UUID, error: str, session: AsyncSession) -> None:
    ticket = await repository.get(ticket_id, session)
    if ticket is None:
        return
    ticket.status = Status.failed.value
    ticket.route = Route.handoff.value
    ticket.reason = RoutingReason.ai_unavailable.value
    ticket.error = error
    await session.commit()


async def find_stuck_ticket_ids(session: AsyncSession) -> list[str]:
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=STUCK_AFTER_MINUTES)
    return [str(t.id) for t in await repository.stuck_unfinished(cutoff, session)]
