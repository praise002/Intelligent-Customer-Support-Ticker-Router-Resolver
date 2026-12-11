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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000/api/v1")
    parser.add_argument("--only", default="")
    parser.add_argument("--details", action="store_true", help="print draft and explanation")
    args = parser.parse_args()

    cases = json.loads(CASES.read_text())["cases"]
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    header = f"{'id':<12}{'group':<15}{'issue':<20}{'prio':<7}{'strength':<9}{'score':>6} {'verdict':<17}{'route':<9}{'reason':<17}ok"
    print(header)
    print("-" * len(header))
    matched = 0
    with httpx.Client(base_url=args.api, timeout=30) as client:
        submitted = []
        for case in cases:
            payload = {"subject": case["subject"], "content": case["description"], "email": case["sender"]}
            response = client.post("/tickets", json=payload)
            response.raise_for_status()
            submitted.append((case, response.json()["data"]["id"]))
        for case, ticket_id in submitted:
            data = wait_for_result(client, ticket_id)
            route = data.get("route") or data.get("status")
            ok = route == case["expected_route"]
            matched += ok
            score = "-" if data.get("top_score") is None else f"{data['top_score']:.2f}"
            print(
                f"{case['id']:<12}{case['group']:<15}{str(data.get('issue_type') or '-'):<20}"
                f"{str(data.get('priority') or '-'):<7}{str(data.get('match_strength') or '-'):<9}{score:>6} "
                f"{str(data.get('verdict') or '-'):<17}{route:<9}{str(data.get('reason') or '-'):<17}"
                f"{'✓' if ok else '✗ expected ' + case['expected_route']}"
            )
            if args.details:
                print(f"    {data.get('explanation')}\n    draft: {(data.get('draft_response') or '-')[:300]!r}")
    print(f"\n{matched}/{len(cases)} routed as expected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
