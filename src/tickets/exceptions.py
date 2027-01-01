from src.core.exceptions import AppError


class TicketNotFound(AppError):
    err_code = "ticket_not_found"
