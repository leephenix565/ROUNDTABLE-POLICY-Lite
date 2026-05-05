from evaluation.normalize import extract_numbers, normalize_label, normalize_text


def test_normalize_text_removes_noise_and_commas():
    assert normalize_text(" Revenue, was 1,200.50% ") == "revenue was 1200.50 percent"


def test_normalize_label_aliases():
    assert normalize_label("Positive") == "positive"
    assert normalize_label("bearish") == "negative"


def test_extract_scaled_numbers():
    assert extract_numbers("Revenue was 1.2 million") == [1_200_000.0]
