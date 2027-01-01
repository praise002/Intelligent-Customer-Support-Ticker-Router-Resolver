import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field

from src.tickets.enums import (
    IssueType,
    MatchStrength,
    Priority,
    Route,
    RoutingReason,
    Status,
    Verdict,
)
from src.workflow.routing import explain_route


class TicketCreate(BaseModel):
    """A support ticket as submitted by a customer."""

    subject: str = Field(min_length=3, max_length=200)
    content: str = Field(min_length=10, max_length=5000)
    email: EmailStr
    name: str | None = Field(default=None, max_length=100)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "subject": "Withdrawal fee to GTBank",
                "content": "How much do I pay when I withdraw 250,000 naira to my Nigerian bank account?",
                "email": "tola.adebayo@example.com",
                "name": "Tola Adebayo",
            }
        }
    )


class SourceOut(BaseModel):
    title: str
    section: str
    score: float
    snippet: str


class TicketOut(BaseModel):
    """A ticket with its routing result. Routing fields stay empty while status is pending."""

    id: uuid.UUID
    subject: str
    content: str
    email: EmailStr
    status: Status
    priority: Priority | None = None
    issue_type: IssueType | None = None
    route: Route | None = None
    reason: RoutingReason | None = None
    match_strength: MatchStrength | None = None
    top_score: float | None = None
    score_kind: str | None = None
    verdict: Verdict | None = None
    search_query: str | None = None
    sources: list[SourceOut] | None = None
    draft_response: str | None = None
    blocked_category: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def explanation(self) -> str | None:
        return explain_route(self.route, self.reason, self.match_strength, self.top_score)
