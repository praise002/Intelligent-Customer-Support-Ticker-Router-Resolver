import logging

from src.ai.guardrails.validator import InputValidation
from src.ai.prompts.guardrail import build_guardrail_messages
from src.providers.llm import LLMClient

logger = logging.getLogger(__name__)

CATEGORIES = {"injection", "jailbreak", "abuse", "spam"}


async def check_input_with_model(llm: LLMClient, subject: str, description: str) -> InputValidation:
    """The second input check, run only on tickets the pattern rules let through. A reply that
    cannot be read raises, so the task retries and then the ticket goes to a person: a ticket that
    could not be checked is never treated as safe."""
    text = await llm.complete(build_guardrail_messages(subject, description))
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    word = lines[0].lower().strip(" .:*`\"'") if lines else ""
    if word == "safe":
        return InputValidation(safe=True)
    if word in CATEGORIES:
        reason = lines[1][:200] if len(lines) > 1 else "flagged by the model check"
        logger.warning("ticket blocked by the model check (%s)", word)
        return InputValidation(safe=False, reason=f"model check: {reason}", category=word)
    raise ValueError("unreadable guardrail reply")
