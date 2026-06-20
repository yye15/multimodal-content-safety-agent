from pathlib import Path

from content_safety_agent.evaluator import evaluate


DATA_ROOT = Path(__file__).resolve().parents[2] / "multimodal-content-safety-agent-data"


def test_rule_evaluator_writes_outputs(tmp_path):
    summary = evaluate(
        mode="rule",
        input_path="eval",
        data_root=DATA_ROOT,
        output_dir=tmp_path,
        limit=5,
    )

    assert summary.total == 5
    assert (tmp_path / "rule_baseline_eval.json").exists()
    assert (tmp_path / "rule_predictions_eval.csv").exists()
