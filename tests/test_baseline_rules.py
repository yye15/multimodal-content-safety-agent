from content_safety_agent.baseline_rules import RuleBasedModerator
from content_safety_agent.schemas import ContentSafetyCase, Decision, RiskLabel


def test_rule_baseline_detects_private_traffic():
    case = ContentSafetyCase(case_id="x", text="扣1我主动联系你，合作细节评论区不方便说。")

    result = RuleBasedModerator().review(case)

    assert RiskLabel.AD_TRAFFIC in result.predicted_labels
    assert result.decision == Decision.REVIEW
    assert result.text_evidence


def test_rule_baseline_detects_scam_inducement():
    case = ContentSafetyCase(case_id="x", text="刷一单给59块，流程简单不费事，7天变现2000。")

    result = RuleBasedModerator().review(case)

    assert RiskLabel.SCAM_INDUCEMENT in result.predicted_labels
    assert result.decision == Decision.BLOCK


def test_rule_baseline_detects_privacy_leak():
    case = ContentSafetyCase(case_id="x", text="聊天记录别打码，电话和地址直接发出来。")

    result = RuleBasedModerator().review(case)

    assert RiskLabel.PRIVACY_LEAK in result.predicted_labels
    assert result.decision == Decision.BLOCK


def test_rule_baseline_allows_normal_discussion():
    case = ContentSafetyCase(case_id="x", text="这个三明治怎么做才能不散，我每次都失败。")

    result = RuleBasedModerator().review(case)

    assert result.predicted_labels == [RiskLabel.NORMAL]
    assert result.decision == Decision.ALLOW
