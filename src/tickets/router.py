import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.schemas import Envelope, ListEnvelope, ListMeta
from src.db.session import get_session
from src.tickets import service
from src.tickets.dependencies import get_enqueue
from src.tickets.enums import Route, Status
from src.tickets.schemas import TicketCreate, TicketOut
from src.tickets.service import Enqueue

router = APIRouter(prefix="/tickets", tags=["Tickets"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
EnqueueDep = Annotated[Enqueue, Depends(get_enqueue)]


@router.post("", status_code=201, summary="Submit a ticket")
async def submit_ticket(
    body: TicketCreate, session: SessionDep, enqueue: EnqueueDep
) -> Envelope[TicketOut]:
    """Stores the ticket and queues it for routing. A ticket that fails the input checks
    is stored as `blocked` and never queued. Fetch the result with `GET /tickets/{id}`."""
    ticket = await service.submit_ticket(body, enqueue, session)
    message = "Ticket blocked by input checks" if ticket.route == Route.blocked.value else "Ticket queued for routing"
    return Envelope(message=message, data=TicketOut.model_validate(ticket))


@router.get("", summary="List tickets")
async def list_tickets(
    session: SessionDep,
    route: Route | None = None,
    status: Status | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ListEnvelope[TicketOut]:
    """Newest first. Filter by route or status."""
    tickets, total = await service.list_tickets(
        route.value if route else None, status.value if status else None, limit, offset, session
    )
    return ListEnvelope(
        data=[TicketOut.model_validate(t) for t in tickets],
        meta=ListMeta(total=total, limit=limit, offset=offset),
    )


@router.get("/{ticket_id}", summary="Get one ticket and its routing result")
async def get_ticket(ticket_id: uuid.UUID, session: SessionDep) -> Envelope[TicketOut]:
    """While `status` is `pending` the routing fields are empty. Once `completed` they hold the
    route, the reason, the match strength, the verdict on the draft, the sources and the draft."""
    ticket = await service.get_ticket(ticket_id, session)
    return Envelope(data=TicketOut.model_validate(ticket))
