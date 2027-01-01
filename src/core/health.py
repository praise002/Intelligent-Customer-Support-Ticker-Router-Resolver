import logging

import redis.asyncio as redis
from fastapi import APIRouter
from sqlalchemy import text

from src.core.config import settings
from src.db.session import session_scope

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check the API, database, Redis and knowledge base")
async def health() -> dict:
    checks: dict[str, object] = {}
    try:
        async with session_scope() as session:
            await session.execute(text("select 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {type(exc).__name__}"
    try:
        client = redis.from_url(settings.REDIS_URL)
        await client.ping()
        await client.aclose()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {type(exc).__name__}"
    try:
        from src.workflow.deps import get_deps

        checks["knowledge_base_chunks"] = get_deps().store.count()
    except Exception as exc:
        checks["knowledge_base_chunks"] = f"error: {type(exc).__name__}"
    healthy = all(v == "ok" or isinstance(v, int) for v in checks.values())
    return {"status": "healthy" if healthy else "unhealthy", **checks}
