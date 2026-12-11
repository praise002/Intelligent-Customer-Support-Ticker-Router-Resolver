import logging

from src.ai.prompts.rewrite import build_rewrite_messages
from src.core.config import settings
from src.providers.llm import LLMClient

logger = logging.getLogger(__name__)

MAX_QUERY_CHARS = 400


def raw_query(subject: str, description: str) -> str:
    return f"{subject}. {description}"


def same_query(a: str, b: str) -> bool:
    return " ".join(a.lower().split()) == " ".join(b.lower().split())


async def build_search_query(llm: LLMClient, subject: str, description: str) -> str:
    """The text used to search the knowledge base: a model rewrite of the ticket, or the raw
    ticket text if rewriting is off, fails or returns nothing. Never fails the ticket."""
    raw = raw_query(subject, description)
    if not settings.QUERY_REWRITE_ENABLED:
        return raw
    try:
        text = await llm.complete(build_rewrite_messages(subject, description))
    except Exception as exc:
        logger.warning("query rewrite failed, using the raw ticket text: %s", type(exc).__name__)
        return raw
    lines = [line.strip().strip("\"'") for line in text.strip().splitlines() if line.strip()]
    return lines[0][:MAX_QUERY_CHARS] if lines else raw
