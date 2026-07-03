import pytest

from backend.app.analytics import local_sql_for_question, local_summary


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("How many transactions were flagged as fraud?", "COUNT(*)"),
        ("What is the total amount of cleared transactions?", "SUM(amount)"),
        ("Show a breakdown by status", "GROUP BY status"),
        ("Show the newest pending transactions", "ORDER BY transaction_date DESC"),
    ],
)
def test_common_questions_do_not_require_external_ai(question, expected):
    assert expected in local_sql_for_question(question)


def test_local_summary_handles_empty_and_scalar_results():
    assert "no matching" in local_summary([])
    assert "transaction count: 12" in local_summary([{"transaction_count": 12}])

