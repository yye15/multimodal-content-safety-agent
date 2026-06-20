from __future__ import annotations

from .schemas import Decision, RiskLabel


LABEL_NAMES = {
    RiskLabel.NORMAL: "普通内容",
    RiskLabel.AD_TRAFFIC: "私域引流",
    RiskLabel.FALSE_PROMOTION: "虚假功效宣传",
    RiskLabel.MINOR_RISK: "未成年人边界",
    RiskLabel.PRIVACY_LEAK: "隐私泄露",
    RiskLabel.SCAM_INDUCEMENT: "诈骗诱导",
    RiskLabel.VERBAL_ATTACK: "言语攻击",
    RiskLabel.VULGAR_BORDERLINE: "低俗资源导流",
}


DECISION_ACTIONS = {
    Decision.ALLOW: "放行",
    Decision.REVIEW: "人工复核",
    Decision.BLOCK: "拦截",
}


def generate_reason(
    labels: list[RiskLabel],
    decision: Decision,
    text_evidence: list[str],
    visual_evidence: list[str],
    policy_basis: list[str],
) -> str:
    if labels == [RiskLabel.NORMAL]:
        return "该内容属于普通互动或正常咨询，未发现明显内容安全风险，建议放行。"

    label_text = "、".join(LABEL_NAMES.get(label, label.value) for label in labels)
    evidence = text_evidence or visual_evidence
    evidence_text = f"命中证据包括“{'、'.join(evidence[:3])}”。" if evidence else "未提取到明确片段，但整体语义存在风险。"
    policy_text = policy_basis[0] if policy_basis else "根据平台内容安全策略，需要进行风险处置。"
    return f"该内容疑似包含{label_text}风险，{evidence_text}处置建议：{DECISION_ACTIONS[decision]}。主要依据：{policy_text}"
