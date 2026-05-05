"""Dataset-aware evaluation dispatch and summary helpers."""

from __future__ import annotations

from typing import Any, Mapping

from common.types import UnifiedSample
from evaluation.classification_eval import classification_score
from evaluation.financebench_eval import financebench_score
from evaluation.numeric_eval import numeric_match, numeric_score
from evaluation.text_eval import normalized_exact_match, token_f1


def clamp_0_100(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def evaluate_answer(prediction: object, sample: UnifiedSample | Mapping[str, Any]) -> dict[str, Any]:
    task_category = str(sample["task_category"])
    dataset = str(sample["dataset"])
    gold = sample.get("gold_answer")
    evidence = list(sample.get("gold_evidence", []))

    if task_category in {"sentiment_cls", "aspect_sentiment_cls"}:
        score, details = classification_score(
            prediction,
            gold,
            gold_is_fiqa_score=(task_category == "aspect_sentiment_cls" and not isinstance(gold, str)),
        )
        metric = "accuracy"
    elif task_category == "financial_numeric_qa":
        score, details = numeric_score(prediction, gold)
        metric = "numeric_accuracy"
    elif task_category == "table_text_qa":
        if numeric_match(prediction, gold):
            score, details = numeric_score(prediction, gold)
            details["text_f1"] = token_f1(prediction, gold)
            metric = "numeric_or_text_score"
        elif normalized_exact_match(prediction, gold):
            score = 100.0
            details = {"exact_match": True, "text_f1": 1.0}
            metric = "numeric_or_text_score"
        else:
            f1 = token_f1(prediction, gold)
            score = f1 * 100.0
            details = {"exact_match": False, "numeric_match": False, "text_f1": f1}
            metric = "token_f1"
    elif task_category == "open_book_filing_qa" or dataset.lower() == "financebench":
        score, details = financebench_score(prediction, gold, evidence)
        metric = "financebench_auxiliary_score"
    else:
        f1 = token_f1(prediction, gold)
        score = f1 * 100.0
        details = {"text_f1": f1}
        metric = "token_f1"

    return {
        "score": clamp_0_100(score),
        "metric": metric,
        "details": details,
    }
