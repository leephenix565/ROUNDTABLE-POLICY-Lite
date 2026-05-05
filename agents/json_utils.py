"""Robust JSON parsing and role-output normalization."""

from __future__ import annotations

import json
import re
from typing import Any, Mapping

from common.types import ALLOWED_LABELS, RoleOutput


FENCE_RE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE | re.MULTILINE)


def strip_markdown_fences(text: str) -> str:
    return FENCE_RE.sub("", text).strip()


def extract_first_json_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None

    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def fallback_json(reason: str, raw_text: str = "") -> dict[str, Any]:
    return {
        "final_answer": "",
        "reasoning_summary": "",
        "evidence": [],
        "assumptions": [],
        "risk_flags": [reason],
        "self_confidence": 0.0,
        "metadata": {"parse_failed": True, "raw_text_excerpt": raw_text[:500]},
    }


def parse_json_object(text: str, fallback: Mapping[str, Any] | None = None) -> dict[str, Any]:
    fallback_obj = dict(fallback or fallback_json("json_parse_failed", text))
    attempts = [text, strip_markdown_fences(text)]
    extracted = extract_first_json_object(text)
    if extracted is not None:
        attempts.append(extracted)

    for attempt in attempts:
        if not attempt or not attempt.strip():
            continue
        try:
            parsed = json.loads(attempt)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return fallback_obj


def coerce_confidence(value: Any) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, confidence))


def _str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def normalize_role_output(
    raw: Mapping[str, Any],
    *,
    role: str,
    task_category: str,
    allowed_labels: list[str] | None = None,
) -> RoleOutput:
    labels = allowed_labels or []
    final_answer = str(raw.get("final_answer", "")).strip()
    risk_flags = _str_list(raw.get("risk_flags"))

    if labels:
        normalized = final_answer.strip().lower()
        if normalized in labels:
            final_answer = normalized
        elif normalized in ALLOWED_LABELS and normalized not in labels:
            risk_flags.append(f"label_not_allowed:{normalized}")
            final_answer = normalized
        else:
            lowered = normalized
            matched = next((label for label in labels if label in lowered), None)
            if matched:
                final_answer = matched
                risk_flags.append("label_repaired_from_text")
            else:
                final_answer = ""
                risk_flags.append("invalid_label_output")

    output: RoleOutput = {
        "role": str(raw.get("role") or role),
        "task_category": str(raw.get("task_category") or task_category),
        "final_answer": final_answer,
        "reasoning_summary": str(raw.get("reasoning_summary", "")),
        "evidence": _str_list(raw.get("evidence")),
        "assumptions": _str_list(raw.get("assumptions")),
        "risk_flags": risk_flags,
        "self_confidence": coerce_confidence(raw.get("self_confidence")),
        "metadata": dict(raw.get("metadata", {})) if isinstance(raw.get("metadata", {}), dict) else {},
    }
    return output


def role_fallback_output(role: str, task_category: str, reason: str) -> RoleOutput:
    return normalize_role_output(
        {
            "role": role,
            "task_category": task_category,
            "final_answer": "",
            "reasoning_summary": "",
            "evidence": [],
            "assumptions": [],
            "risk_flags": [reason],
            "self_confidence": 0.0,
            "metadata": {"fallback": True},
        },
        role=role,
        task_category=task_category,
    )
