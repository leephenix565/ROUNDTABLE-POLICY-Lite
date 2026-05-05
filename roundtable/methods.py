"""Public method runner for test-time aggregation."""

from __future__ import annotations

from typing import Any, Mapping

from agents.llm_client import LLMClient
from agents.json_utils import parse_json_object
from common.types import MethodPrediction, RoleOutput
from roundtable.aggregate import (
    is_classification,
    majority_vote,
    normalize_prediction,
    reliability_weighted_vote,
    render_aggregator_prompt,
    self_confidence_vote,
)
from roundtable.reliability import ReliabilityTable


def single_best_role(
    sample: Mapping[str, Any],
    role_outputs: Mapping[str, RoleOutput],
    reliability_table: ReliabilityTable,
) -> MethodPrediction:
    roles = list(role_outputs)
    best = reliability_table.best_role(roles, str(sample["task_category"])) if roles else ""
    output = role_outputs.get(best)
    return normalize_prediction(
        {
            "method": "single_best_role",
            "final_answer": output.get("final_answer", "") if output else "",
            "aggregation_summary": f"Selected role `{best}` by highest effective reliability for the task category.",
            "used_roles": [best] if best else [],
            "risk_flags": [] if output else ["missing_best_role_output"],
            "metadata": {"selected_role": best},
        },
        method="single_best_role",
    )


class MethodRunner:
    def __init__(self, config: dict[str, Any], llm_client: LLMClient | None = None, *, mock_mode: bool | None = None) -> None:
        self.config = config
        self.llm_client = llm_client or LLMClient(config, mock_mode=mock_mode, phase="aggregator")
        self.aggregator_max_tokens = int(config.get("model", {}).get("aggregator_max_tokens", 1024))

    def run(
        self,
        method: str,
        sample: Mapping[str, Any],
        role_outputs: Mapping[str, RoleOutput],
        reliability_table: ReliabilityTable,
    ) -> MethodPrediction:
        task_category = str(sample["task_category"])
        if method == "single_best_role":
            return single_best_role(sample, role_outputs, reliability_table)

        if is_classification(task_category):
            if method == "unweighted_aggregator":
                return majority_vote(role_outputs)
            if method == "self_confidence_weighted":
                return self_confidence_vote(role_outputs)
            if method == "roundtable_lite":
                return reliability_weighted_vote(role_outputs, reliability_table, task_category)

        if method not in {"unweighted_aggregator", "self_confidence_weighted", "roundtable_lite"}:
            raise ValueError(f"Unknown method: {method}")

        system_prompt, user_prompt = render_aggregator_prompt(
            method=method,
            sample=sample,
            role_outputs=role_outputs,
            reliability_table=reliability_table,
        )
        raw = self.llm_client.chat_json(
            system_prompt,
            user_prompt,
            self.aggregator_max_tokens,
            cache_key_extra={
                "kind": "aggregator",
                "method": method,
                "sample_id": sample["id"],
                "task_category": sample["task_category"],
            },
        )
        parsed = parse_json_object(raw) if isinstance(raw, str) else raw
        prediction = normalize_prediction(parsed, method=method)
        prediction.setdefault("metadata", {})
        prediction["metadata"].update(
            {
                "sample_id": sample["id"],
                "dataset": sample["dataset"],
                "llm_usage": dict(self.llm_client.last_call_info),
            }
        )
        return prediction
