from src.tickets.service import Enqueue


def get_enqueue() -> Enqueue:
    from src.tickets.tasks import classify_ticket_task

    def enqueue(ticket_id: str) -> None:
        classify_ticket_task.apply_async(args=[ticket_id], queue="classification")

    return enqueue
