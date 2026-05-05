"""Shared typed schemas and lightweight validation."""

from __future__ import annotations

from typing import Any, Literal, Mapping, NotRequired, TypedDict


TaskCategory = Literal[
    "financial_numeric_qa",
    "table_text_qa",
    "open_book_filing_qa",
    "sentiment_cls",
    "aspect_sentiment_cls",
]

AnswerType = Literal["number", "text", "label", "mixed"]
SplitName = Literal["calibration", "test"]

ALLOWED_LABELS = ["positive", "negative", "neutral"]
TASK_CATEGORIES = {
    "financial_numeric_qa",
    "table_text_qa",
    "open_book_filing_qa",
    "sentiment_cls",
    "aspect_sentiment_cls",
}
ANSWER_TYPES = {"number", "text", "label", "mixed"}
SPLITS = {"calibration", "test"}


class UnifiedSample(TypedDict):
    id: str
    dataset: str
    task_category: str
    context: str
    question: str
    gold_answer: str | float | int | None
    gold_evidence: list[str]
    answer_type: str
    allowed_labels: list[str]
    metadata: dict[str, Any]
    split: str


class RoleOutput(TypedDict):
    role: str
    task_category: str
    final_answer: str
    reasoning_summary: str
    evidence: list[str]
    assumptions: list[str]
    risk_flags: list[str]
    self_confidence: float
    metadata: NotRequired[dict[str, Any]]


class MethodPrediction(TypedDict):
    method: str
    final_answer: str
    aggregation_summary: str
    used_roles: list[str]
    risk_flags: list[str]
    metadata: NotRequired[dict[str, Any]]


REQUIRED_SAMPLE_FIELDS = {
    "id",
    "dataset",
    "task_category",
    "context",
    "question",
    "gold_answer",
    "gold_evidence",
    "answer_type",
    "allowed_labels",
    "metadata",
    "split",
}


def _ensure_str_list(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list")
    return [str(item) for item in value]


def validate_unified_sample(sample: Mapping[str, Any]) -> UnifiedSample:
    """Validate and normalize a unified sample dictionary."""

    missing = REQUIRED_SAMPLE_FIELDS.difference(sample)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"UnifiedSample missing required fields: {missing_str}")

    task_category = str(sample["task_category"])
    if task_category not in TASK_CATEGORIES:
        raise ValueError(f"Unknown task_category: {task_category}")

    answer_type = str(sample["answer_type"])
    if answer_type not in ANSWER_TYPES:
        raise ValueError(f"Unknown answer_type: {answer_type}")

    split = str(sample["split"])
    if split not in SPLITS:
        raise ValueError(f"Unknown split: {split}")

    metadata = sample["metadata"]
    if metadata is None:
        metadata = {}
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be a dict")

    normalized: UnifiedSample = {
        "id": str(sample["id"]),
        "dataset": str(sample["dataset"]),
        "task_category": task_category,
        "context": "" if sample["context"] is None else str(sample["context"]),
        "question": "" if sample["question"] is None else str(sample["question"]),
        "gold_answer": sample["gold_answer"],
        "gold_evidence": _ensure_str_list(sample["gold_evidence"], "gold_evidence"),
        "answer_type": answer_type,
        "allowed_labels": _ensure_str_list(sample["allowed_labels"], "allowed_labels"),
        "metadata": dict(metadata),
        "split": split,
    }
    return normalized


def make_unified_sample(
    *,
    id: str,
    dataset: str,
    task_category: str,
    context: str,
    question: str,
    gold_answer: str | float | int | None,
    split: str,
    answer_type: str = "mixed",
    gold_evidence: list[str] | None = None,
    allowed_labels: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> UnifiedSample:
    """Construct and validate a `UnifiedSample`."""

    return validate_unified_sample(
        {
            "id": id,
            "dataset": dataset,
            "task_category": task_category,
            "context": context,
            "question": question,
            "gold_answer": gold_answer,
            "gold_evidence": gold_evidence or [],
            "answer_type": answer_type,
            "allowed_labels": allowed_labels or [],
            "metadata": metadata or {},
            "split": split,
        }
    )
