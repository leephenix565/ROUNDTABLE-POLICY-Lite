"""Run role calibration and build the reliability table."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.config import configured_path, load_config
from common.io import append_jsonl, ensure_dir, read_jsonl, write_jsonl
from common.logging import log_event, setup_logging
from agents.role_prompts import select_roles
from agents.role_runner import RoleRunner
from common.types import validate_unified_sample
from roundtable.calibrate import score_role_output
from roundtable.reliability import save_reliability_artifacts
from roundtable.reliability import add_financebench_proxy_rows, build_reliability_rows


def run_one_role(config: dict, dry_run: bool, raw_sample: dict, role: str) -> tuple[dict, dict]:
    sample = validate_unified_sample(raw_sample)
    runner = RoleRunner(config, mock_mode=dry_run)
    output = runner.run_role(role, sample)
    score_row = score_role_output(output, sample)
    return output, score_row


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run calibration and freeze role reliability table.")
    parser.add_argument("--config", default="configs/experiment_standard.yaml", help="Path to YAML config.")
    parser.add_argument("--dry-run", action="store_true", help="Use mock LLM mode for smoke tests.")
    parser.add_argument("--limit", type=int, default=None, help="Limit calibration samples for smoke tests.")
    parser.add_argument("--samples", default=None, help="Optional calibration JSONL path.")
    parser.add_argument("--no-reuse-role-outputs", action="store_true", help="Ignore existing calibration role outputs and scores.")
    parser.add_argument("--max-new-outputs", type=int, default=None, help="Process at most this many new role outputs, then rebuild reliability and exit.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logger = setup_logging()
    config = load_config(args.config)
    samples_dir = configured_path(config, "samples_dir", "artifacts/samples")
    role_outputs_dir = ensure_dir(configured_path(config, "role_outputs_dir", "artifacts/role_outputs"))
    reliability_dir = ensure_dir(configured_path(config, "reliability_dir", "artifacts/reliability"))

    sample_path = Path(args.samples) if args.samples else samples_dir / "all_calibration.jsonl"
    if not sample_path.exists():
        print(f"Calibration samples not found: {sample_path}. Run run_prepare_data.py first.", file=sys.stderr)
        return 2

    samples = read_jsonl(sample_path)
    if args.limit is not None:
        samples = samples[: max(0, args.limit)]
    if not samples:
        print(f"No calibration samples found in {sample_path}", file=sys.stderr)
        return 2

    role_output_path = role_outputs_dir / "calibration_role_outputs.jsonl"
    score_path = reliability_dir / "calibration_scores.jsonl"
    role_outputs = [] if args.no_reuse_role_outputs or not role_output_path.exists() else read_jsonl(role_output_path)
    score_rows = [] if args.no_reuse_role_outputs or not score_path.exists() else read_jsonl(score_path)
    if args.no_reuse_role_outputs:
        write_jsonl(role_output_path, [])
        write_jsonl(score_path, [])

    completed = {
        (str(row.get("metadata", {}).get("sample_id")), str(row.get("role")))
        for row in role_outputs
        if isinstance(row.get("metadata"), dict)
    }
    new_outputs = 0
    pending: list[tuple[dict, str]] = []
    for raw_sample in samples:
        sample = validate_unified_sample(raw_sample)
        for role in select_roles(sample["task_category"], config):
            key = (sample["id"], role)
            if key in completed:
                continue
            pending.append((sample, role))
    if args.max_new_outputs is not None:
        pending = pending[: max(0, args.max_new_outputs)]

    max_workers = int(config.get("execution", {}).get("max_workers", 1))
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(run_one_role, config, args.dry_run, sample, role): (sample, role)
            for sample, role in pending
        }
        for future in as_completed(future_map):
            sample, role = future_map[future]
            output, score_row = future.result()
            append_jsonl(role_output_path, output)
            append_jsonl(score_path, score_row)
            role_outputs.append(output)
            score_rows.append(score_row)
            completed.add((sample["id"], role))
            new_outputs += 1
            if new_outputs % 50 == 0:
                log_event(logger, "info", "calibration_progress", new_outputs=new_outputs, total_score_rows=len(score_rows))

    reliability_config = config.get("reliability", {})
    reliability_rows = build_reliability_rows(
        score_rows,
        bootstrap_samples=int(reliability_config.get("bootstrap_samples", 1000)),
        lambda_uncertainty=float(reliability_config.get("lambda_uncertainty", 1.0)),
        seed=int(config.get("seed", 42)),
    )
    reliability_rows = add_financebench_proxy_rows(reliability_rows)
    artifact_paths = save_reliability_artifacts(reliability_rows, reliability_dir)
    log_event(
        logger,
        "info",
        "calibration_completed",
        samples=len(samples),
        role_outputs=len(role_outputs),
        score_rows=len(score_rows),
        reliability_rows=len(reliability_rows),
        artifacts=artifact_paths,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
