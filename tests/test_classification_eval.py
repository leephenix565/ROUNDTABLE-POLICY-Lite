from evaluation.classification_eval import classification_metrics, classification_score, fiqa_score_to_label
from evaluation.normalize import normalize_label


def test_positive_label_normalizes():
    assert normalize_label("Positive") == "positive"


def test_invalid_label_returns_no_match():
    score, details = classification_score("uncertain", "neutral")
    assert score == 0.0
    assert details["valid_prediction"] is False


def test_fiqa_score_conversion():
    assert fiqa_score_to_label(0.2) == "positive"
    assert fiqa_score_to_label(-0.2) == "negative"
    assert fiqa_score_to_label(0.0) == "neutral"


def test_classification_metrics_macro_f1():
    metrics = classification_metrics(
        ["positive", "negative", "neutral"],
        ["positive", "neutral", "neutral"],
    )
    assert metrics["accuracy"] == 2 / 3
    assert 0.0 <= metrics["macro_f1"] <= 1.0
