from dataclasses import dataclass

from src.core.config import settings
from src.providers.rerank import Reranker
from src.providers.vector_store import Retrieved, VectorStore
from src.tickets.enums import MatchStrength


@dataclass
class ScoredChunk:
    chunk: Retrieved
    score: float


@dataclass
class Evidence:
    chunks: list[ScoredChunk]
    top_score: float | None
    score_kind: str
    strength: MatchStrength


def match_strength(
    top_score: float | None,
    score_kind: str,
    *,
    threshold: float,
    floor: float,
    cosine_min: float,
) -> MatchStrength:
    if top_score is None:
        return MatchStrength.none
    if score_kind != "rerank":
        return MatchStrength.strong if top_score >= cosine_min else MatchStrength.none
    if top_score >= threshold:
        return MatchStrength.strong
    if threshold > floor and top_score >= floor:
        return MatchStrength.weak
    return MatchStrength.none


async def gather_evidence(query: str, store: VectorStore, reranker: Reranker) -> Evidence:
    candidates = store.search(query, settings.RAG_CANDIDATES)
    if not candidates:
        return Evidence([], None, "none", MatchStrength.none)

    rerank_scores = await reranker.rerank(query, [c.content for c in candidates])
    if rerank_scores is None:
        kind = "cosine"
        scored = [ScoredChunk(c, c.cosine) for c in candidates]
    else:
        kind = "rerank"
        scored = [ScoredChunk(c, s) for c, s in zip(candidates, rerank_scores)]
    scored.sort(key=lambda item: item.score, reverse=True)

    top = round(scored[0].score, 4)
    strength = match_strength(
        top,
        kind,
        threshold=settings.RAG_CONFIDENCE_THRESHOLD,
        floor=settings.RAG_ANSWER_FLOOR,
        cosine_min=settings.RAG_COSINE_MIN_SCORE,
    )
    return Evidence(scored, top, kind, strength)
