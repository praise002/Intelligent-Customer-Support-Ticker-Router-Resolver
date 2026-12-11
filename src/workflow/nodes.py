import logging

from src.ai.groundedness import check_groundedness
from src.ai.prompts.answer import build_answer_messages
from src.ai.retrieval import gather_evidence
from src.core.config import settings
from src.tickets.enums import MatchStrength
from src.tools.kyc_status import check_kyc_status
from src.workflow.deps import Deps
from src.workflow.routing import route_ticket
from src.workflow.state import TicketState

logger = logging.getLogger(__name__)

SNIPPET_CHARS = 240


def make_nodes(deps: Deps):
    async def retrieve(state: TicketState) -> TicketState:
        try:
            query = f"{state['subject']}. {state['description']}"
            evidence = await gather_evidence(query, deps.store, deps.reranker)
        except Exception as exc:
            logger.exception("retrieval failed")
            return {"failed": True, "error": type(exc).__name__, "strength": MatchStrength.none}

        shown = evidence.chunks[: settings.RAG_SOURCES_SHOWN]
        return {
            "top_score": evidence.top_score,
            "score_kind": evidence.score_kind,
            "strength": evidence.strength,
            "source_texts": [f"{s.chunk.title}\n{s.chunk.content}" for s in shown],
            "sources": [
                {
                    "title": s.chunk.title,
                    "section": s.chunk.section,
                    "score": round(s.score, 4),
                    "snippet": s.chunk.content[:SNIPPET_CHARS],
                }
                for s in shown
            ],
        }

    async def generate(state: TicketState) -> TicketState:
        try:
            completion = await deps.llm.complete(
                build_answer_messages(
                    state["subject"], state["description"], state["email"], state["source_texts"]
                ),
                tools=[check_kyc_status],
            )
            return {"draft": completion.text, "tool_results": completion.tool_results}
        except Exception as exc:
            logger.exception("answer generation failed")
            return {"failed": True, "error": type(exc).__name__}

    async def check_grounding(state: TicketState) -> TicketState:
        verdict = await check_groundedness(
            deps.llm,
            state["subject"],
            state["description"],
            state["draft"] or "",
            state["source_texts"],
            state.get("tool_results", []),
        )
        return {"verdict": verdict}

    async def route(state: TicketState) -> TicketState:
        decision = route_ticket(
            wants_human=state.get("wants_human", False),
            failed=state.get("failed", False),
            strength=state.get("strength", MatchStrength.none),
            verdict=state.get("verdict"),
        )
        return {"route": decision.route, "reason": decision.reason}

    return retrieve, generate, check_grounding, route
