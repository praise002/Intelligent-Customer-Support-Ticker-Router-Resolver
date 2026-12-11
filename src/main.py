import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from src.core.config import settings
from src.core.error_registry import register_error_handlers
from src.core.health import router as health_router
from src.core.logging import setup_logging
from src.tickets.router import router as tickets_router

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    logging.getLogger(__name__).info("API started")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Halcyon Pay Ticket Router",
        description=(
            "Submit a support ticket. A background worker classifies it, searches the knowledge base, "
            "drafts an answer, checks the draft against the sources and routes it: "
            "`reply`, `review` or `handoff`."
        ),
        version="1.0.0",
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"]
    )
    register_error_handlers(app)
    app.include_router(tickets_router, prefix=API_PREFIX)
    app.include_router(health_router, prefix=API_PREFIX)

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse(url=f"{API_PREFIX}/docs")

    return app


app = create_app()
