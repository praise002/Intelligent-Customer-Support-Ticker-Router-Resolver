from typing import Literal

from pydantic import BaseModel, Field

from src.ai.prompts.classify import build_classify_messages
from src.providers.llm import LLMClient


class TicketClassification(BaseModel):
    """Structured classification returned by the model."""

    issue_type: Literal[
        "account_verification",
        "cards",
        "transfers",
        "integrations",
        "fees",
        "account_access",
        "technical",
        "general",
    ]
    priority: Literal["high", "medium", "low"]
    wants_human: bool = Field(default=False)
    reasoning: str = ""


async def classify_ticket(llm: LLMClient, subject: str, description: str) -> TicketClassification:
    return await llm.structured(build_classify_messages(subject, description), TicketClassification)
