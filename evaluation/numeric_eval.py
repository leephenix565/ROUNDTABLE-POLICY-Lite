"""Numeric answer evaluation."""

from __future__ import annotations

import math
from typing import Any

from evaluation.normalize import ParsedNumber, parse_number_matches


ABS_TOL = 1e-3
REL_TOL = 1e-3


def _close(a: float, b: float, abs_tol: float = ABS_TOL, rel_tol: float = REL_TOL) -> bool:
    return math.isclose(float(a), float(b), abs_tol=abs_tol, rel_tol=rel_tol)


def _candidate_values(number: ParsedNumber, *, other_is_percent: bool) -> list[float]:
    values = [number.value]
    if number.is_percent and not other_is_percent:
        values.append(number.value / 100.0)
    if not number.is_percent and other_is_percent:
        values.append(number.value * 100.0)
    return values


def numeric_match(prediction: object, gold: object, abs_tol: float = ABS_TOL, rel_tol: float = REL_TOL) -> bool:
    pred_numbers = parse_number_matches(prediction)
    gold_numbers = parse_number_matches(gold)
    if not pred_numbers or not gold_numbers:
        return False

    for pred in pred_numbers:
        for target in gold_numbers:
            pred_candidates = _candidate_values(pred, other_is_percent=target.is_percent)
            gold_candidates = _candidate_values(target, other_is_percent=pred.is_percent)
            for pred_value in pred_candidates:
                for gold_value in gold_candidates:
                    if _close(pred_value, gold_value, abs_tol=abs_tol, rel_tol=rel_tol):
                        return True
    return False


def numeric_score(prediction: object, gold: object) -> tuple[float, dict[str, Any]]:
    pred_numbers = parse_number_matches(prediction)
    gold_numbers = parse_number_matches(gold)
    matched = numeric_match(prediction, gold)
    details = {
        "pred_numbers": [item.value for item in pred_numbers],
        "gold_numbers": [item.value for item in gold_numbers],
        "pred_percent_flags": [item.is_percent for item in pred_numbers],
        "gold_percent_flags": [item.is_percent for item in gold_numbers],
        "numeric_match": matched,
    }
    return (100.0 if matched else 0.0), details
