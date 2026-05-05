"""FinQA dataset adapter."""

from __future__ import annotations

from typing import Any, Mapping

from common.types import UnifiedSample, make_unified_sample
from data_adapters.base import DatasetLoadError, DatasetSplit, deterministic_sample, truncate_for_dry_run
from data_adapters.common import first_present, join_context, load_unified_split_from_local, try_load_hf_dataset


DATASET = "FinQA"
CATEGORY = "financial_numeric_qa"


def fixture_samples(limit: int | None = None) -> DatasetSplit:
    calibration = [
        make_unified_sample(
            id="finqa_fixture_calibration_001",
            dataset=DATASET,
            task_category=CATEGORY,
            context="Revenue was 100 in 2019 and 125 in 2020.",
            question="What was the percentage change in revenue from 2019 to 2020?",
            gold_answer="25%",
            answer_type="number",
            split="calibration",
            metadata={"fixture": True},
        ),
        make_unified_sample(
            id="finqa_fixture_calibration_002",
            dataset=DATASET,
            task_category=CATEGORY,
            context="Operating income was 1.2 million dollars.",
            question="What was operating income?",
            gold_answer="1.2 million",
            answer_type="number",
            split="calibration",
            metadata={"fixture": True},
        ),
    ]
    test = [
        make_unified_sample(
            id="finqa_fixture_test_001",
            dataset=DATASET,
            task_category=CATEGORY,
            context="Assets increased from 200 to 220.",
            question="What was the increase in assets?",
            gold_answer="20",
            answer_type="number",
            split="test",
            metadata={"fixture": True},
        ),
        make_unified_sample(
            id="finqa_fixture_test_002",
            dataset=DATASET,
            task_category=CATEGORY,
            context="The company reported margin of 12.5 percent.",
            question="What margin did the company report?",
            gold_answer="12.5%",
            answer_type="number",
            split="test",
            metadata={"fixture": True},
        ),
    ]
    return DatasetSplit(truncate_for_dry_run(calibration, limit), truncate_for_dry_run(test, limit))


def record_to_sample(record: Mapping[str, Any], *, source_split: str, split: str, index: int) -> UnifiedSample:
    qa = record.get("qa") if isinstance(record.get("qa"), dict) else {}
    question = first_present(record, ["question", "query"], default=qa.get("question", ""))
    answer = first_present(record, ["answer", "gold_answer", "exe_ans"], default=qa.get("answer", qa.get("exe_ans", "")))
    context = join_context(
        first_present(record, ["pre_text", "paragraph", "text", "context"], default=""),
        first_present(record, ["table", "table_ori", "table_text"], default=""),
        first_present(record, ["post_text"], default=""),
    )
    sample_id = first_present(record, ["id", "uid", "example_id"], default=f"finqa_{source_split}_{index:06d}")
    return make_unified_sample(
        id=str(sample_id),
        dataset=DATASET,
        task_category=CATEGORY,
        context=context,
        question=str(question),
        gold_answer=answer,
        gold_evidence=[],
        answer_type="number",
        allowed_labels=[],
        metadata={"source_split": source_split},
        split=split,
    )


def _dataset_records(dataset: Any, split_name: str) -> list[Mapping[str, Any]]:
    if split_name in dataset:
        return list(dataset[split_name])
    aliases = {"dev": ["validation", "val"], "train": ["train"]}
    for alias in aliases.get(split_name, []):
        if alias in dataset:
            return list(dataset[alias])
    return []


def load_finqa(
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

    sampling = config.get("sampling", {}).get("finqa", {})
    seed = int(config.get("seed", 42))
    calibration_n = int(sampling.get("calibration_n", 500))
    test_n = int(sampling.get("test_n", 500))
    dataset = try_load_hf_dataset(
        ("ibm/finqa", tuple(), {}),
        ("finqa", tuple(), {}),
    )

    train_records = _dataset_records(dataset, "train")
    dev_records = _dataset_records(dataset, "dev")
    if not train_records or not dev_records:
        raise DatasetLoadError("FinQA requires train and dev/validation splits. Provide local UnifiedSample JSONL as fallback.")

    calibration = [
        record_to_sample(row, source_split="train", split="calibration", index=index)
        for index, row in enumerate(deterministic_sample(train_records, calibration_n, seed))
    ]
    test = [
        record_to_sample(row, source_split="dev", split="test", index=index)
        for index, row in enumerate(deterministic_sample(dev_records, test_n, seed))
    ]
    return DatasetSplit(calibration=calibration, test=test)
