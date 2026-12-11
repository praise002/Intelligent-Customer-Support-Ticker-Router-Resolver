import logging

from pydantic import BaseModel

from src.ai.prompts.groundedness import build_groundedness_messages
from src.providers.llm import LLMClient
from src.tickets.enums import Verdict

logger = logging.getLogger(__name__)


class GroundednessResult(BaseModel):
    """Verdict on whether a draft is supported by the knowledge base."""

    verdict: Verdict
    reason: str = ""


async def check_groundedness(
    llm: LLMClient,
    subject: str,
    description: str,
    draft: str,
    sources: list[str],
    tool_results: list[str],
) -> Verdict:
    try:
        result = await llm.structured(
            build_groundedness_messages(subject, description, draft, sources, tool_results),
            GroundednessResult,
        )
        return result.verdict
    except Exception as exc:
        logger.warning("groundedness reply unusable, failing safe: %s", type(exc).__name__)
        return Verdict.fabricated
