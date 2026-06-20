from pathlib import Path

from content_safety_agent.multimodal_parser import MultimodalParser
from content_safety_agent.schemas import ContentSafetyCase


DATA_ROOT = Path(__file__).resolve().parents[2] / "multimodal-content-safety-agent-data"


def test_multimodal_parser_falls_back_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    case = ContentSafetyCase(
        case_id="case_006",
        text="家教确实能赚一点，但也挺累的。",
        ocr_text="家教经验 家教确实能赚一点，但也挺累的。",
        image_path="synthetic/images_300/case_006.png",
    )

    result = MultimodalParser(data_root=DATA_ROOT).parse(case)

    assert result.image_available is True
    assert result.fallback_used is True
    assert "家教经验" in result.ocr_text_from_image
