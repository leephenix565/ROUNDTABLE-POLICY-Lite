from evaluation.text_eval import normalized_exact_match, token_f1


def test_normalized_exact_match():
    assert normalized_exact_match("Net income.", "net income")


def test_token_f1_partial_overlap():
    assert token_f1("net income increased", "net income decreased") == 2 / 3
