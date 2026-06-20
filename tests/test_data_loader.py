from pathlib import Path

from content_safety_agent.data_loader import load_cases, validate_image_paths


DATA_ROOT = Path(__file__).resolve().parents[2] / "multimodal-content-safety-agent-data"


def test_load_train_and_eval_counts():
    train_cases = load_cases("train", data_root=DATA_ROOT)
    eval_cases = load_cases("eval", data_root=DATA_ROOT)

    assert len(train_cases) == 240
    assert len(eval_cases) == 60
    assert eval_cases[0].case_id == "case_001"


def test_image_paths_exist_for_eval_split():
    eval_cases = load_cases("eval", data_root=DATA_ROOT)

    assert validate_image_paths(eval_cases, data_root=DATA_ROOT) == []
