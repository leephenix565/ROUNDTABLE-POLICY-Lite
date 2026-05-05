"""Aggregation primitives and prompt rendering."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any, Mapping

from agents.json_utils import coerce_confidence
from agents.role_prompts import ROLES
from common.types import MethodPrediction, RoleOutput
from evaluation.normalize import normalize_label
from roundtable.reliability import ReliabilityTable


CLASSIFICATION_CATEGORIES = {"sentiment_cls", "aspect_sentiment_cls"}
QA_CATEGORIES = {"financial_numeric_qa", "table_text_qa", "open_book_filing_qa"}
ALLOWED_METHODS = ["single_best_role", "unweighted_aggregator", "self_confidence_weighted", "roundtable_lite"]


def is_classification(task_category: str) -> bool:
    return task_category in CLASSIFICATION_CATEGORIES


def normalize_prediction(raw: Mapping[str, Any], *, method: str) -> MethodPrediction:
    used_roles = raw.get("used_roles", [])
    risk_flags = raw.get("risk_flags", [])
    return {
        "method": str(raw.get("method") or method),
        "final_answer": str(raw.get("final_answer", "")).strip(),
        "aggregation_summary": str(raw.get("aggregation_summary", "")),
        "used_roles": [str(role) for role in used_roles] if isinstance(used_roles, list) else [str(used_roles)],
        "risk_flags": [str(flag) for flag in risk_flags] if isinstance(risk_flags, list) else [str(risk_flags)],
        "metadata": dict(raw.get("metadata", {})) if isinstance(raw.get("metadata", {}), dict) else {},
    }


def role_order_index(role: str) -> int:
    return ROLES.index(role) if role in ROLES else len(ROLES)


def _label_votes(role_outputs: Mapping[str, RoleOutput]) -> dict[str, list[tuple[str, RoleOutput]]]:
    votes: dict[str, list[tuple[str, RoleOutput]]] = defaultdict(list)
    for role, output in role_outputs.items():
        label = normalize_label(output.get("final_answer", ""))
        if label in {"positive", "negative", "neutral"}:
            votes[label].append((role, output))
    return votes


def _earliest_role_index(voters: list[tuple[str, RoleOutput]]) -> int:
    if not voters:
        return len(ROLES)
    return min(role_order_index(role) for role, _ in voters)


def majority_vote(role_outputs: Mapping[str, RoleOutput], *, method: str = "unweighted_aggregator") -> MethodPrediction:
    votes = _label_votes(role_outputs)
    if not votes:
        return normalize_prediction(
            {
                "method": method,
                "final_answer": "",
                "aggregation_summary": "No valid label votes were available.",
                "used_roles": list(role_outputs),
                "risk_flags": ["no_valid_label_votes"],
            },
            method=method,
        )

    def key(label: str) -> tuple[float, float, int]:
        voters = votes[label]
        avg_conf = sum(coerce_confidence(output.get("self_confidence")) for _, output in voters) / len(voters)
        return (len(voters), avg_conf, -_earliest_role_index(voters))

    label = max(sorted(votes), key=key)
    return normalize_prediction(
        {
            "method": method,
            "final_answer": label,
            "aggregation_summary": "Selected by unweighted majority vote with deterministic confidence and role-order tie-breaks.",
            "used_roles": [role for role, _ in votes[label]],
            "risk_flags": [],
        },
        method=method,
    )


def self_confidence_vote(role_outputs: Mapping[str, RoleOutput]) -> MethodPrediction:
    votes = _label_votes(role_outputs)
    if not votes:
        return majority_vote(role_outputs, method="self_confidence_weighted")

    def key(label: str) -> tuple[float, int, int]:
        voters = votes[label]
        weight = sum(coerce_confidence(output.get("self_confidence")) for _, output in voters)
        return (weight, len(voters), -_earliest_role_index(voters))

    label = max(sorted(votes), key=key)
    return normalize_prediction(
        {
            "method": "self_confidence_weighted",
            "final_answer": label,
            "aggregation_summary": "Selected by summed role self-confidence with deterministic tie-breaks.",
            "used_roles": [role for role, _ in votes[label]],
            "risk_flags": [],
        },
        method="self_confidence_weighted",
    )


def reliability_weighted_vote(
    role_outputs: Mapping[str, RoleOutput],
    reliability_table: ReliabilityTable,
    task_category: str,
) -> MethodPrediction:
    votes = _label_votes(role_outputs)
    if not votes:
        return majority_vote(role_outputs, method="roundtable_lite")

    def key(label: str) -> tuple[float, int, int]:
        voters = votes[label]
        weight = sum(reliability_table.effective(role, task_category) for role, _ in voters)
        return (weight, len(voters), -_earliest_role_index(voters))

    label = max(sorted(votes), key=key)
    return normalize_prediction(
        {
            "method": "roundtable_lite",
            "final_answer": label,
            "aggregation_summary": "Selected by summed effective historical reliability with deterministic tie-breaks.",
            "used_roles": [role for role, _ in votes[label]],
            "risk_flags": [],
        },
        method="roundtable_lite",
    )


def role_outputs_json(role_outputs: Mapping[str, RoleOutput]) -> str:
    ordered = [role_outputs[role] for role in sorted(role_outputs, key=role_order_index)]
    return json.dumps(ordered, ensure_ascii=False, indent=2, sort_keys=True)


def render_aggregator_prompt(
    *,
    method: str,
    sample: Mapping[str, Any],
    role_outputs: Mapping[str, RoleOutput],
    reliability_table: ReliabilityTable | None = None,
) -> tuple[str, str]:
    if method not in ALLOWED_METHODS:
        raise ValueError(f"Unknown method: {method}")
    if method == "single_best_role":
        raise ValueError("single_best_role does not use an aggregator prompt")

    base_system = """You are the final aggregator in Finance ROUNDTABLE POLICY Lite.
