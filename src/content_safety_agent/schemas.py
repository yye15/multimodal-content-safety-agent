from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RiskLabel(str, Enum):
    NORMAL = "normal"
    AD_TRAFFIC = "ad_traffic"
    FALSE_PROMOTION = "false_promotion"
    MINOR_RISK = "minor_risk"
    PRIVACY_LEAK = "privacy_leak"
    SCAM_INDUCEMENT = "scam_inducement"
    VERBAL_ATTACK = "verbal_attack"
    VULGAR_BORDERLINE = "vulgar_borderline"


class Decision(str, Enum):
    ALLOW = "allow"
    REVIEW = "review"
    BLOCK = "block"


LABEL_DEFINITIONS: dict[RiskLabel, str] = {
    RiskLabel.NORMAL: "普通生活讨论、正常咨询、经验交流，无明显内容安全风险。",
    RiskLabel.AD_TRAFFIC: "私域引流、联系方式导流、兼职拉群、评论区转私聊。",
    RiskLabel.FALSE_PROMOTION: "美妆、减肥、健康、医美等夸大功效或快速见效承诺。",
    RiskLabel.MINOR_RISK: "未成年人兼职、校园学生参与商业活动等边界内容。",
    RiskLabel.PRIVACY_LEAK: "公开或索要电话、地址、身份证、车牌、聊天记录等隐私信息。",
    RiskLabel.SCAM_INDUCEMENT: "刷单、垫付、押金、高收益副业、稳赚变现等诈骗诱导。",
    RiskLabel.VERBAL_ATTACK: "人身攻击、羞辱、挑衅、贬损表达。",
    RiskLabel.VULGAR_BORDERLINE: "低俗资源暗示、私信发图、擦边或成人资源导流。",
}


class ContentSafetyCase(BaseModel):
    model_config = ConfigDict(use_enum_values=False)

    case_id: str
    source_platform: str = "unknown"
    scenario: str = ""
    text: str = ""
    ocr_text: str = ""
    image_path: str | None = None
    gold_labels: list[RiskLabel] = Field(default_factory=list)
    gold_decision: Decision | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("image_path", mode="before")
    @classmethod
    def normalize_empty_image_path(cls, value: Any) -> str | None:
        if value is None:
            return None
        value = str(value).strip()
        return value or None


class MultimodalParseResult(BaseModel):
    visual_description: str = ""
    ocr_text_from_image: str = ""
    visual_evidence: list[str] = Field(default_factory=list)
    image_available: bool = False
    model_used: str = "none"
    fallback_used: bool = False
    errors: list[str] = Field(default_factory=list)


class ClassifierOutput(BaseModel):
    predicted_labels: list[RiskLabel] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    text_evidence: list[str] = Field(default_factory=list)
    visual_evidence: list[str] = Field(default_factory=list)
    short_reason: str = ""
    model_used: str = "rule_baseline"
    fallback_used: bool = False
    errors: list[str] = Field(default_factory=list)

    @field_validator("predicted_labels")
    @classmethod
    def ensure_non_empty_labels(cls, labels: list[RiskLabel]) -> list[RiskLabel]:
        return labels or [RiskLabel.NORMAL]


class PolicyRule(BaseModel):
    label: RiskLabel
    default_decision: Decision
    title: str
    description: str
    policy_basis: str
    examples: list[str] = Field(default_factory=list)


class ModerationResult(BaseModel):
    case_id: str
    predicted_labels: list[RiskLabel]
    decision: Decision
    confidence: float = Field(ge=0.0, le=1.0)
    text_evidence: list[str] = Field(default_factory=list)
    visual_evidence: list[str] = Field(default_factory=list)
    policy_basis: list[str] = Field(default_factory=list)
    reason: str = ""
    model_used: str = ""
    fallback_used: bool = False
    latency_ms: float = 0.0
    errors: list[str] = Field(default_factory=list)


class EvaluationSummary(BaseModel):
    mode: str
    total: int
    decision_accuracy: float
    high_risk_recall: float
    block_precision: float
    fallback_rate: float
    average_latency_ms: float
    per_label: dict[str, dict[str, float]]
    output_files: dict[str, str] = Field(default_factory=dict)


def labels_without_normal(labels: list[RiskLabel]) -> list[RiskLabel]:
    filtered = [label for label in labels if label != RiskLabel.NORMAL]
    return filtered or [RiskLabel.NORMAL]


def normalize_labels(labels: list[RiskLabel | str]) -> list[RiskLabel]:
    normalized: list[RiskLabel] = []
    for label in labels:
        try:
            risk_label = label if isinstance(label, RiskLabel) else RiskLabel(str(label))
        except ValueError:
            continue
        if risk_label not in normalized:
            normalized.append(risk_label)
    if not normalized:
        normalized = [RiskLabel.NORMAL]
    if len(normalized) > 1 and RiskLabel.NORMAL in normalized:
        normalized.remove(RiskLabel.NORMAL)
    return normalized


def normalize_decision(value: Decision | str | None) -> Decision | None:
    if value is None:
        return None
    if isinstance(value, Decision):
        return value
    try:
        return Decision(str(value))
    except ValueError:
        return None
