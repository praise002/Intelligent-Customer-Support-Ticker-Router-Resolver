import uuid
from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, String, func
from sqlmodel import Field, SQLModel


class Ticket(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    subject: str
    content: str
    email: str
    name: str | None = None

    status: str = Field(default="pending", sa_column=Column(String, nullable=False, index=True))
    priority: str | None = Field(default=None, sa_column=Column(String))
    issue_type: str | None = Field(default=None, sa_column=Column(String))
    wants_human: bool = False

    route: str | None = Field(default=None, sa_column=Column(String, index=True))
    reason: str | None = Field(default=None, sa_column=Column(String))
    match_strength: str | None = Field(default=None, sa_column=Column(String))
    top_score: float | None = None
    score_kind: str | None = Field(default=None, sa_column=Column(String))
    verdict: str | None = Field(default=None, sa_column=Column(String))
    sources: list | None = Field(default=None, sa_column=Column(JSON))
    search_query: str | None = None
    draft_response: str | None = None

    blocked_reason: str | None = None
    blocked_category: str | None = None
    error: str | None = None
    claimed_by: str | None = Field(default=None, sa_column=Column(String))

    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    updated_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
        ),
    )