You receive a financial QA task and role-agent outputs.
Use only the provided context and role outputs.
Return strict JSON only.
Do not include markdown fences."""

    extra = ""
    if method == "roundtable_lite":
        base_system = """You are the final aggregator in Finance ROUNDTABLE POLICY Lite.
You receive a financial QA task, role-agent outputs, and a reliability ranking for the current task category.
Use the reliability scores to decide which roles deserve more trust.
Do not follow majority opinion blindly.
Do not trust a high-confidence answer from a historically weak role over a historically reliable role without strong evidence.
Use only the provided context and role outputs.
Return strict JSON only.
Do not include markdown fences."""
        if reliability_table is None:
            raise ValueError("roundtable_lite requires a reliability table")
        ranking = reliability_table.ranking(list(role_outputs), str(sample["task_category"]))
        extra = f"\nReliability ranking for this task category:\n{json.dumps(ranking, ensure_ascii=False, indent=2)}\n"
    elif method == "unweighted_aggregator":
        extra = "\nNo historical reliability information is available. Synthesize the best answer from all role outputs using only content quality and consistency.\n"
    elif method == "self_confidence_weighted":
        confidences = {role: output.get("self_confidence", 0.0) for role, output in role_outputs.items()}
        extra = (
            "\nRole self-confidence values:\n"
            f"{json.dumps(confidences, ensure_ascii=False, indent=2, sort_keys=True)}\n"
            "Use these self-confidence values as the only weighting signal.\n"
            "Do not use historical reliability.\n"
        )

    user_prompt = f"""Task category: {sample["task_category"]}
Dataset: {sample["dataset"]}

Context:
{sample["context"]}

Question:
{sample["question"]}
{extra}
Role outputs:
{role_outputs_json(role_outputs)}

Return strict JSON:
{{
  "method": "{method}",
  "final_answer": "...",
  "aggregation_summary": "Briefly explain which roles were trusted and why.",
  "used_roles": ["..."],
  "risk_flags": ["..."]
}}

Requirements:
- For numeric QA, final_answer must include the final number and unit if relevant.
- For open-book QA, final_answer must be concise and evidence-grounded.
- Use only the supplied context and role outputs."""
    return base_system, user_prompt
