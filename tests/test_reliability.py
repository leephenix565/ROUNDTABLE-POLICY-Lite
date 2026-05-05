from roundtable.reliability import (
    ReliabilityRow,
    ReliabilityTable,
    add_financebench_proxy_rows,
    build_reliability_rows,
    load_reliability_table,
    save_reliability_artifacts,
)


def test_reliability_mean_uncertainty_effective():
    rows = build_reliability_rows(
        [
            {"role": "numeric_checker", "task_category": "financial_numeric_qa", "score": 100},
            {"role": "numeric_checker", "task_category": "financial_numeric_qa", "score": 50},
        ],
        bootstrap_samples=10,
        lambda_uncertainty=1.0,
    )
    row = rows[0]
    assert row.mean_score == 75.0
    assert row.uncertainty >= 0.0
    assert row.effective_score == max(0.0, row.mean_score - row.uncertainty)


def test_missing_category_fallback_uses_global_role_mean():
    table = ReliabilityTable(
        [
            ReliabilityRow("risk_analyst", "table_text_qa", 80, 5, 75, 10),
            ReliabilityRow("numeric_checker", "financial_numeric_qa", 90, 5, 85, 10),
        ]
    )
    assert table.effective("risk_analyst", "sentiment_cls") == 75


def test_financebench_proxy_averages_numeric_and_table_categories():
    table = ReliabilityTable(
        [
            ReliabilityRow("fundamental_analyst", "financial_numeric_qa", 80, 0, 80, 20),
            ReliabilityRow("fundamental_analyst", "table_text_qa", 60, 0, 60, 20),
        ]
    )
    assert table.effective("fundamental_analyst", "open_book_filing_qa") == 70


def test_best_role_selection():
    table = ReliabilityTable(
        [
            ReliabilityRow("a", "financial_numeric_qa", 80, 0, 80, 20),
            ReliabilityRow("b", "financial_numeric_qa", 90, 0, 90, 20),
        ]
    )
    assert table.best_role(["a", "b"], "financial_numeric_qa") == "b"


def test_add_financebench_proxy_rows():
    rows = add_financebench_proxy_rows(
        [
            ReliabilityRow("a", "financial_numeric_qa", 80, 0, 80, 20),
            ReliabilityRow("a", "table_text_qa", 60, 0, 60, 20),
        ]
    )
    table = ReliabilityTable(rows)
    assert table.get("a", "open_book_filing_qa") is not None
    assert table.effective("a", "open_book_filing_qa") == 70


def test_save_and_load_reliability_table(tmp_path):
    rows = [ReliabilityRow("a", "financial_numeric_qa", 80, 1, 79, 20)]
    save_reliability_artifacts(rows, tmp_path)
    loaded = load_reliability_table(tmp_path / "reliability_table.csv")
    assert loaded.effective("a", "financial_numeric_qa") == 79
