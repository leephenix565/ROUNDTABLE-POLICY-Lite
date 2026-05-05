from common.io import read_jsonl, write_jsonl
from common.types import make_unified_sample, validate_unified_sample


def test_unified_sample_validation_round_trip(tmp_path):
    sample = make_unified_sample(
        id="x1",
        dataset="FinQA",
        task_category="financial_numeric_qa",
        context="Revenue was 100.",
        question="What was revenue?",
        gold_answer="100",
        answer_type="number",
        split="calibration",
    )
    path = tmp_path / "samples.jsonl"
    write_jsonl(path, [sample])
    rows = read_jsonl(path)
    assert validate_unified_sample(rows[0])["id"] == "x1"


def test_invalid_task_category_raises():
    sample = {
        "id": "x1",
        "dataset": "X",
        "task_category": "unknown",
        "context": "",
        "question": "",
        "gold_answer": None,
        "gold_evidence": [],
        "answer_type": "text",
        "allowed_labels": [],
        "metadata": {},
        "split": "test",
    }
    try:
        validate_unified_sample(sample)
    except ValueError as exc:
        assert "Unknown task_category" in str(exc)
    else:
        raise AssertionError("Expected ValueError")
