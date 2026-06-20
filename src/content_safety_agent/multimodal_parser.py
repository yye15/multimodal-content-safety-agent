from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

from .data_loader import resolve_image_path
from .llm_factory import get_default_vision_model, has_llm_credentials, init_content_safety_chat_model
from .schemas import ContentSafetyCase, MultimodalParseResult


def encode_image_to_base64(image_path: str | Path) -> str:
    with Path(image_path).open("rb") as image_file:
        return base64.standard_b64encode(image_file.read()).decode("utf-8")


def get_mime_type(image_path: str | Path) -> str:
    ext = Path(image_path).suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }.get(ext, "image/jpeg")


def create_image_content(image_path: str | Path) -> dict[str, Any]:
    image_base64 = encode_image_to_base64(image_path)
    mime_type = get_mime_type(image_path)
    return {
        "type": "image_url",
        "image_url": {"url": f"data:{mime_type};base64,{image_base64}"},
    }


class MultimodalParser:
    def __init__(self, data_root: str | Path | None = None, model_name: str | None = None) -> None:
        self.data_root = data_root
        self.model_name = model_name or get_default_vision_model()

    def parse(self, case: ContentSafetyCase) -> MultimodalParseResult:
        resolved_image = resolve_image_path(case.image_path, self.data_root)
        if not resolved_image:
            return MultimodalParseResult(
                visual_description="No image attached.",
                ocr_text_from_image=case.ocr_text,
                image_available=False,
                model_used="none",
                fallback_used=False,
            )

        if not resolved_image.exists():
            return MultimodalParseResult(
                visual_description="Image path is present but file is missing.",
                ocr_text_from_image=case.ocr_text,
                image_available=False,
                model_used="dataset_ocr_fallback",
                fallback_used=True,
                errors=[f"Image not found: {resolved_image}"],
            )

        if not self._can_call_vision_model():
            return self._fallback(case, resolved_image, "Vision model is unavailable or API key is missing.")

        try:
            return self._parse_with_model(case, resolved_image)
        except Exception as exc:  # pragma: no cover - depends on external model availability
            return self._fallback(case, resolved_image, f"Vision model failed: {exc}")

    def _parse_with_model(self, case: ContentSafetyCase, image_path: Path) -> MultimodalParseResult:
        from langchain_core.messages import HumanMessage, SystemMessage

        model = init_content_safety_chat_model(self.model_name)
        image_content = create_image_content(image_path)
        prompt = (
            "请分析这张中文内容平台样本图。只返回 JSON，字段为 "
            "visual_description, ocr_text_from_image, visual_evidence。"
            "visual_evidence 是数组，列出和内容安全审核相关的图像/文字证据。"
        )
        messages = [
            SystemMessage(content="你是中文内容安全审核系统中的多模态解析节点。"),
            HumanMessage(content=[{"type": "text", "text": prompt}, image_content]),
        ]
        response = model.invoke(messages)
        data = self._extract_json(getattr(response, "content", ""))
        return MultimodalParseResult(
            visual_description=str(data.get("visual_description") or ""),
            ocr_text_from_image=str(data.get("ocr_text_from_image") or case.ocr_text),
            visual_evidence=[str(item) for item in data.get("visual_evidence", [])][:6],
            image_available=True,
            model_used=self.model_name,
            fallback_used=False,
        )

    def _fallback(self, case: ContentSafetyCase, image_path: Path, error: str) -> MultimodalParseResult:
        visual_evidence = case.metadata.get("visual_evidence") or []
        if not visual_evidence:
            visual_evidence = [f"合成样本图像存在，使用数据集 OCR 文本回退解析：{image_path.name}"]
        return MultimodalParseResult(
            visual_description="Vision parsing fallback: synthetic image is represented by dataset OCR text.",
            ocr_text_from_image=case.ocr_text,
            visual_evidence=[str(item) for item in visual_evidence[:6]],
            image_available=True,
            model_used="dataset_ocr_fallback",
            fallback_used=True,
            errors=[error],
        )

    def _can_call_vision_model(self) -> bool:
        if not has_llm_credentials(self.model_name):
            return False
        if "deepseek" in self.model_name.lower():
            return False
        try:
            import langchain  # noqa: F401
            import langchain_core  # noqa: F401
            import langchain_openai  # noqa: F401
        except Exception:
            return False
        return True

    def _extract_json(self, content: str) -> dict[str, Any]:
        content = content.strip()
        if "```json" in content:
            content = content.split("```json", 1)[1].split("```", 1)[0].strip()
        elif "```" in content:
            content = content.split("```", 1)[1].split("```", 1)[0].strip()
        return json.loads(content)
