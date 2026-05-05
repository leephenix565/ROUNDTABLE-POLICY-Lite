"""Generate final markdown report and summary tables."""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.config import configured_path, load_config
from common.io import ensure_dir, read_json, read_jsonl, write_csv
from evaluation.classification_eval import classification_metrics, fiqa_score_to_label


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate Finance ROUNDTABLE POLICY Lite report artifacts.")
    parser.add_argument("--config", default="configs/experiment_standard.yaml", help="Path to YAML config.")
    parser.add_argument("--scores", default=None, help="Optional detailed test scores JSONL path.")
    return parser


def read_csv_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def mean(values: Iterable[float]) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def markdown_table(rows: list[Mapping[str, Any]], columns: list[str]) -> str:
    if not rows:
        return "_No rows available._"
    header = "| " + " | ".join(columns) + " |"
    sep = "| " + " | ".join("---" for _ in columns) + " |"
    body = []
    for row in rows:
        body.append("| " + " | ".join(str(row.get(column, "")) for column in columns) + " |")
    return "\n".join([header, sep, *body])


def grouped_mean(rows: list[Mapping[str, Any]], fields: list[str]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, ...], list[float]] = defaultdict(list)
    for row in rows:
        grouped[tuple(row[field] for field in fields)].append(float(row["score"]))
    output = []
    for key, scores in sorted(grouped.items()):
        item = {field: value for field, value in zip(fields, key)}
        item["mean_score"] = round(mean(scores), 4)
        item["n"] = len(scores)
        output.append(item)
    return output


