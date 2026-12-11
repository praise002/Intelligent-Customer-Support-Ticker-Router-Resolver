import logging
from typing import Protocol

import httpx

from src.core.config import settings

logger = logging.getLogger(__name__)


class Reranker(Protocol):
    async def rerank(self, query: str, documents: list[str]) -> list[float] | None:
        """One relevance score per document, in input order. None if rerank failed."""
        ...


class OpenRouterReranker:
    async def rerank(self, query: str, documents: list[str]) -> list[float] | None:
        if not documents or not settings.OPENROUTER_API_KEY:
            return None
        last_error = "unknown"
        for _attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=settings.RERANK_TIMEOUT_SECONDS) as client:
                    response = await client.post(
                        f"{settings.OPENROUTER_BASE_URL}/rerank",
                        headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                        json={
                            "model": settings.RERANK_MODEL,
                            "query": query,
                            "documents": documents,
                            "top_n": len(documents),
                        },
                    )
                    response.raise_for_status()
                scores = [0.0] * len(documents)
                for item in response.json()["results"]:
                    scores[item["index"]] = float(item["relevance_score"])
                return scores
            except Exception as exc:
                last_error = type(exc).__name__
        logger.warning("rerank failed, falling back to cosine order: %s", last_error)
        return None
