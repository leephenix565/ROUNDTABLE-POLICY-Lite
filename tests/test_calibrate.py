from agents.llm_client import LLMClient
from agents.role_runner import RoleRunner
from common.types import make_unified_sample
from roundtable.calibrate import run_calibration


def test_run_calibration_with_mock_llm(tmp_path):
    config = {
        "seed": 42,
        "model": {
            "model_name": "deepseek-v4-flash",
            "temperature": 0.0,
            "role_max_tokens": 128,
            "api_key_env": "DEEPSEEK_API_KEY_TEST_ONLY",
        },
        "paths": {"cache_dir": str(tmp_path / "cache")},
        "role_selection": {"financial_numeric_qa": ["numeric_checker"]},
        "reliability": {"bootstrap_samples": 10, "lambda_uncertainty": 1.0},
    }
    sample = make_unified_sample(
        id="s1",
        dataset="FinQA",
        task_category="financial_numeric_qa",
        context="Revenue was 10.",
        question="What was revenue?",
        gold_answer="10",
        answer_type="number",
        split="calibration",
    )
    runner = RoleRunner(config, llm_client=LLMClient(config, mock_mode=True))
    outputs, scores, rows = run_calibration([sample], config, role_runner=runner)
    assert len(outputs) == 1
    assert len(scores) == 1
    assert scores[0]["score"] == 100.0
    assert rows
