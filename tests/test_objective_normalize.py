from roundtable.objective_normalize import (
    canonical_answers_equivalent,
    canonicalize_objective_answer,
)


def test_canonicalize_comma_currency_number():
    answer = canonicalize_objective_answer("$1,234", {"answer_type": "number"})
    assert answer.canonical_type == "numeric"
    assert answer.canonical_value.value == 1234


def test_canonicalize_parentheses_negative():
    answer = canonicalize_objective_answer("(12.4)", {"answer_type": "number"})
    assert answer.canonical_type == "numeric"
    assert answer.canonical_value.value == -12.4


def test_percent_decimal_equivalence():
    percent = canonicalize_objective_answer("12.5%", {"answer_type": "number"})
    decimal = canonicalize_objective_answer("0.125", {"answer_type": "number"})
    assert canonical_answers_equivalent(percent, decimal)


def test_basis_points_equivalence():
    bps = canonicalize_objective_answer("50 basis points", {"answer_type": "number"})
    percent = canonicalize_objective_answer("0.5%", {"answer_type": "number"})
    assert canonical_answers_equivalent(bps, percent)


def test_scaled_scientific_equivalence():
    scaled = canonicalize_objective_answer("1.2 million", {"answer_type": "number"})
    scientific = canonicalize_objective_answer("1.2e6", {"answer_type": "number"})
    assert canonical_answers_equivalent(scaled, scientific)


def test_text_and_yes_no_answers():
    yes = canonicalize_objective_answer("Yes", {"answer_type": "text"})
    text = canonicalize_objective_answer("Total (value)", {"answer_type": "text"})
    assert yes.canonical_type == "text"
    assert yes.canonical_value == "yes"
    assert text.canonical_type == "text"
    assert text.canonical_value == "total value"


def test_list_answer_canonicalization():
    answer = canonicalize_objective_answer("cash; equivalents", {"answer_type": "text"})
    assert answer.canonical_type == "list"
    assert answer.parse_success
