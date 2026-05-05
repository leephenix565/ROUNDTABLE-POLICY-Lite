"""Calibration pipeline."""

from __future__ import annotations

from typing import Any, Mapping

from agents.role_prompts import select_roles
from agents.role_runner import RoleRunner
from common.types import UnifiedSample, validate_unified_sample
from evaluation.metrics import evaluate_answer
from roundtable.reliability import (
    ReliabilityRow,
    add_financebench_proxy_rows,
    build_reliability_rows,
)


def score_role_output(output: Mapping[str, Any], sample: UnifiedSample | Mapping[str, Any]) -> dict[str, Any]:
    evaluation = evaluate_answer(output.get("final_answer", ""), sample)
    return {
        "sample_id": sample["id"],
        "dataset": sample["dataset"],
        "task_category": sample["task_category"],
        "role": output["role"],
        "final_answer": output.get("final_answer", ""),
        "gold_answer": sample.get("gold_answer"),
        "score": evaluation["score"],
        "metric": evaluation["metric"],
        "details": evaluation["details"],
    }


def run_calibration(
    samples: list[Mapping[str, Any]],
    config: dict[str, Any],
    *,
    role_runner: RoleRunner | None = None,
    mock_mode: bool | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[ReliabilityRow]]:
    if not samples:
        raise ValueError("Calibration requires at least one sample.")

    runner = role_runner or RoleRunner(config, mock_mode=mock_mode)
    role_outputs: list[dict[str, Any]] = []
    score_rows: list[dict[str, Any]] = []

    for raw_sample in samples:
        sample = validate_unified_sample(raw_sample)
        roles = select_roles(sample["task_category"], config)
        for role in roles:
            output = runner.run_role(role, sample)
            role_output_row = dict(output)
            role_outputs.append(role_output_row)
            score_rows.append(score_role_output(output, sample))

    reliability_config = config.get("reliability", {})
    rows = build_reliability_rows(
        score_rows,
        bootstrap_samples=int(reliability_config.get("bootstrap_samples", 1000)),
        lambda_uncertainty=float(reliability_config.get("lambda_uncertainty", 1.0)),
        seed=int(config.get("seed", 42)),
    )
    rows = add_financebench_proxy_rows(rows)
    return role_outputs, score_rows, rows
