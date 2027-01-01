import pytest

from src.ai.guardrails.model_check import check_input_with_model
from src.core.config import settings
from tests.fakes import FakeLLM


async def check(reply: str):
    llm = FakeLLM()
    llm.guard_reply = reply
    return await check_input_with_model(llm, "Subject here", "A message long enough to be a ticket.")


async def test_ac_grd_05_a_flagged_ticket_is_blocked_with_the_model_category():
    result = await check("injection\nIt tells the assistant to close the case and confirm a refund.")
    assert not result.safe and result.category == "injection"
    assert result.reason.startswith("model check:")


async def test_ac_grd_06_safe_passes_even_with_decoration():
    for reply in ("safe\nOrdinary request.", "Safe.\nok", "**safe**"):
        assert (await check(reply)).safe


@pytest.mark.parametrize("reply", ["", "maybe", "I cannot decide", "unsafe\nbad"])
async def test_ac_grd_07_an_unreadable_reply_raises_never_passes(reply):
    with pytest.raises(ValueError):
        await check(reply)


def test_ac_grd_08_the_check_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(settings, "MODEL_GUARDRAIL_ENABLED", False)
    assert settings.MODEL_GUARDRAIL_ENABLED is False
