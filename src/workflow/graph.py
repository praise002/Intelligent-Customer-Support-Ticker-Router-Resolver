from langgraph.graph import END, START, StateGraph

from src.tickets.enums import MatchStrength
from src.workflow.deps import Deps
from src.workflow.nodes import make_nodes
from src.workflow.state import TicketState


def _first_step(state: TicketState) -> str:
    return "route" if state.get("wants_human") else "retrieve"


def _after_retrieve(state: TicketState) -> str:
    if state.get("failed") or state.get("strength") == MatchStrength.none:
        return "route"
    return "generate"


def _after_generate(state: TicketState) -> str:
    return "route" if state.get("failed") else "check_grounding"


def build_workflow(deps: Deps):
    retrieve, generate, check_grounding, route = make_nodes(deps)

    graph = StateGraph(TicketState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_node("check_grounding", check_grounding)
    graph.add_node("route", route)

    graph.add_conditional_edges(START, _first_step, {"route": "route", "retrieve": "retrieve"})
    graph.add_conditional_edges(
        "retrieve", _after_retrieve, {"route": "route", "generate": "generate"}
    )
    graph.add_conditional_edges(
        "generate", _after_generate, {"route": "route", "check_grounding": "check_grounding"}
    )
    graph.add_edge("check_grounding", "route")
    graph.add_edge("route", END)
    return graph.compile()
