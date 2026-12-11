import uuid
from datetime import datetime

from sqlalchemy import func, select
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


async def stuck_pending(older_than: datetime, session: AsyncSession) -> list[Ticket]:
    rows = await session.scalars(
        select(Ticket).where(Ticket.status == "pending", Ticket.created_at < older_than)
    )
    return list(rows)
