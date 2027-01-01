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


async def _search(query: str, store: VectorStore, reranker: Reranker) -> Evidence:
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


def _merge(first: Evidence, second: Evidence) -> Evidence:
    """Keep each chunk's higher score, best first. Scores of different kinds are never mixed."""
    if second.score_kind != first.score_kind or not second.chunks:
        return first
    best: dict[str, ScoredChunk] = {}
    for item in [*first.chunks, *second.chunks]:
        key = item.chunk.title
        if key not in best or item.score > best[key].score:
            best[key] = item
    merged = sorted(best.values(), key=lambda item: item.score, reverse=True)
    top = round(merged[0].score, 4)
    strength = match_strength(
        top,
        first.score_kind,
        threshold=settings.RAG_CONFIDENCE_THRESHOLD,
        floor=settings.RAG_ANSWER_FLOOR,
        cosine_min=settings.RAG_COSINE_MIN_SCORE,
    )
    return Evidence(merged, top, first.score_kind, strength)


async def gather_evidence(
    query: str, store: VectorStore, reranker: Reranker, also: str | None = None
) -> Evidence:
    """Search with `query`. If the result is not strong and `also` (the customer's own words) is
    given, search that too and merge, so a poor rewrite can never lower the result."""
    evidence = await _search(query, store, reranker)
    if also and evidence.strength != MatchStrength.strong:
        evidence = _merge(evidence, await _search(also, store, reranker))
    return evidence
