import uuid


def test_health_returns_envelope_and_request_id(make_client):
    response = make_client().get("/health")
    body = response.json()
    assert response.status_code == 200
    assert body["data"] == {"status": "ok"}
    assert body["meta"]["requestId"] == response.headers["X-Request-Id"]
    uuid.UUID(body["meta"]["requestId"])
