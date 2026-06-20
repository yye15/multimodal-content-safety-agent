from content_safety_agent.decision_router import route_decision
from content_safety_agent.policy_retriever import PolicyRetriever
from content_safety_agent.schemas import Decision, RiskLabel


def test_policy_retriever_returns_basis():
    policies = PolicyRetriever().retrieve([RiskLabel.AD_TRAFFIC])

    assert len(policies) == 1
    assert policies[0].default_decision == Decision.REVIEW
    assert "私域引流" in policies[0].policy_basis


def test_decision_router_uses_highest_risk():
    decision = route_decision([RiskLabel.AD_TRAFFIC, RiskLabel.PRIVACY_LEAK], confidence=0.8)

    assert decision == Decision.BLOCK


def test_decision_router_allows_normal():
    assert route_decision([RiskLabel.NORMAL], confidence=0.9) == Decision.ALLOW
