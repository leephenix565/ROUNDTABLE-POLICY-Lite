"""Objective-answer canonicalization for deterministic QA aggregation."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Mapping

from evaluation.normalize import normalize_text
from evaluation.numeric_eval import ABS_TOL, REL_TOL


SCALE_FACTORS = {
    "thousand": 1_000.0,
    "k": 1_000.0,
    "million": 1_000_000.0,
    "mn": 1_000_000.0,
    "m": 1_000_000.0,
    "billion": 1_000_000_000.0,
    "bn": 1_000_000_000.0,
    "b": 1_000_000_000.0,
}

EMPTY_VALUES = {"", "n/a", "na", "none", "null", "unknown", "not available"}
YES_VALUES = {"yes", "y", "true"}
NO_VALUES = {"no", "n", "false"}

NUMBER_RE = re.compile(
    r"(?P<paren>\()?\s*(?:[$\u00a3\u20ac\u00a5])?\s*"
    r"(?P<number>[-+]?(?:\d[\d,]*\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)"
    r"\s*(?P<suffix>%|percent|percentage|basis\s+points?|bps|bp|thousand|million|billion|mn|bn|[kmb])?"
    r"\s*(?(paren)\))",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ObjectiveNumber:
    value: float
    is_percent: bool = False
    raw: str = ""


@dataclass(frozen=True)
class CanonicalAnswer:
    canonical_type: str
    canonical_value: Any
    display_answer: str
    parse_success: bool
    warnings: tuple[str, ...] = ()


def _clean_display(value: object) -> str:
    text = "" if value is None else str(value)
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"^(answer|final answer|the answer is)\s*[:\-]?\s*", "", text, flags=re.IGNORECASE)
    return text.strip().strip("\"'")


def parse_objective_numbers(value: object) -> list[ObjectiveNumber]:
    text = "" if value is None else str(value)
    parsed: list[ObjectiveNumber] = []
    for match in NUMBER_RE.finditer(text):
        raw_number = match.group("number")
        suffix = re.sub(r"\s+", " ", (match.group("suffix") or "").lower().strip())
        raw = match.group(0).strip()
        try:
            number = float(raw_number.replace(",", ""))
        except ValueError:
            continue
        if match.group("paren") and number > 0:
            number = -number

        is_percent = suffix in {"%", "percent", "percentage"}
        if suffix in {"bp", "bps", "basis point", "basis points"}:
            number = number / 100.0
            is_percent = True
        elif suffix in SCALE_FACTORS:
            number *= SCALE_FACTORS[suffix]
        parsed.append(ObjectiveNumber(value=number, is_percent=is_percent, raw=raw))
    return parsed


def _numeric_candidates(number: ObjectiveNumber, *, other_is_percent: bool) -> list[float]:
    values = [number.value]
    if number.is_percent and not other_is_percent:
        values.append(number.value / 100.0)
    if not number.is_percent and other_is_percent:
        values.append(number.value * 100.0)
    return values


def objective_numbers_equivalent(left: ObjectiveNumber, right: ObjectiveNumber) -> bool:
    left_values = _numeric_candidates(left, other_is_percent=right.is_percent)
    right_values = _numeric_candidates(right, other_is_percent=left.is_percent)
    for left_value in left_values:
        for right_value in right_values:
            if math.isclose(left_value, right_value, abs_tol=ABS_TOL, rel_tol=REL_TOL):
                return True
    return False


def _is_numeric_like(text: str, numbers: list[ObjectiveNumber]) -> bool:
    if not numbers:
        return False
    remainder = NUMBER_RE.sub(" ", text.lower())
    remainder = re.sub(r"[$\u00a3\u20ac\u00a5,%().+\-]", " ", remainder)
    allowed_words = {
        "percent",
        "percentage",
        "basis",
        "point",
        "points",
        "bp",
        "bps",
        "thousand",
        "million",
        "billion",
        "mn",
        "bn",
        "usd",
        "eur",
        "gbp",
        "dollars",
        "dollar",
        "pounds",
        "approximately",
        "about",
    }
    tokens = [token for token in normalize_text(remainder).split() if token]
    return all(token in allowed_words for token in tokens)


def _split_list_answer(text: str) -> list[str]:
    if "\n" in text or ";" in text or "|" in text:
        parts = re.split(r"\s*(?:\n|;|\|)\s*", text)
        return [part.strip() for part in parts if part.strip()]
    if not parse_objective_numbers(text) and re.search(r"\s+and\s+", text, flags=re.IGNORECASE):
        parts = re.split(r"\s+and\s+", text, flags=re.IGNORECASE)
        if len(parts) > 1:
            return [part.strip(" ,") for part in parts if part.strip(" ,")]
    return [text]


def _canonicalize_scalar(answer: object, sample: Mapping[str, Any] | None = None) -> CanonicalAnswer:
    display = _clean_display(answer)
    normalized = normalize_text(display)
    warnings: list[str] = []
    if normalized in EMPTY_VALUES:
        return CanonicalAnswer("empty", "", display, False, ("empty_answer",))

    if normalized in YES_VALUES:
        return CanonicalAnswer("text", "yes", "yes", True, ())
    if normalized in NO_VALUES:
        return CanonicalAnswer("text", "no", "no", True, ())

    answer_type = str((sample or {}).get("answer_type", "")).lower()
    numbers = parse_objective_numbers(display)
    if numbers and (answer_type != "text" or _is_numeric_like(display, numbers)):
        if len(numbers) == 1:
            return CanonicalAnswer("numeric", numbers[0], display or numbers[0].raw, True, ())
        warnings.append("multiple_numbers")
        return CanonicalAnswer("list", tuple(numbers), display, True, tuple(warnings))

    if normalized:
        return CanonicalAnswer("text", normalized, display, True, ())
    return CanonicalAnswer("empty", "", display, False, ("empty_after_normalization",))


def canonicalize_objective_answer(answer: object, sample: Mapping[str, Any] | None = None) -> CanonicalAnswer:
    display = _clean_display(answer)
    parts = _split_list_answer(display)
    if len(parts) > 1:
        items = tuple(_canonicalize_scalar(part, sample) for part in parts)
        if all(item.parse_success for item in items):
            value = tuple(item.canonical_value for item in items)
            return CanonicalAnswer("list", value, "; ".join(item.display_answer for item in items), True, ())
        return CanonicalAnswer("list", tuple(item.canonical_value for item in items), display, False, ("list_item_parse_failed",))
    return _canonicalize_scalar(display, sample)


def canonical_answers_equivalent(left: CanonicalAnswer, right: CanonicalAnswer) -> bool:
    if not left.parse_success or not right.parse_success:
        return False
    if left.canonical_type == "numeric" and right.canonical_type == "numeric":
        return objective_numbers_equivalent(left.canonical_value, right.canonical_value)
    if left.canonical_type == "text" and right.canonical_type == "text":
        return str(left.canonical_value) == str(right.canonical_value)
    if left.canonical_type == "list" and right.canonical_type == "list":
        left_values = list(left.canonical_value)
        right_values = list(right.canonical_value)
        if len(left_values) != len(right_values):
            return False
        for left_item, right_item in zip(left_values, right_values):
            if isinstance(left_item, ObjectiveNumber) and isinstance(right_item, ObjectiveNumber):
                if not objective_numbers_equivalent(left_item, right_item):
                    return False
            elif left_item != right_item:
                return False
        return True
    if left.canonical_type == "numeric" and right.canonical_type == "list" and len(right.canonical_value) == 1:
        only = right.canonical_value[0]
        return isinstance(only, ObjectiveNumber) and objective_numbers_equivalent(left.canonical_value, only)
    if right.canonical_type == "numeric" and left.canonical_type == "list" and len(left.canonical_value) == 1:
        only = left.canonical_value[0]
        return isinstance(only, ObjectiveNumber) and objective_numbers_equivalent(only, right.canonical_value)
    return False


def canonical_to_json(answer: CanonicalAnswer) -> dict[str, Any]:
    def convert(value: Any) -> Any:
        if isinstance(value, ObjectiveNumber):
            return {"value": value.value, "is_percent": value.is_percent, "raw": value.raw}
        if isinstance(value, tuple):
            return [convert(item) for item in value]
        return value

    return {
        "canonical_type": answer.canonical_type,
        "canonical_value": convert(answer.canonical_value),
        "display_answer": answer.display_answer,
        "parse_success": answer.parse_success,
        "warnings": list(answer.warnings),
    }
