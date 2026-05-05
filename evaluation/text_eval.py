"""Text exact match and token F1 utilities."""

from __future__ import annotations

from collections import Counter

from evaluation.normalize import normalize_text


def normalized_exact_match(prediction: object, gold: object) -> bool:
    return normalize_text(prediction) == normalize_text(gold)


def tokenize(value: object) -> list[str]:
    normalized = normalize_text(value)
    return [token for token in normalized.split() if token]


def token_f1(prediction: object, gold: object) -> float:
    pred_tokens = tokenize(prediction)
    gold_tokens = tokenize(gold)
    if not pred_tokens and not gold_tokens:
        return 1.0
    if not pred_tokens or not gold_tokens:
        return 0.0

    overlap = Counter(pred_tokens) & Counter(gold_tokens)
    common = sum(overlap.values())
    if common == 0:
        return 0.0
    precision = common / len(pred_tokens)
    recall = common / len(gold_tokens)
    return 2 * precision * recall / (precision + recall)
