ORIGIN = "http://localhost:5173"


def preflight(client, origin: str):
    return client.options(
        "/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )


def test_preflight_from_allowed_origin(make_client):
    response = preflight(make_client(), ORIGIN)
    assert response.headers["Access-Control-Allow-Origin"] == ORIGIN
    methods = {m.strip() for m in response.headers["Access-Control-Allow-Methods"].split(",")}
    assert methods == {"GET", "POST", "DELETE"}
    assert "Content-Type" in response.headers["Access-Control-Allow-Headers"]
    assert "Access-Control-Allow-Credentials" not in response.headers


def test_preflight_from_other_origin_is_refused(make_client):
    response = preflight(make_client(), "http://evil.test")
    assert "Access-Control-Allow-Origin" not in response.headers


def test_request_id_header_is_exposed(make_client):
    response = make_client().get("/health", headers={"Origin": ORIGIN})
    assert "X-Request-Id" in response.headers["Access-Control-Expose-Headers"]


def test_429_still_carries_cors_headers(make_client):
    client = make_client(rate_limit_per_minute=1)
    client.get("/health", headers={"Origin": ORIGIN})
    response = client.get("/health", headers={"Origin": ORIGIN})
    assert response.status_code == 429
    assert response.headers["Access-Control-Allow-Origin"] == ORIGIN
