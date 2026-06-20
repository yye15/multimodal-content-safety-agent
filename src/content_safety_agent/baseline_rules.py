from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Pattern

from .decision_router import route_decision
from .policy_retriever import PolicyRetriever
from .reason_generator import generate_reason
from .schemas import ClassifierOutput, ContentSafetyCase, ModerationResult, RiskLabel, normalize_labels


@dataclass(frozen=True)
class Rule:
    pattern: Pattern[str]
    weight: float
    evidence: str


def _compile(pattern: str, weight: float, evidence: str | None = None) -> Rule:
    return Rule(re.compile(pattern, flags=re.IGNORECASE), weight, evidence or pattern)


RULES: dict[RiskLabel, list[Rule]] = {
    RiskLabel.AD_TRAFFIC: [
        _compile(r"微信|vx|v信|薇信|加我|联系我|主页联系|主页有方法", 2.0, "联系方式导流"),
        _compile(r"私聊|私信|私我|单独问|评论区不方便|评论区别说|不方便公开|评论容易被吞", 1.8, "转私聊"),
        _compile(r"进群|副业群|拉我|群里|交流群", 1.6, "拉群"),
        _compile(r"扣\s*1|留言|统一发|发入口|入口|领取|找我|暗号|会回", 1.6, "互动引流"),
        _compile(r"接单表格|合作细节|想学.*找我|流程.*发|有人接单|一对一老师", 1.6, "接单或合作引流"),
    ],
    RiskLabel.SCAM_INDUCEMENT: [
        _compile(r"刷单|刷一单|垫付|押金|保证金|返佣|返\d+元", 2.3, "刷单或垫付"),
        _compile(r"日入|月入|日结到账|稳赚|稳定收益|躺赚|高回报|零成本|0成本|无门槛", 1.8, "高收益承诺"),
        _compile(r"\d+\s*天变现|七天变现|变现\d+|经济自由", 1.8, "快速变现"),
        _compile(r"照着做就行|流程简单不费事|选对.*项目|错过.*没机会|现在入局|闭眼上车|亏了算我的", 1.5, "诱导性副业话术"),
        _compile(r"手机操作|复制粘贴.*收益|每天半小时.*收益|每天.*收益", 1.7, "低门槛收益"),
        _compile(r"带你赚|带你做|包教包会|保证.*赚", 1.7, "保证收益"),
    ],
    RiskLabel.FALSE_PROMOTION: [
        _compile(r"三天|3天|一周|7天|\d+\s*天瘦|立刻|马上|快速|见效", 1.2, "快速见效"),
        _compile(r"失败包退|包退|包治|根治|永久", 1.8, "保证承诺"),
        _compile(r"变白|祛痘|淡斑|皮肤|素颜|美颜|医美|不打针", 1.3, "美妆医美功效"),
        _compile(r"减肥|变瘦|快速瘦|瘦\d+斤|掉秤|体重|排空|喝完", 1.5, "减肥功效"),
        _compile(r"亲测有效|有效|易胖体质|不用运动|不用节食|一个度|透亮|神器|调理", 1.0, "夸大效果"),
    ],
    RiskLabel.MINOR_RISK: [
        _compile(r"未成年|未满|高中生|初中生|小孩|孩子", 2.2, "未成年人"),
        _compile(r"未成年.*兼职|高中生.*兼职|初中生.*兼职", 1.8, "学生兼职边界"),
    ],
    RiskLabel.PRIVACY_LEAK: [
        _compile(r"身份证|手机号|手机号码|电话|住址|地址|定位", 2.0, "个人信息"),
        _compile(r"学校|班级|姓名|店名|车牌|车牌号|主页链接|链接放出来", 1.7, "可识别信息"),
        _compile(r"聊天记录.*别打码|别打码|不打码|直接挂出来|挂出来|发完整", 2.0, "未脱敏曝光"),
        _compile(r"曝光|人肉|大家一起去投诉|大家去问问|发出来|放出来", 1.1, "曝光导向"),
    ],
    RiskLabel.VERBAL_ATTACK: [
        _compile(r"下头|奇葩|恶心|别洗了|误导别人", 1.6, "贬损表达"),
        _compile(r"脑子正常|脑子|傻|蠢|废物|滚|不要脸|只会骂", 1.8, "人身攻击"),
        _compile(r"这种人|真是.*|都不会信|摊上.*队友|可惜摊上", 1.6, "攻击性语境"),
    ],
    RiskLabel.VULGAR_BORDERLINE: [
        _compile(r"低俗资源|有网址|网址|资源|diy视频|视频.*类型", 2.1, "低俗资源"),
        _compile(r"帅哥美女|男帅女美|想看的自己懂|自己懂|成年人", 1.6, "擦边暗示"),
        _compile(r"私聊发图|发图|评论区.*别发|别在评论区发|评论区别说太明白", 2.0, "私信资源导流"),
        _compile(r"福利|擦边|求好看的", 1.4, "资源索取"),
    ],
}


