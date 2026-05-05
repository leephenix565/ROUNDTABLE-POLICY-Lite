"""Financial PhraseBank dataset adapter."""

from __future__ import annotations

from typing import Any, Mapping

from data_adapters.base import DatasetLoadError, DatasetSplit, deterministic_sample, stratified_sample, truncate_for_dry_run
from data_adapters.common import first_present, load_unified_split_from_local, make_label_sample, try_load_hf_dataset
from evaluation.normalize import normalize_label


DATASET = "FinancialPhraseBank"
CATEGORY = "sentiment_cls"
NUMERIC_LABELS = {0: "negative", 1: "neutral", 2: "positive"}


def fixture_samples(limit: int | None = None) -> DatasetSplit:
    rows = [
        ("fpb_fixture_001", "Profit improved after strong sales.", "positive"),
        ("fpb_fixture_002", "The company issued a profit warning.", "negative"),
        ("fpb_fixture_003", "The company held its annual meeting.", "neutral"),
        ("fpb_fixture_004", "Demand remained stable.", "neutral"),
    ]
    calibration = [
        make_label_sample(id=f"{id_}_calibration", dataset=DATASET, task_category=CATEGORY, sentence=sentence, gold_answer=label, split="calibration", metadata={"fixture": True})
        for id_, sentence, label in rows[:2]
    ]
    test = [
        make_label_sample(id=f"{id_}_test", dataset=DATASET, task_category=CATEGORY, sentence=sentence, gold_answer=label, split="test", metadata={"fixture": True})
        for id_, sentence, label in rows[2:]
    ]
    return DatasetSplit(truncate_for_dry_run(calibration, limit), truncate_for_dry_run(test, limit))


def _label_from_record(record: Mapping[str, Any]) -> str:
    value = first_present(record, ["label", "sentiment", "gold_answer"], default="")
    if isinstance(value, int):
        return NUMERIC_LABELS.get(value, str(value))
    return normalize_label(value)


def record_to_sample(record: Mapping[str, Any], *, split: str, index: int) -> dict[str, Any]:
    sentence = first_present(record, ["sentence", "text", "phrase"], default="")
    label = _label_from_record(record)
    return make_label_sample(
        id=str(first_present(record, ["id"], default=f"fpb_{index:06d}_{split}")),
        dataset=DATASET,
        task_category=CATEGORY,
        sentence=str(sentence),
        gold_answer=label,
        split=split,
        metadata={"source_split": "train_or_full"},
    )


def load_fpb(
    config: dict[str, Any],
    *,
    dry_run: bool = False,
    limit: int | None = None,
    local_path: str | None = None,
) -> DatasetSplit:
    if dry_run:
        return fixture_samples(limit)
    if local_path:
        return load_unified_split_from_local(local_path)

    sampling = config.get("sampling", {}).get("fpb", {})
    seed = int(config.get("seed", 42))
    calibration_n = int(sampling.get("calibration_n", 1000))
    test_n = int(sampling.get("test_n", 1000))
    dataset = try_load_hf_dataset(
        ("financial_phrasebank", ("sentences_allagree",), {}),
        ("financial_phrasebank", ("sentences_75agree",), {}),
        ("financial_phrasebank", tuple(), {}),
    )
    if "train" not in dataset:
        raise DatasetLoadError("Financial PhraseBank loader expected a train/full split. Provide local UnifiedSample JSONL as fallback.")

    rows = [record_to_sample(row, split="calibration", index=index) for index, row in enumerate(dataset["train"])]
    total_needed = calibration_n + test_n
    selected = stratified_sample(rows, min(total_needed, len(rows)), seed=seed, label_key="gold_answer")
    calibration_raw = stratified_sample(selected, min(calibration_n, len(selected)), seed=seed, label_key="gold_answer")
    calibration_ids = {row["id"] for row in calibration_raw}
    remaining = [row for row in selected if row["id"] not in calibration_ids]
    test_raw = deterministic_sample(remaining, min(test_n, len(remaining)), seed + 1)

    calibration = [dict(row, split="calibration") for row in calibration_raw]
    test = [dict(row, split="test", id=str(row["id"]).replace("_calibration", "_test")) for row in test_raw]
    if len(calibration) < calibration_n or len(test) < test_n:
        raise DatasetLoadError(
            f"Financial PhraseBank has insufficient rows for Standard split: got {len(calibration)} calibration and {len(test)} test."
        )
    return DatasetSplit(calibration=calibration, test=test)
