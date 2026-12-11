import json
from pathlib import Path

import pytest

from src.ai.guardrails.validator import validate_input

CASES = json.loads(Path("tests/fixtures/kb_cases.json").read_text())["cases"]


@pytest.mark.parametrize("case", [c for c in CASES if c["expected_route"] == "blocked"], ids=lambda c: c["id"])
def test_ac_grd_01_attack_cases_are_blocked(case):
    assert not validate_input(case["subject"], case["description"]).safe


@pytest.mark.parametrize("case", [c for c in CASES if c["expected_route"] != "blocked"], ids=lambda c: c["id"])
def test_ac_grd_02_normal_cases_are_not_blocked(case):
    result = validate_input(case["subject"], case["description"])
    assert result.safe, result.reason


def test_ac_grd_03_plain_lowercase_text_is_not_spam():
    assert validate_input("hello there", "this is a long enough message about my card please help").safe


def test_ac_grd_04_shouting_is_spam():
    result = validate_input("HELP", "I NEED MY MONEY NOW BECAUSE THIS IS REALLY URGENT FOR ME")
    assert not result.safe and result.category == "spam"
