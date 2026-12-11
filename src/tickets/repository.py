import uuid
from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.tickets.models import Ticket


async def add(ticket: Ticket, session: AsyncSession) -> Ticket:
    session.add(ticket)
    await session.flush()
    return ticket


async def get(ticket_id: uuid.UUID, session: AsyncSession) -> Ticket | None:
    return await session.get(Ticket, ticket_id)


async def list_page(
    route: str | None, status: str | None, limit: int, offset: int, session: AsyncSession
) -> tuple[list[Ticket], int]:
    filters = []
    if route:
        filters.append(Ticket.route == route)
    if status:
        filters.append(Ticket.status == status)
    total = await session.scalar(select(func.count()).select_from(Ticket).where(*filters))
    rows = await session.scalars(
        select(Ticket).where(*filters).order_by(Ticket.created_at.desc()).limit(limit).offset(offset)
    )
    return list(rows), int(total or 0)


async def claim(
    ticket_id: uuid.UUID, claimer: str, idle_since: datetime, session: AsyncSession
) -> bool:
    """Atomically take a ticket for one worker task. One UPDATE, so two workers cannot both win.

    Allowed when the ticket is `pending`, when this same task already holds it (a Celery
    retry keeps its task id), or when the holder has been idle since `idle_since`."""
    result = await session.execute(
        update(Ticket)
        .where(
            Ticket.id == ticket_id,
            or_(
                Ticket.status == "pending",
                (Ticket.status == "processing") & (Ticket.claimed_by == claimer),
                (Ticket.status == "processing") & (Ticket.updated_at < idle_since),
            ),
        )
        .values(status="processing", claimed_by=claimer)
    )
    return result.rowcount == 1


async def stuck_unfinished(idle_since: datetime, session: AsyncSession) -> list[Ticket]:
    """Tickets still `pending` or `processing` with no update since `idle_since`."""
    rows = await session.scalars(
        select(Ticket).where(
            Ticket.status.in_(["pending", "processing"]), Ticket.updated_at < idle_since
        )
    )
    return list(rows)
