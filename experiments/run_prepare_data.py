"""Prepare unified benchmark sample JSONL files."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.config import configured_path, load_config
from common.io import ensure_dir, write_json, write_jsonl
from common.logging import log_event, setup_logging
from common.types import UnifiedSample
from data_adapters.base import DatasetLoadError, DatasetSplit
from data_adapters.financebench_loader import load_financebench
from data_adapters.finqa_loader import load_finqa
from data_adapters.fiqa_loader import load_fiqa
from data_adapters.fpb_loader import load_fpb
from data_adapters.tatqa_loader import load_tatqa


Loader = Callable[..., DatasetSplit]


DATASETS: list[tuple[str, str, Loader]] = [
    ("finqa", "FinQA", load_finqa),
    ("tatqa", "TAT-QA", load_tatqa),
    ("fpb", "FinancialPhraseBank", load_fpb),
    ("fiqa", "FiQA-SA", load_fiqa),
    ("financebench", "FinanceBench", load_financebench),
]


def local_path_for(config: dict[str, Any], local_data_dir: str | None, dataset_key: str) -> str | None:
    local_config = config.get("local_data", {})
    if isinstance(local_config, dict) and local_config.get(dataset_key):
        return str(local_config[dataset_key])
    if local_data_dir:
        candidate = Path(local_data_dir) / dataset_key
        if candidate.exists():
            return str(candidate)
    return None


def blocker_id_for(dataset_key: str) -> str:
    return f"BLK-DATASET-{dataset_key.upper()}"


def record_dataset_blocker(dataset_key: str, title: str, symptom: str) -> None:
    path = ROOT / "docs" / "BLOCKERS.md"
    marker = blocker_id_for(dataset_key)
    text = path.read_text(encoding="utf-8") if path.exists() else "# Blockers\n\n## Active Blockers\n"
    if marker in text:
        return
    entry = f"""
### {marker} - {title}
- Severity: high
- Affected phase: Phase 4 — Dataset adapters and sample preparation
- Symptom: {symptom}
- Root cause if known: Dataset package/path was unavailable to the loader.
- Workaround attempted: Use `--dry-run` for fixture samples, `--local-data-dir` for local UnifiedSample JSONL files, or `--allow-missing-datasets` for partial preparation.
- Current status: active
- What user must provide, if anything: Public dataset access or local files in UnifiedSample JSONL format.
"""
    if "## Active Blockers" in text:
        text = text.replace("## Active Blockers\n", "## Active Blockers\n" + entry, 1)
    else:
        text += "\n## Active Blockers\n" + entry
    path.write_text(text, encoding="utf-8")


def save_split(samples_dir: Path, dataset_key: str, split: DatasetSplit) -> tuple[list[UnifiedSample], list[UnifiedSample]]:
    calibration = list(split.calibration)
    test = list(split.test)
    if calibration:
        write_jsonl(samples_dir / f"calibration_{dataset_key}.jsonl", calibration)
    elif dataset_key != "financebench":
        write_jsonl(samples_dir / f"calibration_{dataset_key}.jsonl", [])
    if test:
        write_jsonl(samples_dir / f"test_{dataset_key}.jsonl", test)
    else:
        write_jsonl(samples_dir / f"test_{dataset_key}.jsonl", [])
    return calibration, test


def prepare_data(args: argparse.Namespace) -> int:
    logger = setup_logging()
    config = load_config(args.config)
    samples_dir = ensure_dir(configured_path(config, "samples_dir", "artifacts/samples"))
    all_calibration: list[UnifiedSample] = []
    all_test: list[UnifiedSample] = []
    missing: list[dict[str, str]] = []

    for dataset_key, display_name, loader in DATASETS:
        try:
            local_path = local_path_for(config, args.local_data_dir, dataset_key)
            split = loader(config, dry_run=args.dry_run, limit=args.limit, local_path=local_path)
            calibration, test = save_split(samples_dir, dataset_key, split)
            all_calibration.extend(calibration)
            all_test.extend(test)
            log_event(
                logger,
                "info",
                "dataset_prepared",
                dataset=display_name,
                calibration=len(calibration),
                test=len(test),
                dry_run=args.dry_run,
            )
        except DatasetLoadError as exc:
            symptom = str(exc).replace("\n", " ")
            record_dataset_blocker(dataset_key, f"{display_name} unavailable", symptom)
            missing.append({"dataset": display_name, "error": str(exc)})
            log_event(logger, "error", "dataset_load_failed", dataset=display_name, error=str(exc))
            if not args.allow_missing_datasets:
                write_json(samples_dir / "prepare_data_failures.json", {"missing": missing})
                raise

    write_jsonl(samples_dir / "all_calibration.jsonl", all_calibration)
    write_jsonl(samples_dir / "all_test.jsonl", all_test)
    write_json(
        samples_dir / "sample_summary.json",
        {
            "dry_run": args.dry_run,
            "limit": args.limit,
            "n_calibration": len(all_calibration),
            "n_test": len(all_test),
            "missing": missing,
        },
    )
    if missing and not args.allow_missing_datasets:
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare unified JSONL samples for Finance ROUNDTABLE POLICY Lite.")
    parser.add_argument("--config", default="configs/experiment_standard.yaml", help="Path to YAML config.")
    parser.add_argument("--dry-run", action="store_true", help="Use tiny built-in fixture samples instead of external datasets.")
    parser.add_argument("--limit", type=int, default=None, help="Limit samples per split for smoke tests.")
    parser.add_argument("--allow-missing-datasets", action="store_true", help="Continue when a dataset cannot be loaded.")
    parser.add_argument("--local-data-dir", default=None, help="Directory containing per-dataset local UnifiedSample JSONL folders.")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return prepare_data(args)
    except DatasetLoadError as exc:
        print(f"Dataset preparation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
