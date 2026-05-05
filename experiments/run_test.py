"""Run held-out test evaluation for all methods."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.role_prompts import select_roles
from agents.role_runner import RoleRunner
from common.config import configured_path, load_config
from common.io import append_jsonl, ensure_dir, read_jsonl, write_csv, write_jsonl
from common.logging import log_event, setup_logging
from common.types import RoleOutput, validate_unified_sample
from evaluation.metrics import evaluate_answer
from roundtable.methods import MethodRunner
from roundtable.reliability import load_reliability_table


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run test-time role outputs, aggregation methods, and evaluation.")
    parser.add_argument("--config", default="configs/experiment_standard.yaml", help="Path to YAML config.")
    parser.add_argument("--dry-run", action="store_true", help="Use mock LLM mode for smoke tests.")
    parser.add_argument("--limit", type=int, default=None, help="Limit test samples for smoke tests.")
    parser.add_argument("--samples", default=None, help="Optional test JSONL path.")
    parser.add_argument("--reliability-table", default=None, help="Optional reliability_table.csv path.")
    parser.add_argument("--no-reuse-role-outputs", action="store_true", help="Do not reuse existing test role output JSONL rows.")
    parser.add_argument("--max-new-samples", type=int, default=None, help="Process at most this many new test samples, then rebuild summaries and exit.")
    return parser


def load_existing_role_outputs(path: Path) -> dict[tuple[str, str], RoleOutput]:
    if not path.exists():
        return {}
    rows = read_jsonl(path)
    existing: dict[tuple[str, str], RoleOutput] = {}
    for row in rows:
        metadata = row.get("metadata", {}) if isinstance(row.get("metadata"), dict) else {}
        sample_id = metadata.get("sample_id")
        role = row.get("role")
        if sample_id and role:
            existing[(str(sample_id), str(role))] = row  # type: ignore[assignment]
    return existing


def summarize_scores(rows: list[Mapping[str, Any]], group_fields: list[str]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, ...], list[float]] = defaultdict(list)
    for row in rows:
        key = tuple(row[field] for field in group_fields)
        grouped[key].append(float(row["score"]))

    summary = []
    for key, scores in sorted(grouped.items()):
        item = {field: value for field, value in zip(group_fields, key)}
        item["mean_score"] = sum(scores) / len(scores) if scores else 0.0
        item["n"] = len(scores)
        summary.append(item)
    return summary


def run_one_sample(
    config: dict[str, Any],
    dry_run: bool,
    raw_sample: Mapping[str, Any],
    reliability_path: str,
    existing_outputs_for_sample: dict[str, RoleOutput],
    existing_methods: set[str],
    methods: list[str],
) -> tuple[list[RoleOutput], list[dict[str, Any]]]:
    sample = validate_unified_sample(raw_sample)
    reliability_table = load_reliability_table(reliability_path)
    role_runner = RoleRunner(config, mock_mode=dry_run)
    method_runner = MethodRunner(config, mock_mode=dry_run)
    role_outputs: dict[str, RoleOutput] = {}
    new_role_outputs: list[RoleOutput] = []
    for role in select_roles(sample["task_category"], config):
        output = existing_outputs_for_sample.get(role)
        if output is None:
            output = role_runner.run_role(role, sample)
            new_role_outputs.append(output)
        role_outputs[role] = output

    prediction_rows: list[dict[str, Any]] = []
    for method in methods:
        if method in existing_methods:
            continue
        try:
            prediction = method_runner.run(method, sample, role_outputs, reliability_table)
            evaluation = evaluate_answer(prediction["final_answer"], sample)
            row = {
                "sample_id": sample["id"],
                "dataset": sample["dataset"],
                "task_category": sample["task_category"],
                "method": method,
                "final_answer": prediction["final_answer"],
                "gold_answer": sample["gold_answer"],
                "score": evaluation["score"],
                "metric": evaluation["metric"],
                "details": evaluation["details"],
                "prediction": prediction,
            }
        except Exception as exc:  # noqa: BLE001 - method-level failure is recorded and evaluation continues.
            row = {
                "sample_id": sample["id"],
                "dataset": sample["dataset"],
                "task_category": sample["task_category"],
                "method": method,
                "final_answer": "",
                "gold_answer": sample["gold_answer"],
                "score": 0.0,
                "metric": "method_failure",
                "details": {"error": str(exc)},
                "prediction": {
                    "method": method,
                    "final_answer": "",
                    "aggregation_summary": "",
                    "used_roles": [],
                    "risk_flags": [f"method_failure:{exc}"],
                },
            }
        prediction_rows.append(row)
    return new_role_outputs, prediction_rows


def main() -> int:
    args = build_parser().parse_args()
    logger = setup_logging()
    config = load_config(args.config)
    methods = list(config.get("methods", []))
    if not methods:
        print("No methods configured.", file=sys.stderr)
        return 2

    samples_dir = configured_path(config, "samples_dir", "artifacts/samples")
    role_outputs_dir = ensure_dir(configured_path(config, "role_outputs_dir", "artifacts/role_outputs"))
    predictions_dir = ensure_dir(configured_path(config, "predictions_dir", "artifacts/predictions"))
    reports_dir = ensure_dir(configured_path(config, "reports_dir", "artifacts/reports"))
    reliability_dir = configured_path(config, "reliability_dir", "artifacts/reliability")

    sample_path = Path(args.samples) if args.samples else samples_dir / "all_test.jsonl"
    reliability_path = Path(args.reliability_table) if args.reliability_table else reliability_dir / "reliability_table.csv"
    if not sample_path.exists():
        print(f"Test samples not found: {sample_path}. Run run_prepare_data.py first.", file=sys.stderr)
        return 2
    if not reliability_path.exists():
        print(f"Reliability table not found: {reliability_path}. Run run_calibration.py first.", file=sys.stderr)
        return 2

    samples = read_jsonl(sample_path)
    if args.limit is not None:
        samples = samples[: max(0, args.limit)]
    if not samples:
        print(f"No test samples found in {sample_path}", file=sys.stderr)
        return 2

    role_output_path = role_outputs_dir / "test_role_outputs.jsonl"
    existing = {} if args.no_reuse_role_outputs else load_existing_role_outputs(role_output_path)
    detailed_path = reports_dir / "test_scores_detailed.jsonl"
    detailed_scores: list[dict[str, Any]] = [] if args.no_reuse_role_outputs or not detailed_path.exists() else read_jsonl(detailed_path)
    existing_prediction_methods: dict[str, set[str]] = defaultdict(set)
    for row in detailed_scores:
        existing_prediction_methods[str(row.get("sample_id"))].add(str(row.get("method")))
    if args.no_reuse_role_outputs:
        write_jsonl(role_output_path, [])
        write_jsonl(detailed_path, [])
        for method in methods:
            write_jsonl(predictions_dir / f"test_predictions_{method}.jsonl", [])

    pending_samples = []
    for raw_sample in samples:
        sample = validate_unified_sample(raw_sample)
        if all(method in existing_prediction_methods.get(sample["id"], set()) for method in methods):
            continue
        pending_samples.append(sample)
    if args.max_new_samples is not None:
        pending_samples = pending_samples[: max(0, args.max_new_samples)]

    new_role_output_count = 0
    new_prediction_count = 0
    max_workers = int(config.get("execution", {}).get("max_workers", 1))
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {}
        for sample in pending_samples:
            existing_for_sample = {
                role: output for (sample_id, role), output in existing.items() if sample_id == sample["id"]
            }
            future = executor.submit(
                run_one_sample,
                config,
                args.dry_run,
                sample,
                str(reliability_path),
                existing_for_sample,
                existing_prediction_methods.get(sample["id"], set()),
                methods,
            )
            future_map[future] = sample
        for future in as_completed(future_map):
            sample = future_map[future]
            try:
                new_role_outputs, prediction_rows = future.result()
            except Exception as exc:  # noqa: BLE001 - sample-level failure is surfaced and evaluation continues.
                log_event(logger, "error", "sample_failed", sample_id=sample.get("id"), error=str(exc))
                continue
            for output in new_role_outputs:
                append_jsonl(role_output_path, output)
                existing[(sample["id"], output["role"])] = output
                new_role_output_count += 1
            for row in prediction_rows:
                append_jsonl(predictions_dir / f"test_predictions_{row['method']}.jsonl", row)
                append_jsonl(detailed_path, row)
                detailed_scores.append(row)
                new_prediction_count += 1
            if new_prediction_count and new_prediction_count % 200 == 0:
                log_event(logger, "info", "test_progress", new_predictions=new_prediction_count, total_scores=len(detailed_scores))

    dataset_summary = summarize_scores(detailed_scores, ["method", "dataset"])
    category_summary = summarize_scores(detailed_scores, ["method", "task_category"])
    write_csv(reports_dir / "test_scores_by_method_dataset.csv", dataset_summary, ["method", "dataset", "mean_score", "n"])
    write_csv(reports_dir / "test_scores_by_method_category.csv", category_summary, ["method", "task_category", "mean_score", "n"])

    log_event(
        logger,
        "info",
        "test_completed",
        samples=len(samples),
        new_role_outputs=new_role_output_count,
        predictions=len(detailed_scores),
        new_predictions=new_prediction_count,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
