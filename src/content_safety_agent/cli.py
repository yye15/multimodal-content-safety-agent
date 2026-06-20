from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from .data_loader import find_case, get_data_root, load_cases, resolve_dataset_path
from .evaluator import evaluate
from .graph import ContentSafetyWorkflow


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Multimodal content safety moderation agent.")
    parser.add_argument("--data-root", default=None, help="Dataset root. Defaults to CONTENT_SAFETY_DATA_ROOT.")

    subparsers = parser.add_subparsers(dest="command", required=True)

    evaluate_parser = subparsers.add_parser("evaluate", help="Run evaluation on a JSONL dataset.")
    evaluate_parser.add_argument("--mode", choices=["rule", "agent"], default="rule")
    evaluate_parser.add_argument("--input", default="eval", help="Dataset split or JSONL path.")
    evaluate_parser.add_argument("--limit", type=int, default=None)
    evaluate_parser.add_argument("--output-dir", default=None)

    review_parser = subparsers.add_parser("review", help="Review a single case by case_id.")
    review_parser.add_argument("--case-id", required=True)
    review_parser.add_argument("--mode", choices=["rule", "agent"], default="agent")

    list_parser = subparsers.add_parser("list", help="List cases from a dataset split.")
    list_parser.add_argument("--input", default="eval")
    list_parser.add_argument("--limit", type=int, default=10)

    return parser


def main(argv: list[str] | None = None) -> None:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    data_root = get_data_root(args.data_root)

    if args.command == "evaluate":
        summary = evaluate(
            mode=args.mode,
            input_path=args.input,
            data_root=data_root,
            output_dir=args.output_dir,
            limit=args.limit,
        )
        print(json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return

    if args.command == "review":
        case = find_case(args.case_id, data_root=data_root)
        workflow = ContentSafetyWorkflow(data_root=data_root)
        result = workflow.run(case, mode=args.mode)
        print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return

    if args.command == "list":
        dataset_path = resolve_dataset_path(args.input, data_root)
        cases = load_cases(dataset_path, data_root=data_root)[: args.limit]
        rows = [
            {
                "case_id": case.case_id,
                "text": case.text,
                "image_path": case.image_path,
                "gold_labels": [label.value for label in case.gold_labels],
                "gold_decision": case.gold_decision.value if case.gold_decision else None,
            }
            for case in cases
        ]
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    raise ValueError(f"Unknown command: {args.command}")


if __name__ == "__main__":
    main()
