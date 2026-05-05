from evaluation.numeric_eval import numeric_match


def test_percent_matches_percent_word():
    assert numeric_match("12.5%", "12.5 percent")


def test_decimal_matches_gold_percent():
    assert numeric_match("0.125", "12.5%")


def test_percent_matches_gold_decimal():
    assert numeric_match("12.5%", "0.125")


def test_comma_number_matches_plain_number():
    assert numeric_match("1,200", "1200")


def test_scaled_million_matches_number():
    assert numeric_match("1.2 million", "1200000")


def test_scientific_notation_matches_number():
    assert numeric_match("1.2e+06", "1.2 million")


def test_wrong_number_does_not_match():
    assert not numeric_match("13.5%", "12.5%")
