"""FinanceBench open-source sample adapter."""

from __future__ import annotations

from typing import Any, Mapping

from common.types import UnifiedSample, make_unified_sample
from data_adapters.base import DatasetLoadError, DatasetSplit, deterministic_sample, truncate_for_dry_run
from data_adapters.common import first_present, join_context, load_unified_split_from_local, stringify_value, try_load_hf_dataset


DATASET = "FinanceBench"
CATEGORY = "open_book_filing_qa"


def fixture_samples(limit: int | None = None) -> DatasetSplit:
    test = [
        make_unified_sample(
            id="financebench_fixture_test_001",
            dataset=DATASET,
            task_category=CATEGORY,
            context="The filing states revenue was $10 million in 2022.",
            question="What revenue did the company report in 2022?",
            gold_answer="$10 million",
            gold_evidence=["revenue was $10 million"],
            answer_type="mixed",
            split="test",
            metadata={"fixture": True},
        ),
        make_unified_sample(
            id="financebench_fixture_test_002",
            dataset=DATASET,
            task_category=CATEGORY,
            context="The annual report says the company operates three business segments.",
            question="How many business segments does the company operate?",
            gold_answer="three",
            gold_evidence=["operates three business segments"],
            answer_type="text",
            split="test",
            metadata={"fixture": True},
        ),
    ]
    return DatasetSplit(calibration=[], test=truncate_for_dry_run(test, limit))


def record_to_sample(record: Mapping[str, Any], *, index: int) -> UnifiedSample:
    question = first_present(record, ["question", "query"], default="")
    answer = first_present(record, ["answer", "gold_answer", "reference_answer"], default="")
    evidence = first_present(record, ["evidence", "gold_evidence", "evidence_text"], default=[])
    if isinstance(evidence, str):
        evidence_list = [evidence]
    elif isinstance(evidence, list):
        evidence_list = [stringify_value(item) for item in evidence]
    else:
        evidence_list = []
    context = join_context(
        first_present(record, ["context", "filing_text", "evidence_text"], default=""),
        evidence_list,
    )
    sample_id = first_present(record, ["id", "financebench_id", "question_id"], default=f"financebench_test_{index:06d}")
    answer_type = "number" if any(char.isdigit() for char in stringify_value(answer)) else "mixed"
    return make_unified_sample(
        id=str(sample_id),
        dataset=DATASET,
        task_category=CATEGORY,
        context=context,
        question=str(question),
        gold_answer=answer,
        gold_evidence=evidence_list,
        answer_type=answer_type,
        split="test",
        metadata={"source_split": "heldout"},
    )


def load_financebench(
    config: dict[str, Any],
    *,
    dry_run: bool = False,
    limit: int | None = None,
    local_path: str | None = None,
) -> DatasetSplit:
    if dry_run:
        return fixture_samples(limit)
    if local_path:
        loaded = load_unified_split_from_local(local_path)
        return DatasetSplit(calibration=[], test=loaded.test or loaded.calibration)

    sampling = config.get("sampling", {}).get("financebench", {})
    seed = int(config.get("seed", 42))
    heldout_n = int(sampling.get("heldout_n", 150))
    dataset = try_load_hf_dataset(
        ("PatronusAI/financebench", tuple(), {}),
        ("financebench", tuple(), {}),
    )
    records: list[Mapping[str, Any]] = []
    for split_name in ["train", "test", "validation", "dev"]:
        if split_name in dataset:
            records.extend(list(dataset[split_name]))
    if not records:
        raise DatasetLoadError("FinanceBench open sample was unavailable. Provide local UnifiedSample JSONL as fallback.")

    selected = deterministic_sample(records, heldout_n, seed)
    test = [record_to_sample(row, index=index) for index, row in enumerate(selected)]
    if len(test) < heldout_n:
        raise DatasetLoadError(f"FinanceBench has insufficient rows for heldout_n={heldout_n}; got {len(test)}.")
    return DatasetSplit(calibration=[], test=test)
