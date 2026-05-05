from agents.llm_client import LLMClient
from agents.role_prompts import render_system_prompt, render_user_prompt, select_roles
from agents.role_runner import RoleRunner
from common.types import make_unified_sample


def _config(tmp_path):
    return {
        "model": {
            "model_name": "deepseek-v4-flash",
            "temperature": 0.0,
            "role_max_tokens": 128,
            "api_key_env": "DEEPSEEK_API_KEY_TEST_ONLY",
        },
        "paths": {"cache_dir": str(tmp_path / "cache")},
        "role_selection": {
            "financial_numeric_qa": ["fundamental_analyst", "numeric_checker"],
            "sentiment_cls": ["sentiment_analyst", "risk_analyst"],
        },
    }


def test_role_selection_mapping(tmp_path):
    roles = select_roles("financial_numeric_qa", _config(tmp_path))
    assert roles == ["fundamental_analyst", "numeric_checker"]


def test_prompt_rendering_includes_required_fields():
    sample = make_unified_sample(
        id="s1",
        dataset="FinQA",
        task_category="financial_numeric_qa",
        context="Revenue was 100.",
        question="What was revenue?",
        gold_answer="100",
        answer_type="number",
        split="test",
    )
    system = render_system_prompt("numeric_checker")
    user = render_user_prompt("numeric_checker", sample)
    assert "Role: Numeric Checker" in system
    assert "Task category: financial_numeric_qa" in user
    assert "Revenue was 100." in user
    assert '"role": "numeric_checker"' in user


def test_role_runner_with_mock_llm(tmp_path):
    config = _config(tmp_path)
    client = LLMClient(config, mock_mode=True)
    runner = RoleRunner(config, llm_client=client)
    sample = make_unified_sample(
        id="s1",
        dataset="FinancialPhraseBank",
        task_category="sentiment_cls",
        context="",
        question="Classify: The company issued a profit warning.",
        gold_answer="negative",
        answer_type="label",
        allowed_labels=["positive", "negative", "neutral"],
        split="test",
    )
    output = runner.run_role("sentiment_analyst", sample)
    assert output["role"] == "sentiment_analyst"
    assert output["task_category"] == "sentiment_cls"
    assert output["final_answer"] == "negative"
    assert 0.0 <= output["self_confidence"] <= 1.0
    assert output["metadata"]["sample_id"] == "s1"
