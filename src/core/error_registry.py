from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.core.exceptions import AppError
from src.tickets.exceptions import TicketNotFound

STATUS_BY_ERROR: dict[type[AppError], int] = {
    TicketNotFound: 404,
}


def _failure(status_code: int, message: str, err_code: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"status": "failure", "message": message, "err_code": err_code},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return _failure(STATUS_BY_ERROR.get(type(exc), 400), exc.message, exc.err_code)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        location = ".".join(str(part) for part in first.get("loc", []) if part != "body")
        message = f"{location}: {first.get('msg', 'invalid request')}".strip(": ")
        return _failure(422, message, "validation_error")
