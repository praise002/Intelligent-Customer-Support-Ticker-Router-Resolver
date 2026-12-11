import json
from pathlib import Path

from src.providers.kb_loader import load_kb_chunks

KB = "data/kb/halcyon-pay-faq.md"


def test_ac_kb_01_one_chunk_per_question_with_section():
    chunks = load_kb_chunks(KB)
    assert len(chunks) == 38
    assert all(c.title and c.section and c.content for c in chunks)
    assert chunks[0].title == "Who can open a Halcyon Pay account?"
    assert chunks[0].section == "Opening and verifying an account"


def test_ac_kb_02_every_expected_passage_is_in_the_kb():
    text = Path(KB).read_text()
    cases = json.loads(Path("tests/fixtures/kb_cases.json").read_text())["cases"]
    for case in cases:
        for passage in case.get("expected_passages", []):
            assert passage in text, f"{case['id']}: {passage}"


def test_ac_kb_03_cases_use_known_enums_and_routes():
    cases = json.loads(Path("tests/fixtures/kb_cases.json").read_text())["cases"]
    issue_types = {"account_verification", "cards", "transfers", "integrations", "fees", "account_access", "technical", "general"}
    assert len(cases) == 20 and len({c["id"] for c in cases}) == 20
    for case in cases:
        assert case["expected_route"] in {"reply", "review", "handoff", "blocked"}
        if "expected_issue_type" in case:
            assert case["expected_issue_type"] in issue_types
            assert case["expected_priority"] in {"high", "medium", "low"}
