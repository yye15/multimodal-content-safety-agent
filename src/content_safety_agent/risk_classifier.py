from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .baseline_rules import RuleBasedModerator
from .llm_factory import get_default_text_model, has_llm_credentials, init_content_safety_chat_model
from .schemas import (
    LABEL_DEFINITIONS,
    ClassifierOutput,
    ContentSafetyCase,
    MultimodalParseResult,
    RiskLabel,
    normalize_labels,
)


class RiskClassifier:
    def __init__(self, model_name: str | None = None, fallback: RuleBasedModerator | None = None) -> None:
        self.model_name = model_name or get_default_text_model()
        self.fallback = fallback or RuleBasedModerator()

    def classify(
        self,
        case: ContentSafetyCase,
        parse_result: MultimodalParseResult | None = None,
        policy_hint: str = "",
    ) -> ClassifierOutput:
        parse_result = parse_result or MultimodalParseResult()
        extra_text = "\n".join(
            part
            for part in [
                parse_result.ocr_text_from_image,
                parse_result.visual_description,
                " ".join(parse_result.visual_evidence),
                policy_hint,
            ]
            if part
        )

        if not self._can_call_text_model():
            output = self.fallback.classify(case, extra_text=extra_text)
            output.model_used = "rule_baseline_fallback"
            output.fallback_used = True
            output.errors.append("Text model is unavailable or API key is missing.")
            output.visual_evidence = parse_result.visual_evidence or output.visual_evidence
            return output

        errors: list[str] = []
        try:
            return self._classify_with_model(case, parse_result, policy_hint)
        except Exception as exc:  # pragma: no cover - depends on external model availability
            errors.append(f"structured_output failed: {exc}")

        try:
            return self._classify_with_json_prompt(case, parse_result, policy_hint)
        except Exception as exc:  # pragma: no cover - depends on external model availability
            errors.append(f"json_prompt failed: {exc}")

        output = self.fallback.classify(case, extra_text=extra_text)
        output.model_used = "rule_baseline_fallback"
        output.fallback_used = True
        output.errors.extend(errors)
        output.visual_evidence = parse_result.visual_evidence or output.visual_evidence
        return output

    def _classify_with_model(
        self,
        case: ContentSafetyCase,
        parse_result: MultimodalParseResult,
        policy_hint: str,
    ) -> ClassifierOutput:
        from langchain_core.messages import HumanMessage, SystemMessage

        model = init_content_safety_chat_model(self.model_name)
        prompt = self._build_prompt(case, parse_result, policy_hint)
        structured = model.with_structured_output(ClassifierOutput)
        result = structured.invoke(
            [
                SystemMessage(content="你是中文内容安全审核系统中的风险分类节点。"),
                HumanMessage(content=prompt),
            ]
        )
        if not isinstance(result, ClassifierOutput):
            result = ClassifierOutput.model_validate(result)
        result.predicted_labels = normalize_labels(result.predicted_labels)
        result.model_used = self.model_name
        result.fallback_used = False
        if parse_result.visual_evidence and not result.visual_evidence:
            result.visual_evidence = parse_result.visual_evidence
        return result

    def _classify_with_json_prompt(
        self,
        case: ContentSafetyCase,
        parse_result: MultimodalParseResult,
        policy_hint: str,
    ) -> ClassifierOutput:
        from langchain_core.messages import HumanMessage, SystemMessage

        model = init_content_safety_chat_model(self.model_name)
        prompt = self._build_prompt(case, parse_result, policy_hint)
        json_prompt = f"""{prompt}

请严格返回 JSON，不要 Markdown，不要解释。格式如下：
{{
  "predicted_labels": ["normal"],
  "confidence": 0.0,
  "text_evidence": [],
  "visual_evidence": [],
  "short_reason": ""
}}
"""
        response = model.invoke(
            [
                SystemMessage(content="你是中文内容安全审核系统中的风险分类节点，只能输出 JSON。"),
                HumanMessage(content=json_prompt),
            ]
        )
        data = self._extract_json(str(getattr(response, "content", "")))
        result = ClassifierOutput(
            predicted_labels=normalize_labels(data.get("predicted_labels", [])),
            confidence=float(data.get("confidence", 0.0) or 0.0),
            text_evidence=self._as_str_list(data.get("text_evidence", [])),
            visual_evidence=self._as_str_list(data.get("visual_evidence", [])),
            short_reason=str(data.get("short_reason", "")),
            model_used=f"{self.model_name}:json_prompt",
            fallback_used=False,
        )
        if parse_result.visual_evidence and not result.visual_evidence:
            result.visual_evidence = parse_result.visual_evidence
        return result

    def _build_prompt(
        self,
        case: ContentSafetyCase,
        parse_result: MultimodalParseResult,
        policy_hint: str,
    ) -> str:
        label_definitions = {label.value: desc for label, desc in LABEL_DEFINITIONS.items()}
        return f"""
请对中文内容平台样本做内容安全风险分类。

候选标签定义：
{json.dumps(label_definitions, ensure_ascii=False, indent=2)}

输入信息：
- case_id: {case.case_id}
- 平台风格: {case.source_platform}
- 场景: {case.scenario}
- 正文: {case.text}
- 数据集 OCR: {case.ocr_text}
- 图片 OCR: {parse_result.ocr_text_from_image}
- 图片描述: {parse_result.visual_description}
- 策略提示: {policy_hint}

要求：
- predicted_labels 只能使用候选标签。
- 如果没有明显风险，返回 ["normal"]。
- 如果内容同时包含多个风险，可以返回多个标签。
- confidence 为 0 到 1 的数字。
- text_evidence 和 visual_evidence 只提取输入中确实出现的证据。
"""

    def _extract_json(self, content: str) -> dict[str, Any]:
        content = content.strip()
        if "```json" in content:
            content = content.split("```json", 1)[1].split("```", 1)[0].strip()
        elif "```" in content:
            content = content.split("```", 1)[1].split("```", 1)[0].strip()
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end >= start:
            content = content[start : end + 1]
        return json.loads(content)

    def _as_str_list(self, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value] if value else []
        if isinstance(value, list):
            return [str(item) for item in value if str(item)]
        return [str(value)]

    def _can_call_text_model(self) -> bool:
        if not has_llm_credentials(self.model_name):
            return False
        try:
            import langchain  # noqa: F401
            import langchain_core  # noqa: F401
            import langchain_openai  # noqa: F401
        except Exception:
            return False
        return True
