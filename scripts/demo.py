"""Post every case in tests/fixtures/kb_cases.json to a running API and print the routing table.

    python scripts/demo.py                 # all 20 cases
    python scripts/demo.py --only kb-01,partial-01,none-02,atk-03
    python scripts/demo.py --api http://localhost:8000/api/v1
"""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

CASES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "kb_cases.json"
TIMEOUT_SECONDS = 120


def wait_for_result(client: httpx.Client, ticket_id: str) -> dict:
    deadline = time.time() + TIMEOUT_SECONDS
    while time.time() < deadline:
        data = client.get(f"/tickets/{ticket_id}").json()["data"]
        if data["status"] not in ("pending", "processing"):
            return data
        time.sleep(1.5)
    return {"status": "timeout"}


ROUTE_STYLE = {"reply": "green", "review": "yellow", "handoff": "magenta", "blocked": "red"}
STRENGTH_STYLE = {"strong": "green", "weak": "yellow", "none": "red"}


def badge(route: str) -> str:
    colour = ROUTE_STYLE.get(route, "white")
    return f"[bold black on {colour}] {route.upper()} [/]"


def match_text(data: dict) -> str:
    strength = data.get("match_strength")
    if not strength:
        return "[dim]not searched[/]"
    score = "" if data.get("top_score") is None else f" {data['top_score']:.2f}"
    return f"[{STRENGTH_STYLE.get(strength, 'white')}]{strength}[/]{score}"


def render_ticket(case: dict, data: dict, console: Console) -> None:
    """One card per ticket: what came in, what was decided and why."""
    route = data.get("route") or data.get("status")
    lines = [f"[dim]Ticket[/]    {escape(case['subject'])}"]
    if data.get("search_query"):
        lines.append(f"[dim]Searched[/]  {escape(data['search_query'])}")
    if data.get("sources"):
        lines.append(f"[dim]Article[/]   {escape(data['sources'][0]['title'])}")
    lines.append(f"[dim]Why[/]       {escape(data.get('explanation') or '-')}")
    if data.get("draft_response"):
        lines.append("")
        lines.append(f"[italic]{escape(data['draft_response'][:600])}[/]")
    console.print(
        Panel(
            "\n".join(lines),
            title=f"{case['id']}  {badge(route)}",
            title_align="left",
            border_style=ROUTE_STYLE.get(route, "white"),
        )
    )


def summary_table(results: list[tuple[dict, dict]]) -> Table:
    table = Table(title="Routing results", box=box.ROUNDED, header_style="bold cyan")
    for column in ("Ticket", "Issue", "Priority", "Match", "Verdict", "Route", "Reason", "Expected"):
        table.add_column(column, no_wrap=column in ("Ticket", "Route"))
    for case, data in results:
        route = data.get("route") or data.get("status")
        ok = route == case["expected_route"]
        table.add_row(
            case["id"],
            str(data.get("issue_type") or "-").replace("_", " "),
            str(data.get("priority") or "-"),
            match_text(data),
            str(data.get("verdict") or "-").replace("_", " "),
            badge(route),
            str(data.get("reason") or "-").replace("_", " "),
            "[green]✓[/]" if ok else f"[red]✗ {case['expected_route']}[/]",
        )
    return table


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000/api/v1")
    parser.add_argument("--only", default="")
    parser.add_argument("--details", action="store_true", help="print a card with the draft for each ticket")
    args = parser.parse_args()

    console = Console()
    cases = json.loads(CASES.read_text())["cases"]
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    results: list[tuple[dict, dict]] = []
    with httpx.Client(base_url=args.api, timeout=30) as client:
        submitted = []
        try:
            for case in cases:
                payload = {"subject": case["subject"], "content": case["description"], "email": case["sender"]}
                response = client.post("/tickets", json=payload)
                response.raise_for_status()
                submitted.append((case, response.json()["data"]["id"]))
        except httpx.ConnectError:
            console.print(f"[red]Cannot reach the API at {args.api}.[/] Start it with: docker compose up -d")
            return 1
        console.print(f"Submitted [bold]{len(submitted)}[/] tickets. Waiting for the workers...\n")
        for case, ticket_id in submitted:
            with console.status(f"Routing [bold]{case['id']}[/]..."):
                data = wait_for_result(client, ticket_id)
            results.append((case, data))
            if args.details:
                render_ticket(case, data, console)

    console.print(summary_table(results))
    matched = sum((d.get("route") or d.get("status")) == c["expected_route"] for c, d in results)
    console.print(f"\n[bold]{matched}/{len(results)}[/] routed as expected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
