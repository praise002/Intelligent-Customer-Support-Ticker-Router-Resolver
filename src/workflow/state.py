from typing import TypedDict

from src.tickets.enums import MatchStrength, Route, RoutingReason, Verdict


class TicketState(TypedDict, total=False):
    subject: str
    description: str
    email: str
    wants_human: bool

    sources: list[dict]
    source_texts: list[str]
    top_score: float | None
    score_kind: str
    strength: MatchStrength

    draft: str | None
    tool_results: list[str]
    verdict: Verdict | None

    failed: bool
    error: str | None

    route: Route
    reason: RoutingReason | None
