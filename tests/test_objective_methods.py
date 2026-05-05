from common.types import make_unified_sample
from evaluation.metrics import evaluate_answer
from roundtable.objective_methods import (
    ObjectiveReliability,
    ObjectiveReliabilityRow,
    objective_adaptive_policy,
    objective_single_best_normalized,
    objective_top2_adjudicator,
    objective_weighted_cluster,
    select_adaptive_policies,
)


def _sample(sample_id="s1", gold="12.5%", question="What was the percentage?", answer_type="number"):
    return make_unified_sample(
        id=sample_id,
        dataset="FinQA",
        task_category="financial_numeric_qa",
        context="",
        question=question,
        gold_answer=gold,
        answer_type=answer_type,
        split="test",
    )


def _role(role, answer, risk_flags=None):
    return {
        "role": role,
        "task_category": "financial_numeric_qa",
        "final_answer": answer,
        "reasoning_summary": "",
        "evidence": [],
        "assumptions": [],
        "risk_flags": risk_flags or [],
        "self_confidence": 1.0,
    }


def _reliability():
    return ObjectiveReliability(
        [
            ObjectiveReliabilityRow("fundamental_analyst", 60, dataset="FinQA", subtype="percentage", n_samples=10),
            ObjectiveReliabilityRow("numeric_checker", 70, dataset="FinQA", subtype="percentage", n_samples=10),
            ObjectiveReliabilityRow("risk_analyst", 40, dataset="FinQA", subtype="percentage", n_samples=10),
        ]
    )


def test_equivalent_numeric_cluster_percent_vs_decimal():
    sample = _sample()
    outputs = {
        "fundamental_analyst": _role("fundamental_analyst", "12.5%"),
        "numeric_checker": _role("numeric_checker", "0.125"),
        "risk_analyst": _role("risk_analyst", "13%"),
    }
    pred = objective_weighted_cluster(sample, outputs, _reliability())
    assert pred["final_answer"] in {"12.5%", "0.125"}
    assert set(pred["metadata"]["selected_cluster"]["roles"]) == {"fundamental_analyst", "numeric_checker"}
    assert evaluate_answer(pred["final_answer"], sample)["score"] == 100.0


def test_risk_penalty_can_change_cluster_selection():
    sample = _sample(gold="20", question="What was the amount?")
    reliability = ObjectiveReliability(
        [
            ObjectiveReliabilityRow("fundamental_analyst", 90, dataset="FinQA", subtype="numeric", n_samples=10),
            ObjectiveReliabilityRow("numeric_checker", 88, dataset="FinQA", subtype="numeric", n_samples=10),
        ]
    )
    outputs = {
        "fundamental_analyst": _role("fundamental_analyst", "10", risk_flags=["a", "b", "c", "d", "e", "f"]),
        "numeric_checker": _role("numeric_checker", "20"),
    }
    pred = objective_weighted_cluster(sample, outputs, reliability)
    assert pred["final_answer"] == "20"


def test_invalid_parse_falls_back_to_single_best():
    sample = _sample(gold="10", question="What was the amount?")
    reliability = ObjectiveReliability([ObjectiveReliabilityRow("numeric_checker", 90, dataset="FinQA", subtype="numeric")])
    outputs = {"numeric_checker": _role("numeric_checker", "")}
    pred = objective_weighted_cluster(sample, outputs, reliability)
    assert pred["method"] == "objective_weighted_cluster"
    assert "all_answers_invalid_cluster_fallback" in pred["risk_flags"]


def test_single_best_normalized_selects_highest_reliability():
    sample = _sample(gold="10", question="What was the amount?")
    reliability = ObjectiveReliability(
        [
            ObjectiveReliabilityRow("fundamental_analyst", 10, dataset="FinQA", subtype="numeric"),
            ObjectiveReliabilityRow("numeric_checker", 90, dataset="FinQA", subtype="numeric"),
        ]
    )
    outputs = {
        "fundamental_analyst": _role("fundamental_analyst", "5"),
        "numeric_checker": _role("numeric_checker", "$10"),
    }
    pred = objective_single_best_normalized(sample, outputs, reliability)
    assert pred["final_answer"] == "$10"
    assert pred["metadata"]["selected_role"] == "numeric_checker"


def test_top2_adjudicator_returns_agreed_top_two():
    sample = _sample()
    outputs = {
        "fundamental_analyst": _role("fundamental_analyst", "12.5%"),
        "numeric_checker": _role("numeric_checker", "0.125"),
    }
    pred = objective_top2_adjudicator(sample, outputs, _reliability())
    assert pred["final_answer"] == "0.125"
    assert pred["metadata"]["llm_calls_used"] == 0


def test_adaptive_policy_selection_does_not_use_test_data():
    dev = [_sample("dev1", gold="10", question="What was the amount?")]
    test = _sample("test1", gold="99", question="What was the amount?")
    reliability = ObjectiveReliability(
        [
            ObjectiveReliabilityRow("fundamental_analyst", 90, dataset="FinQA", subtype="numeric"),
            ObjectiveReliabilityRow("numeric_checker", 80, dataset="FinQA", subtype="numeric"),
        ]
    )
    role_outputs = {
        "dev1": {
            "fundamental_analyst": _role("fundamental_analyst", "10"),
            "numeric_checker": _role("numeric_checker", "20"),
        },
        "test1": {
            "fundamental_analyst": _role("fundamental_analyst", "1"),
            "numeric_checker": _role("numeric_checker", "99"),
        },
    }
    choices, rows = select_adaptive_policies(dev, role_outputs, reliability)
    assert all(row["n"] == 1 for row in rows)
    pred = objective_adaptive_policy(test, role_outputs["test1"], reliability, choices)
    assert pred["metadata"]["selected_policy"] in {
        "objective_single_best_normalized",
        "objective_weighted_cluster",
        "objective_top2_adjudicator",
    }
