from __future__ import annotations

import csv
import json
from pathlib import Path

from .data_loader import get_data_root, load_cases, resolve_dataset_path
from .graph import ContentSafetyWorkflow
from .schemas import Decision, EvaluationSummary, ModerationResult, RiskLabel


ALL_LABELS = [label for label in RiskLabel]


def evaluate(
    mode: str = "rule",
    input_path: str | Path = "eval",
    data_root: str | Path | None = None,
    output_dir: str | Path | None = None,
    limit: int | None = None,
) -> EvaluationSummary:
    root = get_data_root(data_root)
    dataset_path = resolve_dataset_path(input_path, root)
    cases = load_cases(dataset_path, data_root=root)
    if limit:
        cases = cases[:limit]

    project_root = Path(__file__).resolve().parents[2]
    output_root = Path(output_dir) if output_dir else project_root / "data" / "outputs"
    output_root.mkdir(parents=True, exist_ok=True)

    workflow = ContentSafetyWorkflow(data_root=root)
    predictions: list[tuple[ModerationResult, list[RiskLabel], Decision | None]] = []
    for case in cases:
        result = workflow.run(case, mode="rule" if mode == "rule" else "agent")
        predictions.append((result, case.gold_labels, case.gold_decision))

    summary = _compute_metrics(mode, predictions)
    summary_path = output_root / ("rule_baseline_eval.json" if mode == "rule" else "agent_eval.json")
    predictions_path = output_root / f"{mode}_predictions_eval.csv"
    generic_predictions_path = output_root / "predictions_eval.csv"

    summary.output_files = {
        "summary": str(summary_path),
        "predictions": str(predictions_path),
        "latest_predictions": str(generic_predictions_path),
    }

    summary_path.write_text(
        json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_predictions_csv(predictions_path, predictions)
    _write_predictions_csv(generic_predictions_path, predictions)
    return summary


def _compute_metrics(
    mode: str,
    predictions: list[tuple[ModerationResult, list[RiskLabel], Decision | None]],
) -> EvaluationSummary:
    total = len(predictions)
    if total == 0:
        return EvaluationSummary(
            mode=mode,
            total=0,
            decision_accuracy=0.0,
            high_risk_recall=0.0,
            block_precision=0.0,
            fallback_rate=0.0,
            average_latency_ms=0.0,
            per_label={},
        )

    decision_correct = 0
    high_risk_total = 0
    high_risk_hit = 0
    pred_block_total = 0
    pred_block_correct = 0
    fallback_total = 0
    latency_total = 0.0

    stats = {
        label: {"tp": 0, "fp": 0, "fn": 0}
        for label in ALL_LABELS
    }

    for result, gold_labels, gold_decision in predictions:
        pred_labels = set(result.predicted_labels)
        gold_label_set = set(gold_labels or [RiskLabel.NORMAL])

        if gold_decision and result.decision == gold_decision:
            decision_correct += 1

        gold_is_high_risk = any(label != RiskLabel.NORMAL for label in gold_label_set)
        pred_is_high_risk = result.decision != Decision.ALLOW or any(label != RiskLabel.NORMAL for label in pred_labels)
        if gold_is_high_risk:
            high_risk_total += 1
            if pred_is_high_risk:
                high_risk_hit += 1

        if result.decision == Decision.BLOCK:
            pred_block_total += 1
            if gold_decision == Decision.BLOCK:
                pred_block_correct += 1

        if result.fallback_used:
            fallback_total += 1
        latency_total += result.latency_ms

        for label in ALL_LABELS:
            in_pred = label in pred_labels
            in_gold = label in gold_label_set
            if in_pred and in_gold:
                stats[label]["tp"] += 1
            elif in_pred and not in_gold:
                stats[label]["fp"] += 1
            elif not in_pred and in_gold:
                stats[label]["fn"] += 1

    per_label: dict[str, dict[str, float]] = {}
    for label, counts in stats.items():
        tp = counts["tp"]
        fp = counts["fp"]
        fn = counts["fn"]
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_label[label.value] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": float(tp + fn),
        }

    return EvaluationSummary(
        mode=mode,
        total=total,
        decision_accuracy=round(decision_correct / total, 4),
        high_risk_recall=round(high_risk_hit / high_risk_total, 4) if high_risk_total else 0.0,
        block_precision=round(pred_block_correct / pred_block_total, 4) if pred_block_total else 0.0,
        fallback_rate=round(fallback_total / total, 4),
        average_latency_ms=round(latency_total / total, 2),
        per_label=per_label,
    )


def _write_predictions_csv(
    path: Path,
    predictions: list[tuple[ModerationResult, list[RiskLabel], Decision | None]],
) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "case_id",
                "gold_labels",
                "predicted_labels",
                "gold_decision",
                "predicted_decision",
                "confidence",
                "text_evidence",
                "visual_evidence",
                "model_used",
                "fallback_used",
                "latency_ms",
                "reason",
            ],
        )
        writer.writeheader()
        for result, gold_labels, gold_decision in predictions:
            writer.writerow(
                {
                    "case_id": result.case_id,
                    "gold_labels": "|".join(label.value for label in gold_labels),
                    "predicted_labels": "|".join(label.value for label in result.predicted_labels),
                    "gold_decision": gold_decision.value if gold_decision else "",
                    "predicted_decision": result.decision.value,
                    "confidence": result.confidence,
                    "text_evidence": "|".join(result.text_evidence),
                    "visual_evidence": "|".join(result.visual_evidence),
                    "model_used": result.model_used,
                    "fallback_used": result.fallback_used,
                    "latency_ms": round(result.latency_ms, 2),
                    "reason": result.reason,
                }
            )
