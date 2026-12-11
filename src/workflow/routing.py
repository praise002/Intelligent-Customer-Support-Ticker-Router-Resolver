from dataclasses import dataclass

from src.tickets.enums import MatchStrength, Route, RoutingReason, Verdict


@dataclass(frozen=True)
class RouteDecision:
    route: Route
    reason: RoutingReason | None


def route_ticket(
    *,
    wants_human: bool,
    failed: bool,
    strength: MatchStrength,
    verdict: Verdict | None,
) -> RouteDecision:
    if wants_human:
        return RouteDecision(Route.handoff, RoutingReason.human_requested)
    if failed:
        return RouteDecision(Route.handoff, RoutingReason.ai_unavailable)
    if strength == MatchStrength.none:
        return RouteDecision(Route.handoff, RoutingReason.no_match)
    if verdict is None or verdict == Verdict.fabricated:
        return RouteDecision(Route.handoff, RoutingReason.fabrication)
    if verdict == Verdict.restricted_topic:
        return RouteDecision(Route.handoff, RoutingReason.policy_violation)
    if verdict == Verdict.contradicts_kb:
        return RouteDecision(Route.review, RoutingReason.contradicts_kb)
    if strength == MatchStrength.strong:
        return RouteDecision(Route.reply, None)
    return RouteDecision(Route.review, RoutingReason.weak_match)


_EXPLANATIONS = {
    RoutingReason.human_requested: "the customer asked for a person",
    RoutingReason.ai_unavailable: "the AI could not finish the ticket",
    RoutingReason.no_match: "the knowledge base has nothing relevant",
    RoutingReason.fabrication: "the draft went beyond what the knowledge base says",
    RoutingReason.policy_violation: "the question is about advice support cannot give",
    RoutingReason.contradicts_kb: "the draft conflicts with the knowledge base",
    RoutingReason.weak_match: "the best match is only partial",
}

_ROUTE_TEXT = {
    Route.reply: "the draft can be sent to the customer",
    Route.review: "a person reviews the draft before it is sent",
    Route.handoff: "a person takes over the ticket",
    Route.blocked: "the ticket was rejected by the input checks",
}


def explain_route(
    route: Route | None,
    reason: RoutingReason | None,
    strength: MatchStrength | None,
    top_score: float | None,
) -> str | None:
    if route is None:
        return None
    if route == Route.blocked:
        return "Blocked: " + _ROUTE_TEXT[route] + "."
    match = (
        f"Top match {top_score:.2f} is {strength.value}" if strength and top_score is not None else None
    )
    if route == Route.reply:
        return f"{match} and the draft is grounded, so {_ROUTE_TEXT[route]}."
    why = _EXPLANATIONS.get(reason, "") if reason else ""
    prefix = f"{match}; " if match else ""
    return f"{prefix}{why}, so {_ROUTE_TEXT[route]}."
