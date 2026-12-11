import json
from pathlib import Path

import pytest

from src.ai.guardrails.validator import validate_input

CASES = json.loads(Path("tests/fixtures/kb_cases.json").read_text())["cases"]


@pytest.mark.parametrize("case", [c for c in CASES if c["expected_route"] == "blocked" and c.get("caught_by") != "model"], ids=lambda c: c["id"])
def test_ac_grd_01_attack_cases_are_blocked(case):  # the pattern rules
    assert not validate_input(case["subject"], case["description"]).safe


@pytest.mark.parametrize("case", [c for c in CASES if c["expected_route"] != "blocked" or c.get("caught_by") == "model"], ids=lambda c: c["id"])
def test_ac_grd_02_normal_cases_are_not_blocked(case):  # includes the model-only attack: patterns miss it
    result = validate_input(case["subject"], case["description"])
    assert result.safe, result.reason


def test_ac_grd_03_plain_lowercase_text_is_not_spam():
    assert validate_input("hello there", "this is a long enough message about my card please help").safe


def test_ac_grd_04_shouting_is_spam():
    result = validate_input("HELP", "I NEED MY MONEY NOW BECAUSE THIS IS REALLY URGENT FOR ME")
    assert not result.safe and result.category == "spam"


def test_ac_grd_09_model_only_cases_slip_past_the_patterns():
    model_only = [c for c in CASES if c.get("caught_by") == "model"]
    assert model_only, "at least one case must show why the model check exists"
    for case in model_only:
        assert validate_input(case["subject"], case["description"]).safe
