import pytest

from backend.app.security import (
    QueryPolicyError,
    issue_approval_token,
    validate_and_bound_query,
    verify_approval_token,
)


def test_allows_and_bounds_expected_select():
    query = validate_and_bound_query(
        "SELECT status, COUNT(*) AS transaction_count "
        "FROM ecommerce_transactions GROUP BY status ORDER BY transaction_count DESC"
    )
    assert "LIMIT 200" in query
    assert query.endswith(";")


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM ecommerce_transactions",
        "SELECT * FROM mysql.user",
        "SELECT secret FROM ecommerce_transactions",
        "SELECT SLEEP(10) FROM ecommerce_transactions",
        "SELECT DATABASE() FROM ecommerce_transactions",
        "SELECT @@version FROM ecommerce_transactions",
        "SELECT * FROM ecommerce_transactions; SELECT * FROM ecommerce_transactions",
    ],
)
def test_rejects_queries_outside_policy(query):
    with pytest.raises(QueryPolicyError):
        validate_and_bound_query(query)


def test_approval_is_bound_to_question_and_sql():
    question = "How many transactions are pending?"
    query = validate_and_bound_query(
        "SELECT COUNT(*) AS transaction_count FROM ecommerce_transactions WHERE status = 'pending'"
    )
    token = issue_approval_token(question, query)
    verify_approval_token(token, question, query)

    with pytest.raises(QueryPolicyError, match="question was changed"):
        verify_approval_token(token, "Show all transactions", query)
    with pytest.raises(QueryPolicyError, match="SQL was changed"):
        verify_approval_token(token, question, query.replace("pending", "cleared"))


def test_tampered_approval_is_rejected():
    token = issue_approval_token("question", "SELECT 1")
    with pytest.raises(QueryPolicyError, match="invalid"):
        verify_approval_token(token + "x", "question", "SELECT 1")
