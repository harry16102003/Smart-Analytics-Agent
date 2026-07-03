from fastapi.testclient import TestClient

from backend.app import main

client = TestClient(main.app)


def test_liveness():
    response = client.get("/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"
    assert response.headers["X-Request-ID"]


def test_generate_and_execute_approved_query(monkeypatch):
    monkeypatch.setattr(main, "generate_sql_for_question", lambda _question: (
        "SELECT COUNT(*) AS transaction_count FROM ecommerce_transactions;",
        "test",
    ))
    monkeypatch.setattr(main, "execute_read_only", lambda _query: (
        [{"transaction_count": 7}], ["transaction_count"], 4
    ))

    generated = client.post("/generate-sql", json={"question": "How many transactions exist?"})
    assert generated.status_code == 200
    payload = generated.json()

    executed = client.post("/execute-sql", json={
        "question": "How many transactions exist?",
        "sql_query": payload["sql_query"],
        "approval_token": payload["approval_token"],
    })
    assert executed.status_code == 200
    assert executed.json()["result"]["rows"] == [{"transaction_count": 7}]


def test_execute_rejects_unsigned_query():
    response = client.post("/execute-sql", json={
        "question": "Show data",
        "sql_query": "SELECT * FROM ecommerce_transactions;",
        "approval_token": "this-is-not-a-valid-signed-approval-token",
    })
    assert response.status_code == 400

