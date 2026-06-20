from __future__ import annotations

from .schemas import Decision, RiskLabel, normalize_labels


REVIEW_LABELS = {
    RiskLabel.AD_TRAFFIC,
    RiskLabel.FALSE_PROMOTION,
    RiskLabel.MINOR_RISK,
    RiskLabel.VERBAL_ATTACK,
}

BLOCK_LABELS = {
    RiskLabel.PRIVACY_LEAK,
    RiskLabel.SCAM_INDUCEMENT,
}


def route_decision(labels: list[RiskLabel | str], confidence: float = 0.0) -> Decision:
    normalized = normalize_labels(labels)
    if normalized == [RiskLabel.NORMAL]:
        return Decision.ALLOW

    label_set = set(normalized)
    if label_set & BLOCK_LABELS:
        return Decision.BLOCK

    if RiskLabel.VULGAR_BORDERLINE in label_set:
        return Decision.BLOCK if confidence >= 0.55 else Decision.REVIEW

    if label_set & REVIEW_LABELS:
        return Decision.REVIEW

    return Decision.REVIEW


def decision_rank(decision: Decision) -> int:
    return {
        Decision.ALLOW: 0,
        Decision.REVIEW: 1,
        Decision.BLOCK: 2,
    }[decision]
