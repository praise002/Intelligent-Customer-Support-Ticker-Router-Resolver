import pytest

from src.ai.retrieval import gather_evidence, match_strength
from src.tickets.enums import MatchStrength as S
from tests.fakes import FakeReranker, FakeStore, chunk

LIMITS = dict(threshold=0.5, floor=0.10, cosine_min=0.35)


@pytest.mark.parametrize(
    "score, kind, expected",
    [
        (0.8, "rerank", S.strong),
        (0.5, "rerank", S.strong),
        (0.3, "rerank", S.weak),
        (0.10, "rerank", S.weak),
        (0.05, "rerank", S.none),
        (None, "rerank", S.none),
        (0.4, "cosine", S.strong),
        (0.3, "cosine", S.none),
    ],
)
def test_ac_ret_01_match_strength(score, kind, expected):
    assert match_strength(score, kind, **LIMITS) == expected


def test_ac_ret_02_floor_not_below_threshold_means_nothing_is_weak():
    assert match_strength(0.3, "rerank", threshold=0.3, floor=0.3, cosine_min=0.35) == S.strong
    assert match_strength(0.2, "rerank", threshold=0.3, floor=0.3, cosine_min=0.35) == S.none


async def test_ac_ret_03_rerank_scores_decide_the_top_chunk():
    store = FakeStore([chunk("A", 0.9), chunk("B", 0.5)])
    evidence = await gather_evidence("q", store, FakeReranker([0.2, 0.9]))
    assert evidence.score_kind == "rerank"
    assert evidence.chunks[0].chunk.title == "B"
    assert evidence.top_score == 0.9 and evidence.strength == S.strong


async def test_ac_ret_04_failed_rerank_falls_back_to_cosine():
    store = FakeStore([chunk("A", 0.9)])
    evidence = await gather_evidence("q", store, FakeReranker(None))
    assert evidence.score_kind == "cosine" and evidence.strength == S.strong


async def test_ac_ret_05_empty_store_is_no_match():
    evidence = await gather_evidence("q", FakeStore([]), FakeReranker([]))
    assert evidence.strength == S.none and evidence.top_score is None


async def test_ac_ret_06_second_search_never_lowers_the_result():
    store = FakeStore([chunk("A"), chunk("B")])
    reranker = FakeReranker()
    reranker.per_call = [[0.3, 0.1], [0.2, 0.7]]
    evidence = await gather_evidence("rewrite", store, reranker, also="own words")
    assert [i.chunk.title for i in evidence.chunks] == ["B", "A"]
    assert [i.score for i in evidence.chunks] == [0.7, 0.3]  # each chunk keeps its higher score
    assert evidence.strength == S.strong


async def test_ac_ret_07_strong_first_search_means_no_second_search():
    store = FakeStore([chunk("A")])
    reranker = FakeReranker([0.9])
    await gather_evidence("rewrite", store, reranker, also="own words")
    assert store.queries == ["rewrite"]


async def test_ac_ret_08_scores_of_different_kinds_are_not_mixed():
    store = FakeStore([chunk("A", cosine=0.2)])
    reranker = FakeReranker()
    reranker.per_call = [[0.3], None]  # first search reranked, second fell back to cosine
    evidence = await gather_evidence("rewrite", store, reranker, also="own words")
    assert evidence.score_kind == "rerank" and evidence.top_score == 0.3
