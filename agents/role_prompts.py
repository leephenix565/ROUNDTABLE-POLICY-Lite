"""Role selection and prompt rendering."""

from __future__ import annotations

from typing import Any, Mapping

from common.types import UnifiedSample


ROLES = [
    "fundamental_analyst",
    "news_evidence_analyst",
    "sentiment_analyst",
    "numeric_checker",
    "risk_analyst",
]

DEFAULT_ROLE_SELECTION = {
    "financial_numeric_qa": [
        "fundamental_analyst",
        "news_evidence_analyst",
        "numeric_checker",
        "risk_analyst",
    ],
    "table_text_qa": [
        "fundamental_analyst",
        "news_evidence_analyst",
        "numeric_checker",
        "risk_analyst",
    ],
    "open_book_filing_qa": [
        "fundamental_analyst",
        "news_evidence_analyst",
        "numeric_checker",
        "risk_analyst",
    ],
    "sentiment_cls": [
        "sentiment_analyst",
        "news_evidence_analyst",
        "risk_analyst",
    ],
    "aspect_sentiment_cls": [
        "sentiment_analyst",
        "news_evidence_analyst",
        "risk_analyst",
    ],
}

SHARED_SYSTEM_PROMPT = """You are a financial analysis role agent in an offline benchmark.
You must answer only from the provided context and question.
Do not use external market data, current prices, private knowledge, or browsing.
Do not give personalized investment advice.
Return strict JSON only.
Do not include markdown fences.
Use concise but complete reasoning_summary; do not provide hidden chain-of-thought."""

ROLE_ADDITIONS = {
    "fundamental_analyst": """Role: Fundamental Analyst.
Focus on financial statements, business fundamentals, accounting context, company performance, and financial ratios.
For numerical questions, identify the relevant values and compute carefully.
For filing questions, ground your answer in the provided context.""",
    "news_evidence_analyst": """Role: News/Evidence Analyst.
Focus on extracting the most relevant evidence from the provided text.
Do not add facts not present in the context.
Your answer should make clear which evidence supports the final answer.""",
    "sentiment_analyst": """Role: Sentiment Analyst.
Focus on investor-perspective financial sentiment.
For classification tasks, final_answer must be exactly one of: positive, negative, neutral.
Use the target/aspect if provided.""",
    "numeric_checker": """Role: Numeric Checker.
Focus on arithmetic, units, scale, percentages, ratios, millions/billions, and consistency checks.
Be skeptical of unit mismatch.
For numerical QA, final_answer should be the most precise numeric answer you can infer from the context.""",
    "risk_analyst": """Role: Risk Analyst.
Focus on uncertainty, missing assumptions, unsupported claims, ambiguity, and possible unit or evidence mismatch.
Still provide the best final answer, but flag risks clearly.""",
}


def select_roles(task_category: str, config: Mapping[str, Any] | None = None) -> list[str]:
    mapping = DEFAULT_ROLE_SELECTION
    if config and isinstance(config.get("role_selection"), dict):
        mapping = config["role_selection"]  # type: ignore[assignment]
    roles = list(mapping.get(task_category, []))
    if not roles:
        raise ValueError(f"No roles configured for task_category={task_category}")
    invalid = [role for role in roles if role not in ROLES]
    if invalid:
        raise ValueError(f"Invalid role(s) configured for {task_category}: {invalid}")
    return roles


def render_system_prompt(role: str) -> str:
    if role not in ROLE_ADDITIONS:
        raise ValueError(f"Unknown role: {role}")
    return f"{SHARED_SYSTEM_PROMPT}\n\n{ROLE_ADDITIONS[role]}"


def render_user_prompt(role: str, sample: UnifiedSample | Mapping[str, Any]) -> str:
    allowed_labels = sample.get("allowed_labels", [])
    return f"""Task category: {sample["task_category"]}
Dataset: {sample["dataset"]}
Allowed labels if any: {allowed_labels}

Context:
{sample["context"]}

Question:
{sample["question"]}

Return strict JSON with this schema:
{{
  "role": "{role}",
  "task_category": "{sample["task_category"]}",
  "final_answer": "...",
  "reasoning_summary": "...",
  "evidence": ["..."],
  "assumptions": ["..."],
  "risk_flags": ["..."],
  "self_confidence": 0.0
}}

Requirements:
- final_answer is required.
- self_confidence must be a number from 0 to 1.
- For label tasks, final_answer must be exactly one of the allowed labels.
- For numeric tasks, include units if relevant.
- Use only the context above."""
