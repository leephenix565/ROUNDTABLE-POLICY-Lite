"""DeepSeek/OpenAI-compatible cached JSON chat client."""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any, Mapping

from agents.json_utils import fallback_json, parse_json_object
from common.cache import approx_tokens, make_cache_key, read_cache, stable_json_dumps, write_cache
from common.config import configured_path
from common.logging import log_event, setup_logging
from evaluation.normalize import extract_numbers


class LLMClient:
    def __init__(self, config: dict[str, Any], *, mock_mode: bool | None = None, phase: str = "unknown") -> None:
        model_config = config.get("model", {})
        self.config = config
        self.model_name = str(model_config.get("model_name", "deepseek-v4-flash"))
        self.temperature = float(model_config.get("temperature", 0.0))
        self.top_p = float(model_config.get("top_p", 1.0))
        self.thinking = model_config.get("thinking", {"type": "disabled"})
        self.pricing = model_config.get("pricing_per_million_tokens", {})
        self.timeout_seconds = int(model_config.get("timeout_seconds", 60))
        self.max_retries = int(model_config.get("max_retries", 3))
        self.api_key_env = str(model_config.get("api_key_env", "DEEPSEEK_API_KEY"))
        self.base_url_env = str(model_config.get("base_url_env", "DEEPSEEK_BASE_URL"))
        self.base_url = os.environ.get(self.base_url_env, "https://api.deepseek.com")
        self.api_key = os.environ.get(self.api_key_env, "")
        self.mock_mode = bool(model_config.get("mock_mode", False)) if mock_mode is None else mock_mode
        self.cache_dir = configured_path(config, "cache_dir", "artifacts/cache")
        self.phase = phase
        self.logger = setup_logging()
        self.last_call_info: dict[str, Any] = {}
        self._load_dotenv()
        self.api_key = os.environ.get(self.api_key_env, self.api_key)
        self.base_url = os.environ.get(self.base_url_env, self.base_url)

    def _load_dotenv(self) -> None:
        try:
            from dotenv import load_dotenv
        except ImportError:
            return
        load_dotenv()

    def cache_payload(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        cache_key_extra: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "client_cache_version": "2026-05-05-v2",
            "model": self.model_name,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "thinking": self.thinking,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "max_tokens": max_tokens,
            "cache_key_extra": dict(cache_key_extra or {}),
        }

    def cache_key(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        cache_key_extra: Mapping[str, Any] | None = None,
    ) -> str:
        return make_cache_key(self.cache_payload(system_prompt, user_prompt, max_tokens, cache_key_extra))

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        cache_key_extra: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        key = self.cache_key(system_prompt, user_prompt, max_tokens, cache_key_extra)
        cached = read_cache(self.cache_dir, key)
        if cached is not None and isinstance(cached.get("parsed_json"), dict):
            self.last_call_info = dict(cached.get("usage", {}), cached=True, cache_key=key, estimated_cost_usd=0.0)
            return dict(cached["parsed_json"])

        if self.mock_mode:
            parsed = self._mock_response(system_prompt, user_prompt)
            usage = self._usage(system_prompt, user_prompt, stable_json_dumps(parsed), cached=False)
            write_cache(
                self.cache_dir,
                key,
                {
                    "cache_key": key,
                    "request": self.cache_payload(system_prompt, user_prompt, max_tokens, cache_key_extra),
                    "raw_response": stable_json_dumps(parsed),
                    "parsed_json": parsed,
                    "usage": usage,
                    "mock": True,
                },
            )
            self.last_call_info = dict(usage, cache_key=key)
            return parsed

        if not self.api_key:
            parsed = fallback_json("missing_api_key", "")
            usage = self._usage(system_prompt, user_prompt, stable_json_dumps(parsed), cached=False)
            write_cache(
                self.cache_dir,
                key,
                {
                    "cache_key": key,
                    "request": self.cache_payload(system_prompt, user_prompt, max_tokens, cache_key_extra),
                    "raw_response": "",
                    "parsed_json": parsed,
                    "usage": usage,
                    "error": "missing_api_key",
                },
            )
            self.last_call_info = dict(usage, cache_key=key)
            log_event(self.logger, "error", "llm_missing_api_key", model=self.model_name)
            return parsed

        raw_text, raw_response, usage = self._call_with_retries(system_prompt, user_prompt, max_tokens)
        parsed = parse_json_object(raw_text)
        if parsed.get("metadata", {}).get("parse_failed"):
            repaired = self._repair_json_with_model(raw_text)
            parsed = repaired if not repaired.get("metadata", {}).get("parse_failed") else parsed

        usage = usage or self._usage(system_prompt, user_prompt, raw_text, cached=False)
        write_cache(
            self.cache_dir,
            key,
            {
                "cache_key": key,
                "request": self.cache_payload(system_prompt, user_prompt, max_tokens, cache_key_extra),
                "raw_response": raw_response,
                "raw_text": raw_text,
                "parsed_json": parsed,
                "usage": usage,
                "mock": False,
            },
        )
        self.last_call_info = dict(usage, cache_key=key)
        return parsed

    def _call_with_retries(self, system_prompt: str, user_prompt: str, max_tokens: int) -> tuple[str, dict[str, Any], dict[str, Any]]:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                return self._call_openai_compatible(system_prompt, user_prompt, max_tokens)
            except Exception as exc:  # noqa: BLE001 - errors are logged and retried with context.
                last_error = exc
                log_event(self.logger, "warning", "llm_call_failed", attempt=attempt, error=str(exc))
                if attempt < self.max_retries:
                    time.sleep(min(2 ** (attempt - 1), 8))
        message = str(last_error) if last_error else "unknown_llm_error"
        parsed = fallback_json(f"api_failure:{message}", "")
        return stable_json_dumps(parsed), {"error": message}, self._usage(system_prompt, user_prompt, stable_json_dumps(parsed), cached=False)

    def _call_openai_compatible(self, system_prompt: str, user_prompt: str, max_tokens: int) -> tuple[str, dict[str, Any], dict[str, Any]]:
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=self.timeout_seconds)
        request_kwargs: dict[str, Any] = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "top_p": self.top_p,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        if self.thinking:
            request_kwargs["extra_body"] = {"thinking": self.thinking}
        response = client.chat.completions.create(**request_kwargs)
        message = response.choices[0].message.content or ""
        raw = response.model_dump() if hasattr(response, "model_dump") else {"response": str(response)}
        usage_data = raw.get("usage", {}) if isinstance(raw, dict) else {}
        usage = {
            "phase": self.phase,
            "cached": False,
            "input_tokens": int(usage_data.get("prompt_tokens") or approx_tokens(system_prompt + user_prompt)),
            "output_tokens": int(usage_data.get("completion_tokens") or approx_tokens(message)),
            "total_tokens": int(usage_data.get("total_tokens") or approx_tokens(system_prompt + user_prompt + message)),
            "prompt_cache_hit_tokens": int(usage_data.get("prompt_cache_hit_tokens") or 0),
            "prompt_cache_miss_tokens": int(usage_data.get("prompt_cache_miss_tokens") or 0),
            "estimated_cost_usd": 0.0,
        }
        usage["estimated_cost_usd"] = self._estimate_cost(usage)
        return message, raw, usage

    def _repair_json_with_model(self, raw_text: str) -> dict[str, Any]:
        if not self.api_key:
            return fallback_json("json_parse_failed", raw_text)
        repair_system = "Return strict JSON only. Repair the provided malformed JSON-like text without adding new facts."
        repair_user = f"Malformed text:\n{raw_text}\n\nReturn one valid JSON object."
        try:
            repaired_text, _, _ = self._call_openai_compatible(repair_system, repair_user, 512)
        except Exception as exc:  # noqa: BLE001 - repair failure returns structured fallback.
            return fallback_json(f"json_repair_api_failure:{exc}", raw_text)
        return parse_json_object(repaired_text, fallback=fallback_json("json_repair_failed", raw_text))

    def _usage(self, system_prompt: str, user_prompt: str, output_text: str, *, cached: bool) -> dict[str, Any]:
        input_tokens = approx_tokens(system_prompt + user_prompt)
        output_tokens = approx_tokens(output_text)
        return {
            "phase": self.phase,
            "cached": cached,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "prompt_cache_hit_tokens": 0,
            "prompt_cache_miss_tokens": 0,
            "estimated_cost_usd": 0.0 if cached else self._estimate_cost(
                {
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "prompt_cache_hit_tokens": 0,
                    "prompt_cache_miss_tokens": input_tokens,
                }
            ),
        }

    def _estimate_cost(self, usage: Mapping[str, Any]) -> float:
        if not self.pricing:
            return 0.0
        input_hit = float(usage.get("prompt_cache_hit_tokens") or 0)
        input_miss = float(usage.get("prompt_cache_miss_tokens") or 0)
        input_total = float(usage.get("input_tokens") or 0)
        if input_hit == 0 and input_miss == 0:
            input_miss = input_total
        output_tokens = float(usage.get("output_tokens") or 0)
        cost = (
            input_hit * float(self.pricing.get("input_cache_hit", 0.0))
            + input_miss * float(self.pricing.get("input_cache_miss", 0.0))
            + output_tokens * float(self.pricing.get("output", 0.0))
        ) / 1_000_000.0
        return round(cost, 8)

    def _mock_response(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        method_match = re.search(r'"method"\s*:\s*"([^"]+)"', user_prompt)
        if "aggregation_summary" in user_prompt or method_match:
            method = method_match.group(1) if method_match else "mock_aggregator"
            answers = [item for item in re.findall(r'"final_answer"\s*:\s*"([^"]*)"', user_prompt) if item]
            final_answer = answers[0] if answers else self._heuristic_answer(user_prompt)
            return {
                "method": method,
                "final_answer": final_answer,
                "aggregation_summary": "Mock aggregator selected a deterministic answer for smoke testing.",
                "used_roles": re.findall(r'"role"\s*:\s*"([^"]+)"', user_prompt),
                "risk_flags": ["mock_mode"],
            }

        role = self._extract_field(user_prompt, "role") or self._role_from_system(system_prompt)
        task_category = self._extract_task_category(user_prompt)
        final_answer = self._heuristic_answer(user_prompt)
        return {
            "role": role,
            "task_category": task_category,
            "final_answer": final_answer,
            "reasoning_summary": "Mock mode answer generated deterministically for tests and smoke runs.",
            "evidence": [],
            "assumptions": [],
            "risk_flags": ["mock_mode"],
            "self_confidence": 0.7,
        }

    def _extract_field(self, text: str, field: str) -> str:
        match = re.search(rf'"{re.escape(field)}"\s*:\s*"([^"]+)"', text)
        return match.group(1) if match else ""

    def _extract_task_category(self, text: str) -> str:
        match = re.search(r"Task category:\s*([a-z_]+)", text)
        return match.group(1) if match else "unknown"

    def _role_from_system(self, text: str) -> str:
        lowered = text.lower()
        if "fundamental analyst" in lowered:
            return "fundamental_analyst"
        if "news/evidence analyst" in lowered:
            return "news_evidence_analyst"
        if "sentiment analyst" in lowered:
            return "sentiment_analyst"
        if "numeric checker" in lowered:
            return "numeric_checker"
        if "risk analyst" in lowered:
            return "risk_analyst"
        return "mock_role"

    def _heuristic_answer(self, prompt: str) -> str:
        task_text = prompt.split("Return strict JSON", 1)[0]
        lowered = task_text.lower()
        if "allowed labels" in lowered and all(label in lowered for label in ["positive", "negative", "neutral"]):
            negative_terms = ["warning", "fell", "declined", "debt", "concern", "higher input cost", "weighed"]
            positive_terms = ["profit improved", "beat", "expanded", "strong", "rose", "increased", "improved"]
            if any(term in lowered for term in negative_terms):
                return "negative"
            if any(term in lowered for term in positive_terms):
                return "positive"
            return "neutral"

        numbers = [number for number in extract_numbers(task_text) if abs(number) < 1900 or abs(number) > 2100]
        if "percentage change" in lowered and len(numbers) >= 2 and numbers[0] != 0:
            value = (numbers[1] - numbers[0]) / numbers[0] * 100.0
            return f"{value:.6g}%"
        if "increase" in lowered and len(numbers) >= 2:
            return f"{numbers[1] - numbers[0]:.6g}"
        if numbers:
            return f"{numbers[-1]:.6g}"
        if "three" in lowered:
            return "three"
        return ""
