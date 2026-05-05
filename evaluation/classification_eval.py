"""Classification metrics for financial sentiment tasks."""

from __future__ import annotations

from collections import Counter
from typing import Any, Iterable

from evaluation.normalize import normalize_label


ALLOWED_SENTIMENT_LABELS = ["positive", "negative", "neutral"]


def fiqa_score_to_label(score: object) -> str:
    value = float(score)
    if value > 0.1:
        return "positive"
    if value < -0.1:
        return "negative"
    return "neutral"


def classification_score(prediction: object, gold: object, *, gold_is_fiqa_score: bool = False) -> tuple[float, dict[str, Any]]:
    pred_label = normalize_label(prediction)
    gold_label = fiqa_score_to_label(gold) if gold_is_fiqa_score else normalize_label(gold)
    valid_prediction = pred_label in ALLOWED_SENTIMENT_LABELS
    matched = valid_prediction and pred_label == gold_label
    return (100.0 if matched else 0.0), {
        "pred_label": pred_label,
        "gold_label": gold_label,
        "valid_prediction": valid_prediction,
        "label_match": matched,
    }


def classification_metrics(
    predictions: Iterable[object],
    golds: Iterable[object],
    *,
    labels: list[str] | None = None,
) -> dict[str, Any]:
    label_order = labels or ALLOWED_SENTIMENT_LABELS
    pred_labels = [normalize_label(item) for item in predictions]
    gold_labels = [normalize_label(item) for item in golds]
    total = len(gold_labels)
    correct = sum(1 for pred, gold in zip(pred_labels, gold_labels) if pred == gold)

    per_class: dict[str, dict[str, float]] = {}
    f1s = []
    for label in label_order:
        tp = sum(1 for pred, gold in zip(pred_labels, gold_labels) if pred == label and gold == label)
        fp = sum(1 for pred, gold in zip(pred_labels, gold_labels) if pred == label and gold != label)
        fn = sum(1 for pred, gold in zip(pred_labels, gold_labels) if pred != label and gold == label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        f1s.append(f1)
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": float(Counter(gold_labels)[label])}

    return {
        "accuracy": correct / total if total else 0.0,
        "macro_f1": sum(f1s) / len(f1s) if f1s else 0.0,
        "per_class": per_class,
        "n": total,
    }
