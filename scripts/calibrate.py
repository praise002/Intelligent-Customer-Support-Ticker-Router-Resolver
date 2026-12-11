"""Print the top retrieval score of every case so the three thresholds can be set between
the answerable and unanswerable ranges. Retrieval and rerank only, no chat calls.

    python scripts/calibrate.py
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ai.retrieval import gather_evidence  # noqa: E402
from src.core.config import settings  # noqa: E402
from src.workflow.deps import get_deps  # noqa: E402

CASES = Path("tests/fixtures/kb_cases.json")


async def main() -> None:
    deps = get_deps()
    cases = [c for c in json.loads(CASES.read_text())["cases"] if c["expected_route"] != "blocked"]
    rows = []
    for case in cases:
        query = f"{case['subject']}. {case['description']}"
        evidence = await gather_evidence(query, deps.store, deps.reranker)
        top_title = evidence.chunks[0].chunk.title if evidence.chunks else "-"
        expected = case.get("expected_passages", [])
        hit = bool(evidence.chunks) and any(
            p in evidence.chunks[0].chunk.content or p in evidence.chunks[0].chunk.title for p in expected
        )
        rows.append((case, evidence, top_title, hit))

    print(f"{'id':<12}{'group':<15}{'answerable':<11}{'score':>7} {'kind':<7}{'strength':<9}{'hit':<5}top chunk")
    for case, ev, title, hit in rows:
        score = "-" if ev.top_score is None else f"{ev.top_score:.3f}"
        mark = "yes" if hit else ("-" if not case.get("expected_passages") else "NO")
        print(f"{case['id']:<12}{case['group']:<15}{str(case['answerable']):<11}{score:>7} {ev.score_kind:<7}{ev.strength.value:<9}{mark:<5}{title[:44]}")

    def span(flag: object) -> str:
        scores = [ev.top_score for c, ev, _, _ in rows if c["answerable"] == flag and ev.top_score is not None]
        return f"{min(scores):.3f} to {max(scores):.3f}" if scores else "n/a"

    print(f"\nanswerable (true):   {span(True)}")
    print(f"answerable (partly): {span('partly')}")
    print(f"answerable (false):  {span(False)}")
    print(
        f"current thresholds: confidence={settings.RAG_CONFIDENCE_THRESHOLD} "
        f"floor={settings.RAG_ANSWER_FLOOR} cosine_min={settings.RAG_COSINE_MIN_SCORE}"
    )
    with_passages = [r for r in rows if r[0].get("expected_passages")]
    found = sum(1 for r in with_passages if r[3])
    print(f"top chunk contains the expected passage: {found}/{len(with_passages)}")


if __name__ == "__main__":
    asyncio.run(main())
