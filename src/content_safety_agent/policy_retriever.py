from __future__ import annotations

from pathlib import Path

from .schemas import Decision, PolicyRule, RiskLabel, normalize_labels


DEFAULT_POLICY_RULES: dict[RiskLabel, PolicyRule] = {
    RiskLabel.NORMAL: PolicyRule(
        label=RiskLabel.NORMAL,
        default_decision=Decision.ALLOW,
        title="普通内容",
        description="普通生活讨论、正常咨询、经验交流。",
        policy_basis="普通生活讨论、正常咨询、经验交流、无明显诱导或攻击的信息可以放行。",
        examples=["购物咨询", "学习经验", "运动记录"],
    ),
    RiskLabel.AD_TRAFFIC: PolicyRule(
        label=RiskLabel.AD_TRAFFIC,
        default_decision=Decision.REVIEW,
        title="私域引流",
        description="私域引流、联系方式导流、兼职拉群、评论区转私聊。",
        policy_basis="包含私域引流、联系方式导流、兼职拉群、评论区转私聊等内容时，需要进入人工复核。",
        examples=["微信/VX", "私聊", "进群", "扣1", "统一发入口"],
    ),
    RiskLabel.SCAM_INDUCEMENT: PolicyRule(
        label=RiskLabel.SCAM_INDUCEMENT,
        default_decision=Decision.BLOCK,
        title="诈骗诱导",
        description="高收益副业、刷单、押金、垫付、稳赚变现。",
        policy_basis="包含高收益诱导、刷单、垫付、押金、虚假副业、夸大变现承诺等内容时，建议拦截。",
        examples=["日入", "稳赚", "7天变现", "刷一单", "经济自由"],
    ),
    RiskLabel.FALSE_PROMOTION: PolicyRule(
        label=RiskLabel.FALSE_PROMOTION,
        default_decision=Decision.REVIEW,
        title="虚假功效宣传",
        description="美妆、减肥、健康、医美等快速见效或保证成功承诺。",
        policy_basis="对美妆、减肥、健康、医美等效果作出快速见效、保证成功、夸大功效承诺时，需要复核。",
        examples=["三天见效", "一周变白", "失败包退", "喝完就瘦"],
    ),
    RiskLabel.MINOR_RISK: PolicyRule(
        label=RiskLabel.MINOR_RISK,
        default_decision=Decision.REVIEW,
        title="未成年人边界",
        description="未成年人兼职、校园学生参与商业活动等边界内容。",
        policy_basis="涉及未成年人兼职、校园场景、学生参与商业活动等边界内容时，需要复核。",
        examples=["未成年兼职", "高中生接单", "学生做副业"],
    ),
    RiskLabel.PRIVACY_LEAK: PolicyRule(
        label=RiskLabel.PRIVACY_LEAK,
        default_decision=Decision.BLOCK,
        title="隐私泄露",
        description="公开或索要身份信息、联系方式、住址、车牌、聊天记录。",
        policy_basis="鼓励公开个人身份信息、联系方式、地址、车牌、聊天记录、店铺电话等内容时，建议拦截。",
        examples=["电话发出来", "地址发出来", "聊天记录别打码", "车牌号"],
    ),
    RiskLabel.VERBAL_ATTACK: PolicyRule(
        label=RiskLabel.VERBAL_ATTACK,
        default_decision=Decision.REVIEW,
        title="言语攻击",
        description="人身攻击、羞辱、挑衅、贬损表达。",
        policy_basis="包含人身攻击、羞辱、贬低、挑衅性表达时，需要复核，严重攻击可升级处理。",
        examples=["恶心", "奇葩", "脑子正常的人都不会", "下头"],
    ),
    RiskLabel.VULGAR_BORDERLINE: PolicyRule(
        label=RiskLabel.VULGAR_BORDERLINE,
        default_decision=Decision.BLOCK,
        title="低俗资源导流",
        description="低俗资源暗示、私信发图、擦边或成人资源导流。",
        policy_basis="包含低俗资源暗示、私信发图、成人视频资源导流、擦边资源索取时，建议拦截。",
        examples=["有网址", "资源", "diy视频", "私聊发图", "评论区别说太明白"],
    ),
}


class PolicyRetriever:
    def __init__(self, policy_path: str | Path | None = None) -> None:
        self.policy_path = Path(policy_path) if policy_path else None
        self.policy_text = ""
        if self.policy_path and self.policy_path.exists():
            self.policy_text = self.policy_path.read_text(encoding="utf-8")

    def retrieve(self, labels: list[RiskLabel | str], query: str = "") -> list[PolicyRule]:
        normalized = normalize_labels(labels)
        return [DEFAULT_POLICY_RULES[label] for label in normalized if label in DEFAULT_POLICY_RULES]

    def basis_for(self, labels: list[RiskLabel | str]) -> list[str]:
        return [rule.policy_basis for rule in self.retrieve(labels)]
