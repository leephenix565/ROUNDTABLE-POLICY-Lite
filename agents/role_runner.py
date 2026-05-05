"""Role execution wrapper."""

from __future__ import annotations

from typing import Any, Mapping

from agents.json_utils import normalize_role_output, role_fallback_output
from agents.llm_client import LLMClient
from agents.role_prompts import render_system_prompt, render_user_prompt, select_roles
from common.types import RoleOutput, UnifiedSample


class RoleRunner:
    def __init__(self, config: dict[str, Any], llm_client: LLMClient | None = None, *, mock_mode: bool | None = None) -> None:
        self.config = config
        self.llm_client = llm_client or LLMClient(config, mock_mode=mock_mode, phase="role")
        model_config = config.get("model", {})
        self.role_max_tokens = int(model_config.get("role_max_tokens", 768))

    def run_role(self, role: str, sample: UnifiedSample | Mapping[str, Any]) -> RoleOutput:
        try:
            system_prompt = render_system_prompt(role)
            user_prompt = render_user_prompt(role, sample)
            raw = self.llm_client.chat_json(
                system_prompt,
                user_prompt,
                max_tokens=self.role_max_tokens,
                cache_key_extra={
                    "kind": "role",
                    "role": role,
                    "sample_id": sample["id"],
                    "task_category": sample["task_category"],
                },
            )
            output = normalize_role_output(
                raw,
                role=role,
                task_category=str(sample["task_category"]),
                allowed_labels=list(sample.get("allowed_labels", [])),
            )
            output.setdefault("metadata", {})
            output["metadata"].update(
                {
                    "sample_id": sample["id"],
                    "dataset": sample["dataset"],
                    "llm_usage": dict(self.llm_client.last_call_info),
                }
            )
            if raw.get("metadata", {}).get("parse_failed") or "missing_api_key" in output["risk_flags"]:
                output["risk_flags"].append("llm_parse_or_api_failure")
            return output
        except Exception as exc:  # noqa: BLE001 - role-level failures return explicit fallback.
            fallback = role_fallback_output(role, str(sample["task_category"]), f"role_runner_failure:{exc}")
            fallback.setdefault("metadata", {})
            fallback["metadata"].update({"sample_id": sample.get("id"), "dataset": sample.get("dataset")})
            return fallback

    def run_roles(self, sample: UnifiedSample | Mapping[str, Any]) -> dict[str, RoleOutput]:
        return {role: self.run_role(role, sample) for role in select_roles(str(sample["task_category"]), self.config)}
