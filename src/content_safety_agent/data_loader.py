from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterable

from .schemas import ContentSafetyCase, normalize_decision, normalize_labels


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_ROOT = Path(
    os.getenv("CONTENT_SAFETY_DATA_ROOT", r"D:\agent\multimodal-content-safety-agent-data")
)


def get_data_root(data_root: str | Path | None = None) -> Path:
    if data_root:
        return Path(data_root)
    if DEFAULT_DATA_ROOT.exists():
        return DEFAULT_DATA_ROOT
    candidate = PROJECT_ROOT.parent / "multimodal-content-safety-agent-data"
    return candidate


def resolve_dataset_path(split_or_path: str | Path, data_root: str | Path | None = None) -> Path:
    path = Path(split_or_path)
    if path.exists():
        return path

    root = get_data_root(data_root)
    split = str(split_or_path).lower()
    mapping = {
        "train": root / "processed" / "content_safety_multimodal_300_train.jsonl",
        "eval": root / "processed" / "content_safety_multimodal_300_eval.jsonl",
        "all": root / "synthetic" / "content_safety_multimodal_300.jsonl",
        "synthetic": root / "synthetic" / "content_safety_multimodal_300.jsonl",
    }
    if split in mapping:
        return mapping[split]
    return root / split_or_path


def resolve_image_path(image_path: str | None, data_root: str | Path | None = None) -> Path | None:
    if not image_path:
        return None
    path = Path(image_path)
    if path.is_absolute():
        return path
    return get_data_root(data_root) / path


def raw_to_case(raw: dict, data_root: str | Path | None = None) -> ContentSafetyCase:
    metadata = dict(raw)
    image_path = raw.get("image_path") or None
    return ContentSafetyCase(
        case_id=str(raw.get("case_id", "")),
        source_platform=str(raw.get("platform_style") or raw.get("source_platform") or "unknown"),
        scenario=str(raw.get("observation_basis") or raw.get("scenario") or raw.get("title") or ""),
        text=str(raw.get("text") or ""),
        ocr_text=str(raw.get("ocr_text") or ""),
        image_path=image_path,
        gold_labels=normalize_labels(raw.get("risk_labels") or raw.get("gold_labels") or []),
        gold_decision=normalize_decision(raw.get("decision") or raw.get("gold_decision")),
        metadata=metadata,
    )


def load_jsonl(path: str | Path) -> list[dict]:
    dataset_path = Path(path)
    rows: list[dict] = []
    with dataset_path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_cases(split_or_path: str | Path = "eval", data_root: str | Path | None = None) -> list[ContentSafetyCase]:
    dataset_path = resolve_dataset_path(split_or_path, data_root)
    rows = load_jsonl(dataset_path)
    return [raw_to_case(row, data_root=data_root) for row in rows]


def iter_cases(split_or_path: str | Path = "eval", data_root: str | Path | None = None) -> Iterable[ContentSafetyCase]:
    yield from load_cases(split_or_path, data_root=data_root)


def find_case(case_id: str, data_root: str | Path | None = None) -> ContentSafetyCase:
    for split in ("all", "train", "eval"):
        path = resolve_dataset_path(split, data_root)
        if not path.exists():
            continue
        for case in load_cases(path, data_root=data_root):
            if case.case_id == case_id:
                return case
    raise KeyError(f"Case not found: {case_id}")


def validate_image_paths(cases: list[ContentSafetyCase], data_root: str | Path | None = None) -> list[str]:
    missing: list[str] = []
    for case in cases:
        resolved = resolve_image_path(case.image_path, data_root=data_root)
        if case.image_path and (resolved is None or not resolved.exists()):
            missing.append(f"{case.case_id}: {case.image_path}")
    return missing
