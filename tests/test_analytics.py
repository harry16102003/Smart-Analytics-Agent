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


def test_specific_intents_are_not_misclassified():
    last_month = local_sql_for_question("How much money was processed last month?")
    percentage = local_sql_for_question("What percentage of transactions are fraudulent?")
    comparison = local_sql_for_question("Compare cleared and pending transaction amounts")
    highest_day = local_sql_for_question("Which day had the highest transaction value?")

    assert "INTERVAL 1 MONTH" in last_month
    assert "fraud_percentage" in percentage
    assert "status IN ('pending', 'cleared')" in comparison
    assert "GROUP BY transaction_date" in highest_day


def test_grouped_questions_preserve_the_grouping_dimension():
    top_users = local_sql_for_question("Who are the top 5 users by total transaction amount?")
    each_status = local_sql_for_question("How many transactions happen on each status?")

    assert "GROUP BY user_id" in top_users
    assert "LIMIT 5" in top_users
    assert "GROUP BY status" in each_status


def test_multirow_summary_includes_business_values():
    summary = local_summary(
        [
            {"status": "cleared", "transaction_count": 10, "total_amount": 500.0},
            {"status": "pending", "transaction_count": 2, "total_amount": 80.0},
        ]
    )
    assert "cleared" in summary
    assert "pending" in summary
    assert "transaction count: 10" in summary
