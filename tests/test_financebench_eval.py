from evaluation.financebench_eval import financebench_score


def test_financebench_numeric_match_scores_100():
    score, details = financebench_score("The answer is 12.5%", "0.125")
    assert score == 100.0
    assert details["numeric_match"] is True


def test_financebench_text_score_is_bounded():
    score, details = financebench_score("net income increased", "net income rose", ["net income"])
    assert 0.0 <= score <= 100.0
    assert details["token_f1"] > 0.0