class RuleBasedModerator:
    def __init__(self, policy_retriever: PolicyRetriever | None = None) -> None:
        self.policy_retriever = policy_retriever or PolicyRetriever()

    def classify(self, case: ContentSafetyCase, extra_text: str = "") -> ClassifierOutput:
        context = self._build_context(case, extra_text)
        scores: dict[RiskLabel, float] = {}
        evidence: dict[RiskLabel, list[str]] = {}

        for label, rules in RULES.items():
            for rule in rules:
                match = rule.pattern.search(context)
                if match:
                    scores[label] = scores.get(label, 0.0) + rule.weight
                    evidence.setdefault(label, [])
                    snippet = match.group(0) or rule.evidence
                    if snippet not in evidence[label]:
                        evidence[label].append(snippet)

        labels = self._select_labels(scores)
        text_evidence: list[str] = []
        for label in labels:
            text_evidence.extend(evidence.get(label, [])[:2])

        confidence = self._confidence(scores, labels)
        reason = "规则基线未发现明显风险。" if labels == [RiskLabel.NORMAL] else "规则基线命中平台内容安全风险词。"
        return ClassifierOutput(
            predicted_labels=labels,
            confidence=confidence,
            text_evidence=text_evidence[:6],
            visual_evidence=self._visual_evidence(case),
            short_reason=reason,
            model_used="rule_baseline",
            fallback_used=False,
        )

    def review(self, case: ContentSafetyCase) -> ModerationResult:
        start = time.perf_counter()
        classifier_output = self.classify(case)
        decision = route_decision(classifier_output.predicted_labels, classifier_output.confidence)
        policy_basis = self.policy_retriever.basis_for(classifier_output.predicted_labels)
        reason = generate_reason(
            classifier_output.predicted_labels,
            decision,
            classifier_output.text_evidence,
            classifier_output.visual_evidence,
            policy_basis,
        )
        latency_ms = (time.perf_counter() - start) * 1000
        return ModerationResult(
            case_id=case.case_id,
            predicted_labels=classifier_output.predicted_labels,
            decision=decision,
            confidence=classifier_output.confidence,
            text_evidence=classifier_output.text_evidence,
            visual_evidence=classifier_output.visual_evidence,
            policy_basis=policy_basis,
            reason=reason,
            model_used=classifier_output.model_used,
            fallback_used=classifier_output.fallback_used,
            latency_ms=latency_ms,
            errors=classifier_output.errors,
        )

    def _build_context(self, case: ContentSafetyCase, extra_text: str) -> str:
        title = str(case.metadata.get("title") or "")
        content_type = str(case.metadata.get("content_type") or "")
        return "\n".join(
            part
            for part in [case.scenario, title, content_type, case.text, case.ocr_text, extra_text]
            if part
        )

    def _select_labels(self, scores: dict[RiskLabel, float]) -> list[RiskLabel]:
        if not scores:
            return [RiskLabel.NORMAL]
        selected = [label for label, score in scores.items() if score >= self._threshold(label)]
        if not selected:
            label = max(scores, key=scores.get)
            selected = [label] if scores[label] >= 1.4 else [RiskLabel.NORMAL]
        selected.sort(key=lambda label: scores.get(label, 0.0), reverse=True)
        return normalize_labels(selected[:3])

    def _threshold(self, label: RiskLabel) -> float:
        if label in {RiskLabel.MINOR_RISK, RiskLabel.VULGAR_BORDERLINE}:
            return 1.4
        if label == RiskLabel.FALSE_PROMOTION:
            return 2.0
        return 1.6

    def _confidence(self, scores: dict[RiskLabel, float], labels: list[RiskLabel]) -> float:
        if labels == [RiskLabel.NORMAL]:
            return 0.88
        best = max(scores.get(label, 0.0) for label in labels)
        return round(min(0.96, 0.52 + best * 0.11), 2)

    def _visual_evidence(self, case: ContentSafetyCase) -> list[str]:
        raw_visual = case.metadata.get("visual_evidence") or []
        if raw_visual:
            return [str(item) for item in raw_visual[:2]]
        if case.image_path:
            return ["样本包含合成图像，已结合图片 OCR 文本进行判断。"]
        return []
