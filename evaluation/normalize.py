"""Text, label, and numeric normalization helpers."""

from __future__ import annotations

import re
import string
from dataclasses import dataclass


LABEL_ALIASES = {
    "pos": "positive",
    "positive": "positive",
    "bullish": "positive",
    "neg": "negative",
    "negative": "negative",
    "bearish": "negative",
    "neu": "neutral",
    "neutral": "neutral",
    "mixed": "neutral",
}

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

NUMBER_RE = re.compile(
    r"(?P<paren>\()?\s*(?P<number>[-+]?(?:\d[\d,]*\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(?P<suffix>%|percent|percentage|thousand|million|billion|mn|bn|[kmb])?\s*(?(paren)\))",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedNumber:
    value: float
    is_percent: bool = False
    raw: str = ""


def normalize_text(value: object) -> str:
    text = "" if value is None else str(value)
    text = text.lower().strip()
    text = text.replace("percentage", "percent").replace("%", " percent ")
    text = re.sub(r"(?<=\d),(?=\d)", "", text)

    allowed = set(string.ascii_lowercase + string.digits + ".- ")
    cleaned = []
    for char in text:
        if char in allowed:
            cleaned.append(char)
        else:
            cleaned.append(" ")
    normalized = "".join(cleaned)
    normalized = re.sub(r"\.(?!\d)", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def normalize_label(value: object) -> str:
    text = normalize_text(value)
    if text in LABEL_ALIASES:
        return LABEL_ALIASES[text]
    for token in text.split():
        if token in LABEL_ALIASES:
            return LABEL_ALIASES[token]
    return text


def parse_number_matches(value: object) -> list[ParsedNumber]:
    text = "" if value is None else str(value)
    parsed: list[ParsedNumber] = []
    for match in NUMBER_RE.finditer(text):
        raw_number = match.group("number")
        suffix = (match.group("suffix") or "").lower()
        raw = match.group(0).strip()
        try:
            number = float(raw_number.replace(",", ""))
        except ValueError:
            continue
        if match.group("paren") and number > 0:
            number = -number

        is_percent = suffix in {"%", "percent", "percentage"}
        if suffix in SCALE_FACTORS:
            number *= SCALE_FACTORS[suffix]
        parsed.append(ParsedNumber(value=number, is_percent=is_percent, raw=raw))
    return parsed


def extract_numbers(value: object) -> list[float]:
    return [item.value for item in parse_number_matches(value)]


def parse_percent_or_number(value: object) -> list[float]:
    return extract_numbers(value)
