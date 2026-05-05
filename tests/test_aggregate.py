from agents.llm_client import LLMClient
from common.types import make_unified_sample
from roundtable.aggregate import majority_vote, reliability_weighted_vote, render_aggregator_prompt, self_confidence_vote
from roundtable.methods import MethodRunner, single_best_role
from roundtable.reliability import ReliabilityRow, ReliabilityTable


def _role_output(role, answer, confidence=0.5):
    return {
        "role": role,
        "task_category": "sentiment_cls",
        "final_answer": answer,
        "reasoning_summary": "",
        "evidence": [],
        "assumptions": [],
        "risk_flags": [],
        "self_confidence": confidence,
    }


def test_classification_majority_vote():
    outputs = {
        "sentiment_analyst": _role_output("sentiment_analyst", "positive", 0.4),
        "news_evidence_analyst": _role_output("news_evidence_analyst", "negative", 0.9),
        "risk_analyst": _role_output("risk_analyst", "positive", 0.2),
    }
    pred = majority_vote(outputs)
    assert pred["final_answer"] == "positive"


def test_self_confidence_weighted_vote():
    outputs = {
        "sentiment_analyst": _role_output("sentiment_analyst", "positive", 0.4),
        "news_evidence_analyst": _role_output("news_evidence_analyst", "negative", 0.9),
        "risk_analyst": _role_output("risk_analyst", "positive", 0.2),
    }
    pred = self_confidence_vote(outputs)
    assert pred["final_answer"] == "negative"


def test_reliability_weighted_vote():
    outputs = {
        "sentiment_analyst": _role_output("sentiment_analyst", "positive", 0.4),
        "news_evidence_analyst": _role_output("news_evidence_analyst", "negative", 0.9),
        "risk_analyst": _role_output("risk_analyst", "positive", 0.2),
    }
    table = ReliabilityTable(
        [
            ReliabilityRow("sentiment_analyst", "sentiment_cls", 90, 0, 90, 10),
            ReliabilityRow("news_evidence_analyst", "sentiment_cls", 10, 0, 10, 10),
            ReliabilityRow("risk_analyst", "sentiment_cls", 10, 0, 10, 10),
        ]
    )
    pred = reliability_weighted_vote(outputs, table, "sentiment_cls")
    assert pred["final_answer"] == "positive"


def test_single_best_role_selection():
    outputs = {
        "fundamental_analyst": _role_output("fundamental_analyst", "100", 0.5),
        "numeric_checker": _role_output("numeric_checker", "125", 0.5),
    }
    table = ReliabilityTable(
        [
            ReliabilityRow("fundamental_analyst", "financial_numeric_qa", 50, 0, 50, 10),
            ReliabilityRow("numeric_checker", "financial_numeric_qa", 90, 0, 90, 10),
        ]
    )
    sample = {"task_category": "financial_numeric_qa"}
    pred = single_best_role(sample, outputs, table)
    assert pred["final_answer"] == "125"
    assert pred["metadata"]["selected_role"] == "numeric_checker"


def test_prompt_rendering_for_qa_aggregators():
    sample = make_unified_sample(
        id="s1",
        dataset="FinQA",
        task_category="financial_numeric_qa",
        context="Revenue was 10.",
        question="What was revenue?",
        gold_answer="10",
        answer_type="number",
        split="test",
    )
    outputs = {"numeric_checker": _role_output("numeric_checker", "10", 0.8)}
    table = ReliabilityTable([ReliabilityRow("numeric_checker", "financial_numeric_qa", 90, 0, 90, 10)])
    _, prompt = render_aggregator_prompt(method="roundtable_lite", sample=sample, role_outputs=outputs, reliability_table=table)
    assert "Reliability ranking" in prompt
    _, unweighted = render_aggregator_prompt(method="unweighted_aggregator", sample=sample, role_outputs=outputs, reliability_table=table)
    assert "No historical reliability information" in unweighted
    _, self_conf = render_aggregator_prompt(method="self_confidence_weighted", sample=sample, role_outputs=outputs, reliability_table=table)
    assert "Role self-confidence values" in self_conf


def test_method_runner_qa_with_mock_llm(tmp_path):
    config = {
        "model": {"model_name": "deepseek-v4-flash", "aggregator_max_tokens": 128, "api_key_env": "DEEPSEEK_API_KEY_TEST_ONLY"},
        "paths": {"cache_dir": str(tmp_path / "cache")},
    }
    sample = make_unified_sample(
        id="s1",
        dataset="FinQA",
        task_category="financial_numeric_qa",
        context="Revenue was 10.",
        question="What was revenue?",
        gold_answer="10",
        answer_type="number",
        split="test",
    )
    outputs = {"numeric_checker": _role_output("numeric_checker", "10", 0.8)}
    table = ReliabilityTable([ReliabilityRow("numeric_checker", "financial_numeric_qa", 90, 0, 90, 10)])
    runner = MethodRunner(config, llm_client=LLMClient(config, mock_mode=True))
    pred = runner.run("roundtable_lite", sample, outputs, table)
    assert pred["method"] == "roundtable_lite"
    assert pred["final_answer"] == "10"
