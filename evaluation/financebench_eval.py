"""Auxiliary FinanceBench hybrid evaluator."""

from __future__ import annotations

from typing import Any

from evaluation.normalize import normalize_text, parse_number_matches
from evaluation.numeric_eval import numeric_match
from evaluation.text_eval import token_f1


def evidence_overlap(prediction: object, evidence: list[str]) -> float:
    if not evidence:
        return 0.0
    pred = normalize_text(prediction)
    if not pred:
        return 0.0

    scores = []
    for item in evidence:
        evidence_text = normalize_text(item)
        if not evidence_text:
            continue
        if evidence_text in pred:
            scores.append(1.0)
            continue
        evidence_tokens = set(evidence_text.split())
        pred_tokens = set(pred.split())
        if not evidence_tokens:
            scores.append(0.0)
        else:
            scores.append(len(evidence_tokens & pred_tokens) / len(evidence_tokens))
    return max(scores) if scores else 0.0


def financebench_score(prediction: object, gold: object, evidence: list[str] | None = None) -> tuple[float, dict[str, Any]]:
    evidence = evidence or []
    has_gold_number = bool(parse_number_matches(gold))
    matched_number = numeric_match(prediction, gold) if has_gold_number else False
    f1 = token_f1(prediction, gold)
    overlap = evidence_overlap(prediction, evidence)
    if matched_number:
        score = 100.0
    else:
        score = 0.7 * f1 * 100.0 + 0.3 * overlap * 100.0
    return max(0.0, min(100.0, score)), {
        "has_gold_number": has_gold_number,
        "numeric_match": matched_number,
        "token_f1": f1,
        "evidence_overlap": overlap,
    }