def classification_summary(rows: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["task_category"] in {"sentiment_cls", "aspect_sentiment_cls"}:
            grouped[(str(row["method"]), str(row["dataset"]))].append(row)

    output = []
    for (method, dataset), group in sorted(grouped.items()):
        predictions = [row["final_answer"] for row in group]
        if group and group[0]["task_category"] == "aspect_sentiment_cls":
            golds = []
            for row in group:
                gold = row["gold_answer"]
                try:
                    golds.append(fiqa_score_to_label(gold))
                except (TypeError, ValueError):
                    golds.append(str(gold))
        else:
            golds = [row["gold_answer"] for row in group]
        metrics = classification_metrics(predictions, golds)
        output.append(
            {
                "method": method,
                "dataset": dataset,
                "accuracy": round(metrics["accuracy"], 4),
                "macro_f1": round(metrics["macro_f1"], 4),
                "n": metrics["n"],
            }
        )
    return output


def bootstrap_ci(values: list[float], *, samples: int = 500, seed: int = 42) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    if len(values) == 1:
        return values[0], values[0]
    rng = random.Random(seed)
    means = []
    for _ in range(samples):
        draw = [rng.choice(values) for _ in values]
        means.append(mean(draw))
    means.sort()
    lower = means[int(0.025 * (len(means) - 1))]
    upper = means[int(0.975 * (len(means) - 1))]
    return lower, upper


def win_loss_summary(rows: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    by_dataset_method_sample: dict[tuple[str, str, str], float] = {}
    for row in rows:
        by_dataset_method_sample[(str(row["dataset"]), str(row["method"]), str(row["sample_id"]))] = float(row["score"])

    datasets = sorted({str(row["dataset"]) for row in rows})
    methods = sorted({str(row["method"]) for row in rows if row["method"] != "roundtable_lite"})
    output = []
    for dataset in datasets:
        sample_ids = sorted({str(row["sample_id"]) for row in rows if row["dataset"] == dataset})
        for method in methods:
            diffs = []
            wins = ties = losses = 0
            for sample_id in sample_ids:
                rt = by_dataset_method_sample.get((dataset, "roundtable_lite", sample_id))
                other = by_dataset_method_sample.get((dataset, method, sample_id))
                if rt is None or other is None:
                    continue
                diff = rt - other
                diffs.append(diff)
                if diff > 0:
                    wins += 1
                elif diff < 0:
                    losses += 1
                else:
                    ties += 1
            low, high = bootstrap_ci(diffs)
            output.append(
                {
                    "dataset": dataset,
                    "comparison": f"roundtable_lite vs {method}",
                    "mean_diff": round(mean(diffs), 4),
                    "ci_low": round(low, 4),
                    "ci_high": round(high, 4),
                    "wins": wins,
                    "ties": ties,
                    "losses": losses,
                    "n": len(diffs),
                }
            )
    return output


def collect_cost_rows(config: dict[str, Any]) -> list[dict[str, Any]]:
    role_outputs_dir = configured_path(config, "role_outputs_dir", "artifacts/role_outputs")
    predictions_dir = configured_path(config, "predictions_dir", "artifacts/predictions")
    grouped: dict[tuple[str, str, str, str], dict[str, Any]] = {}

    def add_usage(phase: str, dataset: str, method: str, role: str, usage: Mapping[str, Any]) -> None:
        key = (phase, dataset, method, role)
        row = grouped.setdefault(
            key,
            {
                "phase": phase,
                "dataset": dataset,
                "method": method,
                "role": role,
                "n_calls": 0,
                "cache_hits": 0,
                "cache_misses": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            },
        )
        row["n_calls"] += 1
        if usage.get("cached"):
            row["cache_hits"] += 1
        else:
            row["cache_misses"] += 1
        row["input_tokens"] += int(usage.get("input_tokens", 0) or 0)
        row["output_tokens"] += int(usage.get("output_tokens", 0) or 0)
        row["estimated_cost_usd"] += float(usage.get("estimated_cost_usd", 0.0) or 0.0)

    for path in [role_outputs_dir / "calibration_role_outputs.jsonl", role_outputs_dir / "test_role_outputs.jsonl"]:
        if not path.exists():
            continue
        for row in read_jsonl(path):
            metadata = row.get("metadata", {}) if isinstance(row.get("metadata"), dict) else {}
            usage = metadata.get("llm_usage", {}) if isinstance(metadata.get("llm_usage"), dict) else {}
            phase = "calibration_roles" if "calibration" in path.name else "test_roles"
            add_usage(phase, str(metadata.get("dataset", "")), "", str(row.get("role", "")), usage)

    for path in predictions_dir.glob("test_predictions_*.jsonl"):
        method = path.stem.replace("test_predictions_", "")
        for row in read_jsonl(path):
            prediction = row.get("prediction", {}) if isinstance(row.get("prediction"), dict) else {}
            metadata = prediction.get("metadata", {}) if isinstance(prediction.get("metadata"), dict) else {}
            usage = metadata.get("llm_usage", {}) if isinstance(metadata.get("llm_usage"), dict) else {}
            if usage:
                add_usage("test_aggregators", str(row.get("dataset", "")), method, "", usage)
    return sorted(grouped.values(), key=lambda row: (row["phase"], row["dataset"], row["method"], row["role"]))


def failure_summary(config: dict[str, Any], scores: list[Mapping[str, Any]]) -> dict[str, Any]:
    role_outputs_dir = configured_path(config, "role_outputs_dir", "artifacts/role_outputs")
    rows = []
    for path in [role_outputs_dir / "calibration_role_outputs.jsonl", role_outputs_dir / "test_role_outputs.jsonl"]:
        if path.exists():
            rows.extend(read_jsonl(path))
    parse_failures = 0
    api_failures = 0
    fallbacks = 0
    invalid_labels = 0
    for row in rows:
        flags = [str(flag) for flag in row.get("risk_flags", [])]
        if row.get("metadata", {}).get("parse_failed") or any("parse" in flag for flag in flags):
            parse_failures += 1
        if any("api_failure" in flag or "missing_api_key" in flag for flag in flags):
            api_failures += 1
        if row.get("metadata", {}).get("fallback") or "llm_parse_or_api_failure" in flags:
            fallbacks += 1
        if "invalid_label_output" in flags:
            invalid_labels += 1
    method_failures = sum(1 for row in scores if row.get("metric") == "method_failure")
    return {
        "role_outputs": len(rows),
        "parse_failures": parse_failures,
        "api_failures": api_failures,
        "fallbacks": fallbacks,
        "invalid_labels": invalid_labels,
        "method_failures": method_failures,
    }


def run_status(config: dict[str, Any], scores: list[Mapping[str, Any]]) -> dict[str, Any]:
    samples_dir = configured_path(config, "samples_dir", "artifacts/samples")
    sample_summary_path = samples_dir / "sample_summary.json"
    sample_summary = read_json(sample_summary_path) if sample_summary_path.exists() else {}
    expected_test = int(sample_summary.get("n_test", 0) or 0)
    scored_samples = len({str(row.get("sample_id")) for row in scores})
    dry_run = bool(sample_summary.get("dry_run", False))
    if dry_run:
        status = "smoke"
    elif expected_test and scored_samples >= expected_test:
        status = "full_standard"
    else:
        status = "sanity_or_partial_standard"
    return {
        "status": status,
        "expected_test_samples": expected_test,
        "scored_test_samples": scored_samples,
        "dry_run": dry_run,
    }


def final_report_markdown(
    *,
    config: dict[str, Any],
    scores: list[Mapping[str, Any]],
    reliability_rows: list[Mapping[str, Any]],
    dataset_means: list[Mapping[str, Any]],
    category_means: list[Mapping[str, Any]],
    cls_rows: list[Mapping[str, Any]],
    win_loss_rows: list[Mapping[str, Any]],
    cost_rows: list[Mapping[str, Any]],
    status: Mapping[str, Any],
    failures: Mapping[str, Any],
) -> str:
    samples_dir = configured_path(config, "samples_dir", "artifacts/samples")
    sample_summary = {}
    sample_summary_path = samples_dir / "sample_summary.json"
    if sample_summary_path.exists():
        sample_summary = read_json(sample_summary_path)

    financebench_examples = [
        {
            "sample_id": row["sample_id"],
            "method": row["method"],
            "score": row["score"],
            "final_answer": row["final_answer"],
        }
        for row in scores
        if row["dataset"] == "FinanceBench"
    ][:5]
    zero_score_failures = [row for row in scores if float(row["score"]) == 0.0][:10]

    return f"""# Finance ROUNDTABLE POLICY Lite Report

## Setup

This report evaluates an offline benchmark framework. It does not use live market data, does not execute trades, and does not provide investment advice. The configured model is `{config.get("model", {}).get("model_name", "unknown")}` with temperature `{config.get("model", {}).get("temperature", "unknown")}`.

## Run Status

| status | dry_run | expected_test_samples | scored_test_samples |
| --- | --- | --- | --- |
| {status.get("status")} | {status.get("dry_run")} | {status.get("expected_test_samples")} | {status.get("scored_test_samples")} |

Smoke artifacts are stored under `artifacts/smoke/`. Real Standard artifacts are stored under `artifacts/standard/`.

## TradingAgents Status

Official TradingAgents is not installed, configured, or called by this Lite experiment. This is not a blocker because the scope uses a self-contained TradingAgents-style five-role prompt pool and explicitly does not run the official trading graph, bull/bear debate, risk debate, or portfolio execution.

## Dataset Sizes

{markdown_table([sample_summary] if sample_summary else [], ["dry_run", "limit", "n_calibration", "n_test"])}

## Reliability Table

{markdown_table(reliability_rows[:20], ["role", "task_category", "mean_score", "uncertainty", "effective_score", "n_samples"])}

## Main Results By Dataset

{markdown_table(dataset_means, ["method", "dataset", "mean_score", "n"])}

## Main Results By Task Category

{markdown_table(category_means, ["method", "task_category", "mean_score", "n"])}

## Classification Metrics

{markdown_table(cls_rows, ["method", "dataset", "accuracy", "macro_f1", "n"])}

## Win/Loss Bootstrap Summary

{markdown_table(win_loss_rows, ["dataset", "comparison", "mean_diff", "ci_low", "ci_high", "wins", "ties", "losses", "n"])}

## FinanceBench Qualitative Examples

FinanceBench is auxiliary and open-ended; scores should be interpreted cautiously.

{markdown_table(financebench_examples, ["sample_id", "method", "score", "final_answer"])}

## Error Analysis

First zero-score rows are listed for inspection.

{markdown_table(zero_score_failures, ["sample_id", "dataset", "task_category", "method", "score", "final_answer"])}

## Cost Summary

{markdown_table(cost_rows, ["phase", "dataset", "method", "role", "n_calls", "cache_hits", "cache_misses", "input_tokens", "output_tokens", "estimated_cost_usd"])}

## Parse, API, And Fallback Counts

{markdown_table([failures], ["role_outputs", "parse_failures", "api_failures", "fallbacks", "invalid_labels", "method_failures"])}

## Limitations

- Dry-run fixture outputs are for smoke testing only and are not benchmark results.
- FinanceBench quantitative scoring is auxiliary and should not be overclaimed.
- The reliability table is frozen before test-time inference and must not be updated from test samples.
- Results depend on public dataset availability or local UnifiedSample JSONL files.
"""


def main() -> int:
    args = build_parser().parse_args()
    config = load_config(args.config)
    reports_dir = ensure_dir(configured_path(config, "reports_dir", "artifacts/reports"))
    reliability_dir = configured_path(config, "reliability_dir", "artifacts/reliability")
    scores_path = Path(args.scores) if args.scores else reports_dir / "test_scores_detailed.jsonl"
    if not scores_path.exists():
        print(f"Detailed test scores not found: {scores_path}. Run run_test.py first.", file=sys.stderr)
        return 2

    scores = read_jsonl(scores_path)
    reliability_rows = read_csv_rows(reliability_dir / "reliability_table.csv")
    dataset_means = grouped_mean(scores, ["method", "dataset"])
    category_means = grouped_mean(scores, ["method", "task_category"])
    cls_rows = classification_summary(scores)
    win_loss_rows = win_loss_summary(scores)
    cost_rows = collect_cost_rows(config)
    status = run_status(config, scores)
    failures = failure_summary(config, scores)

    table_rows: list[dict[str, Any]] = []
    for row in dataset_means:
        table_rows.append({"table": "dataset_mean", **row})
    for row in category_means:
        table_rows.append({"table": "category_mean", **row})
    for row in cls_rows:
        table_rows.append({"table": "classification", **row})
    for row in win_loss_rows:
        table_rows.append({"table": "win_loss", **row})

    write_csv(
        reports_dir / "final_report_tables.csv",
        table_rows,
        [
            "table",
            "method",
            "dataset",
            "task_category",
            "metric",
            "value",
            "mean_score",
            "accuracy",
            "macro_f1",
            "comparison",
            "mean_diff",
            "ci_low",
            "ci_high",
            "wins",
            "ties",
            "losses",
            "n",
        ],
    )
    write_csv(
        reports_dir / "cost_summary.csv",
        cost_rows,
        ["phase", "dataset", "method", "role", "n_calls", "cache_hits", "cache_misses", "input_tokens", "output_tokens", "estimated_cost_usd"],
    )
    report = final_report_markdown(
        config=config,
        scores=scores,
        reliability_rows=reliability_rows,
        dataset_means=dataset_means,
        category_means=category_means,
        cls_rows=cls_rows,
        win_loss_rows=win_loss_rows,
        cost_rows=cost_rows,
        status=status,
        failures=failures,
    )
    (reports_dir / "final_report.md").write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
