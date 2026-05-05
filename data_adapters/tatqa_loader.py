"""TAT-QA dataset adapter."""

from __future__ import annotations

import json
from typing import Any, Mapping

from common.types import UnifiedSample, make_unified_sample
from data_adapters.base import DatasetLoadError, DatasetSplit, deterministic_sample, truncate_for_dry_run
from data_adapters.common import first_present, join_context, load_unified_split_from_local, stringify_value, try_load_hf_dataset


DATASET = "TAT-QA"
CATEGORY = "table_text_qa"


def fixture_samples(limit: int | None = None) -> DatasetSplit:
    calibration = [
        make_unified_sample(
            id="tatqa_fixture_calibration_001",
            dataset=DATASET,
            task_category=CATEGORY,
            context="Table: 2020 revenue 125, 2019 revenue 100.",
            question="What was 2020 revenue?",
            gold_answer="125",
            answer_type="number",
            split="calibration",
            metadata={"fixture": True},
        ),
        make_unified_sample(
            id="tatqa_fixture_calibration_002",
            dataset=DATASET,
            task_category=CATEGORY,
            context="The filing states net income improved year over year.",
            question="What improved year over year?",
            gold_answer="net income",
            answer_type="text",
            split="calibration",
            metadata={"fixture": True},
        ),
    ]
    test = [
        make_unified_sample(
            id="tatqa_fixture_test_001",
            dataset=DATASET,
            task_category=CATEGORY,
            context="Table: cash flow was 1.2 million.",
            question="What was cash flow?",
            gold_answer="1200000",
            answer_type="number",
            split="test",
            metadata={"fixture": True},
        ),
        make_unified_sample(
            id="tatqa_fixture_test_002",
            dataset=DATASET,
            task_category=CATEGORY,
            context="Paragraph: Gross margin declined due to higher input costs.",
            question="What declined?",
            gold_answer="gross margin",
            answer_type="text",
            split="test",
            metadata={"fixture": True},
        ),
    ]
    return DatasetSplit(truncate_for_dry_run(calibration, limit), truncate_for_dry_run(test, limit))


def _records_from_dataset(dataset: Any, split_name: str) -> list[Mapping[str, Any]]:
    if split_name in dataset:
        return list(dataset[split_name])
    for alias in (["validation", "dev", "val"] if split_name == "dev" else ["train"]):
        if alias in dataset:
            return list(dataset[alias])
    return []


def _load_raw_tatqa_records() -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    try:
        from huggingface_hub import hf_hub_download
    except ImportError as exc:
        raise DatasetLoadError("The `huggingface_hub` package is required for raw TAT-QA fallback loading.") from exc

    def load_file(filename: str) -> list[Mapping[str, Any]]:
        path = hf_hub_download(repo_id="next-tat/TAT-QA", filename=filename, repo_type="dataset")
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, list):
            raise DatasetLoadError(f"TAT-QA raw file {filename} did not contain a list.")
        return data

    return load_file("tatqa_dataset_train.json"), load_file("tatqa_dataset_dev.json")


def _expand_records(records: list[Mapping[str, Any]], source_split: str, split: str) -> list[UnifiedSample]:
    samples: list[UnifiedSample] = []
    for record_index, record in enumerate(records):
        questions = record.get("questions")
        if isinstance(questions, list):
            for question_index, question_record in enumerate(questions):
                if not isinstance(question_record, Mapping):
                    continue
                samples.append(_single_record_to_sample(record, question_record, source_split, split, record_index, question_index))
        else:
            samples.append(_single_record_to_sample(record, record, source_split, split, record_index, 0))
    return samples


def _single_record_to_sample(
    parent: Mapping[str, Any],
    question_record: Mapping[str, Any],
    source_split: str,
    split: str,
    record_index: int,
    question_index: int,
) -> UnifiedSample:
    question = first_present(question_record, ["question", "query"], default="")
    answer = first_present(question_record, ["answer", "gold_answer", "answer_from"], default="")
    if isinstance(answer, list):
        answer = answer[0] if answer else ""
    context = join_context(
        first_present(parent, ["paragraphs", "paragraph", "text", "context"], default=""),
        first_present(parent, ["tables", "table", "table_text"], default=""),
        first_present(question_record, ["context"], default=""),
    )
    sample_id = first_present(
        question_record,
        ["uid", "id", "question_id"],
        default=f"tatqa_{source_split}_{record_index:06d}_{question_index:03d}",
    )
    answer_type = "number" if any(char.isdigit() for char in stringify_value(answer)) else "text"
    return make_unified_sample(
        id=str(sample_id),
        dataset=DATASET,
        task_category=CATEGORY,
        context=context,
        question=str(question),
        gold_answer=answer,
        answer_type=answer_type,
        split=split,
        metadata={"source_split": source_split},
    )


def load_tatqa(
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

    sampling = config.get("sampling", {}).get("tatqa", {})
    seed = int(config.get("seed", 42))
    calibration_n = int(sampling.get("calibration_n", 500))
    test_n = int(sampling.get("test_n", 500))
    try:
        dataset = try_load_hf_dataset(
            ("next-tat/TAT-QA", tuple(), {}),
            ("tat_qa", tuple(), {}),
            ("TAT-QA", tuple(), {}),
        )
        train_records = _records_from_dataset(dataset, "train")
        dev_records = _records_from_dataset(dataset, "dev")
    except DatasetLoadError:
        train_records, dev_records = _load_raw_tatqa_records()
    if not train_records or not dev_records:
        raise DatasetLoadError("TAT-QA requires train and dev/validation splits. Provide local UnifiedSample JSONL as fallback.")

    calibration = deterministic_sample(_expand_records(train_records, "train", "calibration"), calibration_n, seed)
    test = deterministic_sample(_expand_records(dev_records, "dev", "test"), test_n, seed)
    return DatasetSplit(calibration=calibration, test=test)
