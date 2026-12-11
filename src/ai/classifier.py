import re
from typing import Literal

from pydantic import BaseModel, Field

from src.ai.prompts.classify import build_classify_messages
from src.providers.llm import LLMClient

# Clear, explicit asks for a person. These count without the model.
_ASKS_FOR_PERSON = re.compile(
    r"\b(talk|speak|chat)\s+(to|with)\s+(a\s+|an\s+)?(real\s+|live\s+)?(person|human|agent|someone|somebody)\b"
    r"|\b(real|live)\s+(person|human|agent)\b"
    r"|\bhuman\s+agent\b"
    r"|\bcustomer\s+(service|support)\s+(rep|agent|representative)\b",
    re.I,
)
# A quote the model gives only counts if it names a person.
_NAMES_A_PERSON = re.compile(
    r"\b(person|human|agent|representative|staff|team member|someone|somebody|manager|supervisor)\b", re.I
)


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
    human_request_quote: str = Field(
        default="", description="The customer's exact words asking for a person. Empty if they did not ask."
    )
    reasoning: str = ""


def _normalise(text: str) -> str:
    return " ".join(text.lower().split())


def confirm_human_request(subject: str, description: str, model_flag: bool, quote: str) -> bool:
    """`wants_human` skips the whole pipeline, so the model's flag alone is not enough. It counts
    if the ticket plainly asks for a person, or if the model quotes the customer's own words
    and that quote names a person. Stress, urgency and "what is going on?" never count."""
    text = f"{subject}\n{description}"
    if _ASKS_FOR_PERSON.search(text):
        return True
    quote = quote.strip()
    return bool(
        model_flag
        and quote
        and _normalise(quote) in _normalise(text)
        and _NAMES_A_PERSON.search(quote)
    )


async def classify_ticket(llm: LLMClient, subject: str, description: str) -> TicketClassification:
    result = await llm.structured(build_classify_messages(subject, description), TicketClassification)
    result.wants_human = confirm_human_request(
        subject, description, result.wants_human, result.human_request_quote
    )
    return result
