import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy.exc

from app.calculations.schemas import MAX_PAGE
from app.db import get_session


def test_post_creates_and_saves(make_client, count_rows):
    response = make_client().post("/calculations", json={"expression": "200+10%"})
    body = response.json()
    assert response.status_code == 201
    assert body["data"]["expression"] == "200+10%" and body["data"]["result"] == "220"
    assert body["data"]["createdAt"].endswith("Z")
    assert body["meta"]["requestId"] == response.headers["X-Request-Id"]
    assert count_rows() == 1


@pytest.mark.parametrize(
    ("expression", "status", "code"),
    [
        ("5+", 422, "INVALID_EXPRESSION"),
        ("1/0", 422, "DIVISION_BY_ZERO"),
        ("999999999999999+1", 422, "RESULT_OUT_OF_RANGE"),
    ],
)
def test_failed_calculations_are_not_saved(make_client, count_rows, expression, status, code):
    response = make_client().post("/calculations", json={"expression": expression})
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert count_rows() == 0


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"expression": 5},
        {"expression": ""},
        {"expression": "1" * 201},
        {"expression": "2 + 3"},
        {"expression": "2×3"},
        {"expression": "÷"},
        {"expression": "1+1\n"},
        {"expression": "1+1", "extra": 1},
    ],
)
def test_post_validation_errors(make_client, count_rows, payload):
    response = make_client().post("/calculations", json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert count_rows() == 0


def test_post_malformed_json_is_400(make_client, count_rows):
    response = make_client().post(
        "/calculations", content="{not json", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert count_rows() == 0


def test_post_wrong_content_type_is_400(make_client, count_rows):
    response = make_client().post(
        "/calculations", content='{"expression": "1+1"}', headers={"Content-Type": "text/plain"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert count_rows() == 0


def test_post_accepts_exactly_200_characters(make_client):
    expression = "1+" * 99 + "11"
    assert len(expression) == 200
    response = make_client().post("/calculations", json={"expression": expression})
    assert response.status_code == 201


def seed_three(seed_calculation):
    base = datetime(2026, 1, 1, tzinfo=UTC)
    return [
        seed_calculation(f"{i}+0", str(i), created_at=base + timedelta(minutes=i))
        for i in (1, 2, 3)
    ]


def test_get_lists_newest_first_with_pagination(make_client, seed_calculation):
    seed_three(seed_calculation)
    client = make_client()
    first = client.get("/calculations?page=1&pageSize=2").json()
    assert [row["expression"] for row in first["data"]] == ["3+0", "2+0"]
    assert first["pagination"] == {"page": 1, "pageSize": 2, "totalItems": 3, "totalPages": 2}
    second = client.get("/calculations?page=2&pageSize=2").json()
    assert [row["expression"] for row in second["data"]] == ["1+0"]


def test_get_defaults_and_bounds(make_client, seed_calculation):
    seed_three(seed_calculation)
    client = make_client()
    body = client.get("/calculations").json()
    assert body["pagination"]["pageSize"] == 20 and body["pagination"]["page"] == 1
    for query in ("page=0", "pageSize=0", "pageSize=101"):
        response = client.get(f"/calculations?{query}")
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get("/calculations?pageSize=100").status_code == 200


def test_get_rejects_page_beyond_max_page_with_400_not_500(make_client):
    client = make_client()
    assert client.get(f"/calculations?page={MAX_PAGE}").status_code == 200
    for query in (f"page={MAX_PAGE + 1}", "page=100000000000000000&pageSize=100"):
        response = client.get(f"/calculations?{query}")
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_get_excludes_soft_deleted_rows(make_client, seed_calculation):
    seed_calculation("1+1", "2")
    seed_calculation("2+2", "4", deleted_at=datetime.now(UTC))
    body = make_client().get("/calculations").json()
    assert [row["expression"] for row in body["data"]] == ["1+1"]
    assert body["pagination"]["totalItems"] == 1


def test_empty_list_has_zero_total_pages(make_client):
    body = make_client().get("/calculations").json()
    assert body["data"] == []
    assert body["pagination"] == {"page": 1, "pageSize": 20, "totalItems": 0, "totalPages": 0}


def test_unexpected_database_failure_is_generic_500(make_client):
    client = make_client()

    def broken_session():
        raise sqlalchemy.exc.OperationalError("SELECT secret", {}, Exception("host db.internal"))
        yield

    client.app.dependency_overrides[get_session] = broken_session
    response = client.get("/calculations")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret" not in response.text and "db.internal" not in response.text


def test_creation_logs_id_not_body(make_client, caplog):
    with caplog.at_level(logging.INFO):
        make_client().post("/calculations", json={"expression": "123+456"})
    created = [r for r in caplog.records if r.getMessage() == "calculation created"]
    assert len(created) == 1 and created[0].calculation_id
    assert not any("123+456" in r.getMessage() for r in caplog.records)


def test_delete_one_returns_204_and_row_leaves_the_list(make_client, seed_calculation, count_rows):
    first = seed_calculation("1+1", "2")
    seed_calculation("2+2", "4")
    client = make_client()
    response = client.delete(f"/calculations/{first}")
    assert response.status_code == 204 and response.content == b""
    listed = client.get("/calculations").json()["data"]
    assert [row["expression"] for row in listed] == ["2+2"]
    assert count_rows(include_deleted=True) == 2


def test_delete_unknown_or_already_deleted_is_404(make_client, seed_calculation):
    client = make_client()
    unknown = client.delete(f"/calculations/{uuid.uuid4()}")
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "NOT_FOUND"
    row = seed_calculation("1+1", "2")
    assert client.delete(f"/calculations/{row}").status_code == 204
    again = client.delete(f"/calculations/{row}")
    assert again.status_code == 404 and again.json()["error"]["code"] == "NOT_FOUND"


def test_delete_non_uuid_is_400(make_client):
    response = make_client().delete("/calculations/abc")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_clear_all_returns_204_and_list_is_empty(make_client, seed_calculation, count_rows):
    seed_calculation("1+1", "2")
    seed_calculation("2+2", "4")
    client = make_client()
    response = client.delete("/calculations")
    assert response.status_code == 204
    assert client.get("/calculations").json()["data"] == []
    assert count_rows(include_deleted=True) == 2


def test_clear_all_on_empty_history_is_204(make_client):
    assert make_client().delete("/calculations").status_code == 204


def test_204_responses_still_carry_request_id_and_security_headers(make_client):
    response = make_client().delete("/calculations")
    assert response.headers["X-Request-Id"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("expression", ["٣+٣", "１+１", "1+1 "])
def test_non_ascii_digits_and_spaces_are_rejected(make_client, count_rows, expression):
    response = make_client().post("/calculations", json={"expression": expression})
    assert response.status_code == 400 and count_rows() == 0


def test_tiny_negative_result_is_saved_and_returned_as_plain_zero(make_client):
    response = make_client().post("/calculations", json={"expression": "-0.00000000001+0"})
    assert response.status_code == 201 and response.json()["data"]["result"] == "0"


def test_non_numeric_page_is_400(make_client):
    response = make_client().get("/calculations?page=abc")
    assert response.status_code == 400
    assert "abc" not in response.text
