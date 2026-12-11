import pytest

from src.tickets.enums import MatchStrength as S
from src.tickets.enums import Route, RoutingReason as R
from src.tickets.enums import Verdict as V
from src.workflow.routing import explain_route, route_ticket


def decide(strength, verdict, wants_human=False, failed=False):
    return route_ticket(wants_human=wants_human, failed=failed, strength=strength, verdict=verdict)


@pytest.mark.parametrize(
    "strength, verdict, route, reason",
    [
        (S.strong, V.clean, Route.reply, None),
        (S.weak, V.clean, Route.review, R.weak_match),
        (S.strong, V.contradicts_kb, Route.review, R.contradicts_kb),
        (S.weak, V.contradicts_kb, Route.review, R.contradicts_kb),
        (S.none, None, Route.handoff, R.no_match),
        (S.none, V.clean, Route.handoff, R.no_match),
        (S.strong, V.fabricated, Route.handoff, R.fabrication),
        (S.weak, V.fabricated, Route.handoff, R.fabrication),
        (S.strong, V.restricted_topic, Route.handoff, R.policy_violation),
        (S.strong, None, Route.handoff, R.fabrication),
    ],
)
def test_ac_wf_01_route_table(strength, verdict, route, reason):
    decision = decide(strength, verdict)
    assert (decision.route, decision.reason) == (route, reason)


def test_ac_wf_02_customer_asking_for_a_person_goes_to_handoff_first():
    decision = decide(S.strong, V.clean, wants_human=True)
    assert (decision.route, decision.reason) == (Route.handoff, R.human_requested)


def test_ac_wf_03_failed_model_call_goes_to_handoff():
    decision = decide(S.strong, V.clean, failed=True)
    assert (decision.route, decision.reason) == (Route.handoff, R.ai_unavailable)


def test_ac_wf_04_explanation_is_one_sentence_with_the_reason():
    text = explain_route(Route.review, R.weak_match, S.weak, 0.31)
    assert "0.31" in text and "weak" in text and "reviews the draft" in text
    assert explain_route(None, None, None, None) is None
    assert explain_route(Route.blocked, None, None, None).startswith("Blocked")
