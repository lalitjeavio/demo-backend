import json
import logging

from app.logging_config import JsonLogFormatter, request_id_var

CSP = "default-src 'none'; frame-ancestors 'none'"


def test_client_supplied_request_id_is_replaced(make_client):
    response = make_client().get("/health", headers={"X-Request-Id": "evil"})
    assert response.headers["X-Request-Id"] != "evil"
    assert response.json()["meta"]["requestId"] == response.headers["X-Request-Id"]


def test_security_headers_on_success_and_error(make_client):
    client = make_client()
    for path in ("/health", "/nope"):
        response = client.get(path)
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["Content-Security-Policy"] == CSP
        assert response.headers["Referrer-Policy"] == "no-referrer"
        assert response.headers["Cache-Control"] == "no-store"
        for feature in ("camera", "microphone", "geolocation", "usb", "payment"):
            assert f"{feature}=()" in response.headers["Permissions-Policy"]
        assert "server" not in response.headers


def test_unexpected_exception_returns_generic_500(make_client, caplog):
    client = make_client()

    def boom() -> None:
        raise RuntimeError("secret detail")

    client.app.add_api_route("/boom", boom, methods=["GET"])
    with caplog.at_level(logging.INFO):
        response = client.get("/boom")
    body = response.json()
    assert response.status_code == 500
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert body["error"]["message"] == "An internal error occurred"
    assert "secret detail" not in response.text
    assert "Traceback" not in response.text
    assert response.headers["X-Request-Id"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert any(r.levelno == logging.ERROR and r.exc_info for r in caplog.records)


def test_log_levels(make_client, caplog):
    client = make_client()
    client.app.add_api_route("/ok", lambda: {"ok": True}, methods=["GET"])

    def boom() -> None:
        raise RuntimeError("x")

    client.app.add_api_route("/boom", boom, methods=["GET"])
    with caplog.at_level(logging.INFO):
        client.get("/ok")
        client.get("/nope")
        client.get("/boom")
        client.get("/health")
    request_records = [r for r in caplog.records if hasattr(r, "status")]
    by_path = {r.path: r.levelno for r in request_records}
    assert by_path["/ok"] == logging.INFO
    assert by_path["/nope"] == logging.WARNING
    assert by_path["/boom"] == logging.ERROR
    assert "/health" not in by_path


def test_json_log_formatter_outputs_valid_json_with_request_id():
    token = request_id_var.set("req-1")
    try:
        record = logging.LogRecord("t", logging.INFO, __file__, 1, "hello", None, None)
        parsed = json.loads(JsonLogFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert parsed["request_id"] == "req-1"
    assert parsed["level"] == "INFO"
    assert parsed["message"] == "hello"
    assert parsed["timestamp"].endswith("Z") or "+00:00" in parsed["timestamp"]


def test_request_over_limit_gets_429_envelope(make_client):
    client = make_client(rate_limit_per_minute=2)
    client.get("/health")
    client.get("/health")
    response = client.get("/health")
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"
    assert 1 <= int(response.headers["Retry-After"]) <= 60
    assert response.headers["X-Request-Id"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_forwarded_for_ignored_from_untrusted_connection(make_client):
    client = make_client(rate_limit_per_minute=2)
    statuses = [
        client.get("/health", headers={"X-Forwarded-For": f"1.1.1.{i}"}).status_code
        for i in range(3)
    ]
    assert statuses == [200, 200, 429]


def test_forwarded_for_used_from_trusted_proxy(make_client):
    client = make_client(rate_limit_per_minute=2, trusted_proxies="testclient")
    statuses = [
        client.get("/health", headers={"X-Forwarded-For": ip}).status_code
        for ip in ("1.1.1.1", "2.2.2.2", "3.3.3.3", "1.1.1.1", "1.1.1.1")
    ]
    assert statuses == [200, 200, 200, 200, 429]


def test_default_limit_is_120():
    from app.config import Settings

    assert (
        Settings(_env_file=None, database_url="postgresql+psycopg://u:p@h/d").rate_limit_per_minute
        == 120
    )
