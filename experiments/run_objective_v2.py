"""Run Objective ROUNDTABLE POLICY Lite v2 on FinQA and TAT-QA."""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.json_utils import parse_json_object
from agents.llm_client import LLMClient
from common.config import load_config
from common.io import ensure_dir, read_jsonl, write_csv, write_jsonl
from common.logging import log_event, setup_logging
from common.types import RoleOutput, validate_unified_sample
from evaluation.metrics import evaluate_answer
from roundtable.objective_methods import (
    OBJECTIVE_METHODS,
    build_objective_reliability_from_scores,
    infer_objective_subtype,
    objective_adaptive_policy,
    objective_single_best_normalized,
    objective_top2_adjudicator,
    objective_weighted_cluster,
    score_role_outputs_for_reliability,
    select_adaptive_policies,
)
from roundtable.reliability import load_reliability_table


V1_BASELINES = {
    "FinQA": {"single_best_role": 34.0, "roundtable_lite": 31.4},
    "TAT-QA": {"single_best_role": 75.7551, "roundtable_lite": 73.5366},
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run objective-only deterministic v2 policies on FinQA/TAT-QA.")
    parser.add_argument("--config", default="configs/experiment_standard.yaml", help="Path to YAML config.")
    parser.add_argument("--input-artifact-root", default="artifacts/standard", help="Existing v1 artifact root.")
    parser.add_argument("--output-artifact-root", default="artifacts/objective_v2", help="Objective v2 artifact root.")
    parser.add_argument("--datasets", nargs="+", default=["FinQA", "TAT-QA"], help="Objective datasets to evaluate.")
    parser.add_argument("--limit", type=int, default=None, help="Limit test samples per dataset.")
    parser.add_argument("--enable-llm-adjudicator", action="store_true", help="Allow constrained LLM top-2 adjudication.")
    return parser


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def load_role_outputs(path: Path, datasets: set[str]) -> dict[str, dict[str, RoleOutput]]:
    rows = read_jsonl(path)
    by_sample: dict[str, dict[str, RoleOutput]] = defaultdict(dict)
    for row in rows:
        metadata = row.get("metadata", {}) if isinstance(row.get("metadata"), dict) else {}
        dataset = str(metadata.get("dataset", ""))
        sample_id = str(metadata.get("sample_id", ""))
        role = str(row.get("role", ""))
        if dataset in datasets and sample_id and role:
            by_sample[sample_id][role] = row  # type: ignore[assignment]
    return by_sample


def filter_samples(path: Path, datasets: list[str], limit: int | None = None) -> list[dict[str, Any]]:
    wanted = set(datasets)
    rows = [validate_unified_sample(row) for row in read_jsonl(path) if row.get("dataset") in wanted]
    if limit is None:
        return rows
    limited: list[dict[str, Any]] = []
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        dataset = str(row["dataset"])
        if counts[dataset] < limit:
            limited.append(row)
            counts[dataset] += 1
    return limited


def split_calibration(samples: list[Mapping[str, Any]]) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    by_dataset: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for sample in samples:
        by_dataset[str(sample["dataset"])].append(sample)
    reliability_train: list[Mapping[str, Any]] = []
    policy_dev: list[Mapping[str, Any]] = []
    for dataset in sorted(by_dataset):
        rows = sorted(by_dataset[dataset], key=lambda row: str(row["id"]))
        split_at = int(len(rows) * 0.8)
        reliability_train.extend(rows[:split_at])
        policy_dev.extend(rows[split_at:])
    return reliability_train, policy_dev


def summarize_scores(rows: list[Mapping[str, Any]], fields: list[str]) -> list[dict[str, Any]]:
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


def load_v1_scores(input_root: Path, datasets: set[str]) -> list[dict[str, Any]]:
    path = input_root / "reports" / "test_scores_detailed.jsonl"
    if not path.exists():
        return []
    return [row for row in read_jsonl(path) if row.get("dataset") in datasets]


def v1_dataset_summary(v1_scores: list[Mapping[str, Any]]) -> dict[tuple[str, str], float]:
    grouped: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in v1_scores:
        grouped[(str(row["dataset"]), str(row["method"]))].append(float(row["score"]))
    return {key: mean(values) for key, values in grouped.items()}


def run_methods(
    samples: list[Mapping[str, Any]],
    role_outputs_by_sample: Mapping[str, Mapping[str, RoleOutput]],
    reliability: Any,
    policy_choices: Mapping[tuple[str, str], str],
    *,
    enable_llm_adjudicator: bool,
    llm_adjudicator: Any = None,
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    predictions_by_method: dict[str, list[dict[str, Any]]] = {method: [] for method in OBJECTIVE_METHODS}
    detailed_scores: list[dict[str, Any]] = []
    for sample in samples:
        sample_id = str(sample["id"])
        role_outputs = role_outputs_by_sample.get(sample_id, {})
        if not role_outputs:
            raise ValueError(f"Missing role outputs for objective sample {sample_id}")
        method_predictions = {
            "objective_single_best_normalized": objective_single_best_normalized(sample, role_outputs, reliability),
            "objective_weighted_cluster": objective_weighted_cluster(sample, role_outputs, reliability),
            "objective_top2_adjudicator": objective_top2_adjudicator(
                sample,
                role_outputs,
                reliability,
                enable_llm_adjudicator=enable_llm_adjudicator,
                llm_adjudicator=llm_adjudicator,
            ),
            "objective_adaptive_policy": objective_adaptive_policy(sample, role_outputs, reliability, policy_choices),
        }
        for method, prediction in method_predictions.items():
            evaluation = evaluate_answer(prediction["final_answer"], sample)
            row = {
                "sample_id": sample_id,
                "dataset": sample["dataset"],
                "task_category": sample["task_category"],
                "subtype": infer_objective_subtype(sample),
                "method": method,
                "final_answer": prediction["final_answer"],
                "gold_answer": sample["gold_answer"],
                "score": evaluation["score"],
                "metric": evaluation["metric"],
                "details": evaluation["details"],
                "prediction": prediction,
            }
            predictions_by_method[method].append(row)
            detailed_scores.append(row)
    return predictions_by_method, detailed_scores


def build_constrained_llm_adjudicator(config: dict[str, Any], output_root: Path) -> Any:
    llm_config = dict(config)
    llm_config["paths"] = dict(config.get("paths", {}))
    llm_config["paths"]["cache_dir"] = str(output_root / "cache")
    client = LLMClient(llm_config, mock_mode=False, phase="objective_adjudicator")
    max_tokens = int(config.get("model", {}).get("aggregator_max_tokens", 1024))

    def adjudicate(sample: Mapping[str, Any], candidates: list[tuple[str, str]]) -> str:
        candidate_lines = "\n".join(
            f"{index}. role={role}; answer={answer}" for index, (role, answer) in enumerate(candidates, start=1)
        )
        allowed_answers = [answer for _, answer in candidates]
        system_prompt = (
            "You are a constrained financial QA adjudicator. Choose exactly one candidate answer. "
            "Do not calculate a new answer. Return strict JSON only."
        )
        user_prompt = (
            f"Question: {sample.get('question', '')}\n"
            f"Candidate answers:\n{candidate_lines}\n\n"
            "Return JSON with keys selected_index and selected_answer. selected_answer must exactly match one candidate answer."
        )
        raw = client.chat_json(
            system_prompt,
            user_prompt,
            max_tokens=max_tokens,
            cache_key_extra={
                "kind": "objective_top2_adjudicator",
                "sample_id": sample.get("id"),
                "candidates": allowed_answers,
            },
        )
        parsed = raw if isinstance(raw, dict) else parse_json_object(raw)
        selected = str(parsed.get("selected_answer", ""))
        return selected if selected in allowed_answers else allowed_answers[0]

    return adjudicate


def cluster_stats(rows: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(str(row["method"]), str(row["dataset"]))].append(row)
    output = []
    for (method, dataset), group in sorted(grouped.items()):
        cluster_counts = []
        agreement = []
        invalid_counts = []
        llm_calls = 0
        for row in group:
            metadata = row.get("prediction", {}).get("metadata", {}) if isinstance(row.get("prediction"), dict) else {}
            cluster_counts.append(float(metadata.get("cluster_count", 0) or 0))
            agreement.append(float(metadata.get("agreement", 0) or 0))
            invalid_counts.append(float(len(metadata.get("invalid_answers", []) or [])))
            llm_calls += int(metadata.get("llm_calls_used", 0) or 0)
        output.append(
            {
                "method": method,
                "dataset": dataset,
                "mean_cluster_count": round(mean(cluster_counts), 4),
                "mean_agreement": round(mean(agreement), 4),
                "invalid_answer_count": int(sum(invalid_counts)),
                "llm_calls_used": llm_calls,
                "n": len(group),
            }
        )
    return output


def comparison_rows(v2_summary: list[Mapping[str, Any]], v1_summary: dict[tuple[str, str], float]) -> list[dict[str, Any]]:
    rows = []
    for row in v2_summary:
        dataset = str(row["dataset"])
        method = str(row["method"])
        score = float(row["mean_score"])
        v1_single = v1_summary.get((dataset, "single_best_role"), V1_BASELINES.get(dataset, {}).get("single_best_role", 0.0))
        v1_roundtable = v1_summary.get((dataset, "roundtable_lite"), V1_BASELINES.get(dataset, {}).get("roundtable_lite", 0.0))
        rows.append(
            {
                "dataset": dataset,
                "method": method,
                "v2_score": round(score, 4),
                "v1_single_best_role": round(v1_single, 4),
                "delta_vs_v1_single_best_role": round(score - v1_single, 4),
                "v1_roundtable_lite": round(v1_roundtable, 4),
                "delta_vs_v1_roundtable_lite": round(score - v1_roundtable, 4),
                "n": row["n"],
            }
        )
    return rows


def example_rows(
    v2_scores: list[Mapping[str, Any]],
    v1_scores: list[Mapping[str, Any]],
    *,
    relation: str,
    limit: int = 8,
) -> list[dict[str, Any]]:
    v1_roundtable = {
        (str(row["dataset"]), str(row["sample_id"])): row
        for row in v1_scores
        if row.get("method") == "roundtable_lite"
    }
    rows = []
    for row in v2_scores:
        if row["method"] != "objective_adaptive_policy":
            continue
        key = (str(row["dataset"]), str(row["sample_id"]))
        old = v1_roundtable.get(key)
        if old is None:
            continue
        diff = float(row["score"]) - float(old["score"])
        if relation == "fixes" and diff <= 0:
            continue
        if relation == "fails" and float(row["score"]) > 0:
            continue
        rows.append(
            {
                "sample_id": row["sample_id"],
                "dataset": row["dataset"],
                "v1_roundtable_score": old["score"],
                "v2_adaptive_score": row["score"],
                "gold_answer": row["gold_answer"],
                "v1_roundtable_answer": old.get("final_answer", ""),
                "v2_adaptive_answer": row["final_answer"],
            }
        )
        if len(rows) >= limit:
            break
    return rows


def markdown_table(rows: list[Mapping[str, Any]], columns: list[str]) -> str:
    if not rows:
        return "_No rows available._"
    header = "| " + " | ".join(columns) + " |"
    sep = "| " + " | ".join("---" for _ in columns) + " |"
    body = ["| " + " | ".join(str(row.get(column, "")) for column in columns) + " |" for row in rows]
    return "\n".join([header, sep, *body])


def write_report(
    path: Path,
    *,
    datasets: list[str],
    limit: int | None,
    v2_summary: list[Mapping[str, Any]],
    comparisons: list[Mapping[str, Any]],
    policy_rows: list[Mapping[str, Any]],
    stats_rows: list[Mapping[str, Any]],
    fixes: list[Mapping[str, Any]],
    fails: list[Mapping[str, Any]],
    llm_calls_used: int,
    parse_failure_count: int,
) -> None:
    lines = [
        "# Objective ROUNDTABLE POLICY Lite v2 Report",
        "",
        "## Scope",
        "",
        "This objective v2 run evaluates only FinQA and TAT-QA. It reuses v1 role outputs and does not run the original TradingAgents trading graph, live market data, or portfolio execution.",
        "",
        "## Run Status",
        "",
        markdown_table(
            [
                {
                    "datasets": ", ".join(datasets),
                    "limit_per_dataset": limit if limit is not None else "None",
                    "artifact_root": "artifacts/objective_v2",
                    "llm_calls_used": llm_calls_used,
                    "parse_failure_count": parse_failure_count,
                }
            ],
            ["datasets", "limit_per_dataset", "artifact_root", "llm_calls_used", "parse_failure_count"],
        ),
        "",
        "## v1 Baselines",
        "",
        markdown_table(
            [
                {"dataset": "FinQA", "v1_single_best_role": 34.0, "v1_roundtable_lite": 31.4},
                {"dataset": "TAT-QA", "v1_single_best_role": 75.7551, "v1_roundtable_lite": 73.5366},
            ],
            ["dataset", "v1_single_best_role", "v1_roundtable_lite"],
        ),
        "",
        "## v2 Results",
        "",
        markdown_table(v2_summary, ["method", "dataset", "mean_score", "n"]),
        "",
        "## Comparison vs v1",
        "",
        markdown_table(
            comparisons,
            [
                "dataset",
                "method",
                "v2_score",
                "v1_single_best_role",
                "delta_vs_v1_single_best_role",
                "v1_roundtable_lite",
                "delta_vs_v1_roundtable_lite",
                "n",
            ],
        ),
        "",
        "## Policy Dev Choices",
        "",
        "Policy choices are selected only from calibration `policy_dev`; test samples are not used to tune the policy.",
        "",
        markdown_table(policy_rows, ["dataset", "subtype", "method", "policy_dev_mean_score", "n", "selected"]),
        "",
        "## Cluster Agreement Stats",
        "",
        markdown_table(stats_rows, ["method", "dataset", "mean_cluster_count", "mean_agreement", "invalid_answer_count", "llm_calls_used", "n"]),
        "",
        "## Examples Where v2 Fixes v1 Roundtable-Lite",
        "",
        markdown_table(fixes, ["sample_id", "dataset", "v1_roundtable_score", "v2_adaptive_score", "gold_answer", "v1_roundtable_answer", "v2_adaptive_answer"]),
        "",
        "## Examples Where v2 Still Fails",
        "",
        markdown_table(fails, ["sample_id", "dataset", "v1_roundtable_score", "v2_adaptive_score", "gold_answer", "v1_roundtable_answer", "v2_adaptive_answer"]),
        "",
        "## Interpretation",
        "",
        "This v2 run tests whether objective selection and clustering avoid free-form fusion degradation. If a v2 method exceeds v1 `roundtable_lite` but not v1 `single_best_role`, it fixes fusion degradation but still does not beat specialist-role selection.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = build_parser().parse_args()
    logger = setup_logging()
    config = load_config(args.config)
    datasets = list(dict.fromkeys(args.datasets))
    dataset_set = set(datasets)
    input_root = Path(args.input_artifact_root)
    output_root = Path(args.output_artifact_root)
    predictions_dir = ensure_dir(output_root / "predictions")
    reports_dir = ensure_dir(output_root / "reports")
    ensure_dir(output_root / "reliability")

    required_paths = [
        input_root / "samples" / "all_calibration.jsonl",
        input_root / "samples" / "all_test.jsonl",
        input_root / "role_outputs" / "calibration_role_outputs.jsonl",
        input_root / "role_outputs" / "test_role_outputs.jsonl",
        input_root / "reliability" / "reliability_table.csv",
        input_root / "reports" / "test_scores_detailed.jsonl",
    ]
    missing = [str(path) for path in required_paths if not path.exists()]
    if missing:
        print("Missing required v1 artifacts: " + "; ".join(missing), file=sys.stderr)
        return 2

    calibration_samples = filter_samples(input_root / "samples" / "all_calibration.jsonl", datasets)
    test_samples = filter_samples(input_root / "samples" / "all_test.jsonl", datasets, args.limit)
    calibration_roles = load_role_outputs(input_root / "role_outputs" / "calibration_role_outputs.jsonl", dataset_set)
    test_roles = load_role_outputs(input_root / "role_outputs" / "test_role_outputs.jsonl", dataset_set)

    missing_test_roles = [sample["id"] for sample in test_samples if str(sample["id"]) not in test_roles]
    missing_cal_roles = [sample["id"] for sample in calibration_samples if str(sample["id"]) not in calibration_roles]
    if missing_test_roles or missing_cal_roles:
        print(
            f"Missing reusable role outputs: test={len(missing_test_roles)}, calibration={len(missing_cal_roles)}",
            file=sys.stderr,
        )
        return 2

    reliability_train, policy_dev = split_calibration(calibration_samples)
    base_reliability = load_reliability_table(input_root / "reliability" / "reliability_table.csv")
    reliability_scores = score_role_outputs_for_reliability(reliability_train, calibration_roles)
    objective_reliability = build_objective_reliability_from_scores(reliability_scores, fallback_table=base_reliability)
    policy_choices, policy_rows = select_adaptive_policies(policy_dev, calibration_roles, objective_reliability)

    config_enable_llm = bool(config.get("objective_v2", {}).get("enable_objective_llm_adjudicator", False))
    enable_llm_adjudicator = bool(args.enable_llm_adjudicator or config_enable_llm)
    llm_adjudicator = build_constrained_llm_adjudicator(config, output_root) if enable_llm_adjudicator else None

    predictions_by_method, detailed_scores = run_methods(
        test_samples,
        test_roles,
        objective_reliability,
        policy_choices,
        enable_llm_adjudicator=enable_llm_adjudicator,
        llm_adjudicator=llm_adjudicator,
    )

    for method, rows in predictions_by_method.items():
        write_jsonl(predictions_dir / f"test_predictions_{method}.jsonl", rows)
    write_jsonl(reports_dir / "objective_v2_scores_detailed.jsonl", detailed_scores)

    summary = summarize_scores(detailed_scores, ["method", "dataset"])
    write_csv(reports_dir / "objective_v2_scores_by_method_dataset.csv", summary, ["method", "dataset", "mean_score", "n"])
    write_csv(
        reports_dir / "objective_v2_policy_choices.csv",
        policy_rows,
        ["dataset", "subtype", "method", "policy_dev_mean_score", "n", "selected"],
    )

    v1_scores = load_v1_scores(input_root, dataset_set)
    v1_summary = v1_dataset_summary(v1_scores)
    comparisons = comparison_rows(summary, v1_summary)
    write_csv(
        reports_dir / "objective_v2_comparison_vs_v1.csv",
        comparisons,
        [
            "dataset",
            "method",
            "v2_score",
            "v1_single_best_role",
            "delta_vs_v1_single_best_role",
            "v1_roundtable_lite",
            "delta_vs_v1_roundtable_lite",
            "n",
        ],
    )
    stats = cluster_stats(detailed_scores)
    write_csv(
        reports_dir / "objective_v2_cluster_stats.csv",
        stats,
        ["method", "dataset", "mean_cluster_count", "mean_agreement", "invalid_answer_count", "llm_calls_used", "n"],
    )

    llm_calls_used = sum(int(row["llm_calls_used"]) for row in stats)
    parse_failure_count = sum(int(row["invalid_answer_count"]) for row in stats)
    write_report(
        reports_dir / "objective_v2_report.md",
        datasets=datasets,
        limit=args.limit,
        v2_summary=summary,
        comparisons=comparisons,
        policy_rows=policy_rows,
        stats_rows=stats,
        fixes=example_rows(detailed_scores, v1_scores, relation="fixes"),
        fails=example_rows(detailed_scores, v1_scores, relation="fails"),
        llm_calls_used=llm_calls_used,
        parse_failure_count=parse_failure_count,
    )

    log_event(
        logger,
        "info",
        "objective_v2_completed",
        datasets=datasets,
        samples=len(test_samples),
        predictions=len(detailed_scores),
        llm_calls_used=llm_calls_used,
        output_root=str(output_root),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
