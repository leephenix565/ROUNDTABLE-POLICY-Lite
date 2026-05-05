"""FiQA-SA dataset adapter."""

from __future__ import annotations

from typing import Any, Mapping

from common.types import UnifiedSample
from data_adapters.base import DatasetLoadError, DatasetSplit, truncate_for_dry_run
from data_adapters.common import first_present, load_unified_split_from_local, make_label_sample, try_load_hf_dataset
from evaluation.classification_eval import fiqa_score_to_label


DATASET = "FiQA-SA"
CATEGORY = "aspect_sentiment_cls"


def fixture_samples(limit: int | None = None) -> DatasetSplit:
    calibration = [
        make_label_sample(id="fiqa_fixture_calibration_001", dataset=DATASET, task_category=CATEGORY, sentence="Earnings beat expectations.", gold_answer=0.6, split="calibration", metadata={"fixture": True}),
        make_label_sample(id="fiqa_fixture_calibration_002", dataset=DATASET, task_category=CATEGORY, sentence="Debt concerns weighed on shares.", gold_answer=-0.5, split="calibration", metadata={"fixture": True}),
    ]
    test = [
        make_label_sample(id="fiqa_fixture_test_001", dataset=DATASET, task_category=CATEGORY, sentence="Guidance was unchanged.", gold_answer=0.0, split="test", metadata={"fixture": True}),
        make_label_sample(id="fiqa_fixture_test_002", dataset=DATASET, task_category=CATEGORY, sentence="Margins expanded in the quarter.", gold_answer=0.4, split="test", metadata={"fixture": True}),
    ]
    return DatasetSplit(truncate_for_dry_run(calibration, limit), truncate_for_dry_run(test, limit))


def _score_or_label(record: Mapping[str, Any]) -> Any:
    value = first_present(record, ["score", "sentiment_score", "target_score", "label", "sentiment"], default=0.0)
    try:
        return float(value)
    except (TypeError, ValueError):
        return fiqa_score_to_label(0.0) if str(value).strip() == "" else str(value).strip().lower()


def record_to_sample(record: Mapping[str, Any], *, source_split: str, split: str, index: int) -> UnifiedSample:
    sentence = first_present(record, ["sentence", "text", "headline", "body"], default="")
    target = first_present(record, ["target", "aspect", "company"], default="")
    if target:
        sentence = f"Target/aspect: {target}. Text: {sentence}"
    return make_label_sample(
        id=str(first_present(record, ["id", "sentence_id"], default=f"fiqa_{source_split}_{index:06d}")),
        dataset=DATASET,
        task_category=CATEGORY,
        sentence=str(sentence),
        gold_answer=_score_or_label(record),
        split=split,
        metadata={"source_split": source_split},
    )


def _records(dataset: Any, split_names: list[str]) -> list[Mapping[str, Any]]:
    rows: list[Mapping[str, Any]] = []
    for split_name in split_names:
        if split_name in dataset:
            rows.extend(list(dataset[split_name]))
    return rows


def load_fiqa(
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

    dataset = try_load_hf_dataset(
        ("ChanceFocus/fiqa-sentiment-classification", tuple(), {}),
        ("pauri32/fiqa-2018", tuple(), {}),
        ("fiqa", tuple(), {}),
    )
    calibration_records = _records(dataset, ["train", "validation", "valid", "val"])
    test_records = _records(dataset, ["test"])
    if not calibration_records or not test_records:
        raise DatasetLoadError("FiQA-SA requires train/validation calibration records and test records. Provide local UnifiedSample JSONL as fallback.")

    calibration = [record_to_sample(row, source_split="train_valid", split="calibration", index=index) for index, row in enumerate(calibration_records)]
    test = [record_to_sample(row, source_split="test", split="test", index=index) for index, row in enumerate(test_records)]
    if limit is not None:
        calibration = calibration[:limit]
        test = test[:limit]
    return DatasetSplit(calibration=calibration, test=test)
