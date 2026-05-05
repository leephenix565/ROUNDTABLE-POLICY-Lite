from data_adapters.financebench_loader import fixture_samples as financebench_fixtures
from data_adapters.finqa_loader import record_to_sample as finqa_record_to_sample
from data_adapters.fiqa_loader import record_to_sample as fiqa_record_to_sample
from data_adapters.fpb_loader import record_to_sample as fpb_record_to_sample
from data_adapters.tatqa_loader import fixture_samples as tatqa_fixtures


def test_finqa_record_to_sample_schema():
    sample = finqa_record_to_sample(
        {
            "id": "f1",
            "pre_text": ["Revenue was 100."],
            "table": [["year", "revenue"], ["2020", "125"]],
            "qa": {"question": "What was revenue?", "answer": "125"},
        },
        source_split="train",
        split="calibration",
        index=0,
    )
    assert sample["dataset"] == "FinQA"
    assert sample["task_category"] == "financial_numeric_qa"
    assert sample["gold_answer"] == "125"


def test_fpb_record_to_sample_maps_numeric_label():
    sample = fpb_record_to_sample({"sentence": "Profit rose.", "label": 2}, split="calibration", index=0)
    assert sample["gold_answer"] == "positive"
    assert sample["allowed_labels"] == ["positive", "negative", "neutral"]


def test_fiqa_record_to_sample_keeps_numeric_score():
    sample = fiqa_record_to_sample({"sentence": "Shares fell.", "score": -0.4}, source_split="train", split="calibration", index=0)
    assert sample["gold_answer"] == -0.4
    assert sample["task_category"] == "aspect_sentiment_cls"


def test_fixture_loaders_respect_limit():
    assert len(tatqa_fixtures(limit=1).test) == 1
    assert len(financebench_fixtures(limit=1).calibration) == 0
    assert len(financebench_fixtures(limit=1).test) == 1
