"""Shared helpers for dataset-specific adapters."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from common.io import read_jsonl
from common.types import UnifiedSample, make_unified_sample, validate_unified_sample
from data_adapters.base import DatasetLoadError, DatasetSplit


def first_present(record: Mapping[str, Any], keys: Iterable[str], default: Any = "") -> Any:
    for key in keys:
        if key in record and record[key] not in (None, ""):
            return record[key]
    return default


def stringify_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(stringify_value(item) for item in value if item is not None)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def join_context(*parts: Any) -> str:
    return "\n\n".join(part for part in (stringify_value(value).strip() for value in parts) if part)


def load_unified_split_from_local(path: str | Path) -> DatasetSplit:
    root = Path(path)
    if not root.exists():
        raise DatasetLoadError(f"Local dataset path does not exist: {root}")

    if root.is_file():
        rows = [validate_unified_sample(row) for row in read_jsonl(root)]
        calibration = [row for row in rows if row["split"] == "calibration"]
        test = [row for row in rows if row["split"] == "test"]
        return DatasetSplit(calibration=calibration, test=test)

    calibration_path = root / "calibration.jsonl"
    test_path = root / "test.jsonl"
    calibration = [validate_unified_sample(row) for row in read_jsonl(calibration_path)] if calibration_path.exists() else []
    test = [validate_unified_sample(row) for row in read_jsonl(test_path)] if test_path.exists() else []
    if not calibration and not test:
        raise DatasetLoadError(
            f"Local directory {root} must contain calibration.jsonl and/or test.jsonl in UnifiedSample format"
        )
    return DatasetSplit(calibration=calibration, test=test)


def try_load_hf_dataset(*candidates: tuple[str, tuple[Any, ...], dict[str, Any]]) -> Any:
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise DatasetLoadError("The `datasets` package is required for HuggingFace dataset loading.") from exc

    errors: list[str] = []
    for name, args, kwargs in candidates:
        try:
            return load_dataset(name, *args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - preserve candidate diagnostics for user-facing error.
            if "trust_remote_code=True" in str(exc) and "trust_remote_code" not in kwargs:
                try:
                    trusted_kwargs = dict(kwargs)
                    trusted_kwargs["trust_remote_code"] = True
                    return load_dataset(name, *args, **trusted_kwargs)
                except Exception as trusted_exc:  # noqa: BLE001 - preserve trusted retry diagnostics too.
                    errors.append(f"{name} with trust_remote_code=True: {trusted_exc}")
                    continue
            errors.append(f"{name}: {exc}")
    joined = "\n".join(errors)
    raise DatasetLoadError(f"Failed to load HuggingFace dataset candidates:\n{joined}")


def make_label_sample(
    *,
    id: str,
    dataset: str,
    task_category: str,
    sentence: str,
    gold_answer: Any,
    split: str,
    metadata: dict[str, Any] | None = None,
) -> UnifiedSample:
    return make_unified_sample(
        id=id,
        dataset=dataset,
        task_category=task_category,
        context="",
        question=f"Classify the investor-perspective sentiment of the following financial sentence: {sentence}",
        gold_answer=gold_answer,
        answer_type="label",
        allowed_labels=["positive", "negative", "neutral"],
        split=split,
        metadata=metadata or {},
    )
