"""Show how well the knowledge base search does on every test ticket, so the thresholds can be
set between the tickets the KB can answer and those it cannot. Search and rerank only: it calls
the embedding and rerank models, never a chat model, and creates no tickets.

    python scripts/calibrate.py
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rich import box  # noqa: E402
from rich.console import Console  # noqa: E402
from rich.panel import Panel  # noqa: E402
from rich.table import Table  # noqa: E402

from src.ai.retrieval import gather_evidence  # noqa: E402
from src.core.config import settings  # noqa: E402
from src.workflow.deps import get_deps  # noqa: E402

CASES = Path("tests/fixtures/kb_cases.json")
STRENGTH_STYLE = {"strong": "bold green", "weak": "bold yellow", "none": "bold red"}
IN_KB = {True: "[green]yes[/]", "partly": "[yellow]partly[/]", False: "[red]no[/]"}


def bar(score: float | None, width: int = 10) -> str:
    if score is None:
        return "-"
    filled = max(0, min(width, round(score * width)))
    return f"{'█' * filled}[dim]{'░' * (width - filled)}[/] {score:.2f}"


def render(rows: list[tuple], console: Console) -> None:
    """`rows` are (case, strength, score, score_kind, top_title, hit). hit is None when the case
    names no expected article."""
    table = Table(title="Knowledge base search, per test ticket", box=box.ROUNDED, header_style="bold cyan")
    table.add_column("Ticket", style="bold", no_wrap=True)
    table.add_column("In the KB?", justify="center")
    table.add_column("Match score", no_wrap=True)
    table.add_column("Strength", justify="center")
    table.add_column("Right article\nfirst?", justify="center")
    table.add_column("Best article found", overflow="ellipsis", max_width=44, no_wrap=True)
    for case, strength, score, kind, title, hit in rows:
        note = "" if kind == "rerank" else " [dim](cosine)[/]"
        found = "[dim]-[/]" if hit is None else ("[green]✓[/]" if hit else "[red]✗[/]")
        table.add_row(
            case["id"], IN_KB[case["answerable"]], bar(score) + note,
            f"[{STRENGTH_STYLE[strength]}]{strength}[/]", found, title,
        )
    console.print(table)

    def span(flag: object) -> str:
        scores = [score for case, _, score, *_ in rows if case["answerable"] == flag and score is not None]
        return f"{min(scores):.2f} to {max(scores):.2f}" if scores else "n/a"

    checked = [hit for *_, hit in rows if hit is not None]
    console.print(
        Panel(
            f"[green]Answerable[/]      {span(True)}\n"
            f"[yellow]Partly[/]          {span('partly')}\n"
            f"[red]Not answerable[/]  {span(False)}\n\n"
            f"Current cut-offs: strong ≥ [bold]{settings.RAG_CONFIDENCE_THRESHOLD}[/], "
            f"weak ≥ [bold]{settings.RAG_ANSWER_FLOOR}[/], "
            f"cosine backup ≥ [bold]{settings.RAG_COSINE_MIN_SCORE}[/]\n"
            f"Right article ranked first: [bold]{sum(checked)}/{len(checked)}[/]",
            title="Score ranges", subtitle="set the cut-offs between the green and red ranges",
            border_style="cyan", expand=False,
        )
    )


async def main() -> None:
    console = Console()
    deps = get_deps()
    cases = [c for c in json.loads(CASES.read_text())["cases"] if c["expected_route"] != "blocked"]
    rows = []
    with console.status("Searching the knowledge base...") as status:
        for number, case in enumerate(cases, start=1):
            status.update(f"Searching the knowledge base  {number}/{len(cases)}  [bold]{case['id']}[/]")
            evidence = await gather_evidence(
                f"{case['subject']}. {case['description']}", deps.store, deps.reranker
            )
            top = evidence.chunks[0].chunk if evidence.chunks else None
            expected = case.get("expected_passages", [])
            hit = None
            if expected:
                hit = bool(top) and any(p in top.content or p in top.title for p in expected)
            rows.append(
                (case, evidence.strength.value, evidence.top_score, evidence.score_kind,
                 top.title if top else "-", hit)
            )
    render(rows, console)


if __name__ == "__main__":
    asyncio.run(main())
