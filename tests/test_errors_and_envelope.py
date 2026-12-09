import pytest

from app import errors
from app.errors import AppError

ALL_ERRORS = [
    cls
    for cls in vars(errors).values()
    if isinstance(cls, type) and issubclass(cls, AppError) and cls is not AppError
]


def test_unknown_route_is_404_envelope(make_client):
    response = make_client().get("/nope")
    body = response.json()
    assert response.status_code == 404
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["meta"]["requestId"]


def test_wrong_method_is_405_envelope(make_client):
    response = make_client().post("/health")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert "GET" in response.headers["Allow"]


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_docs_routes_are_404(make_client, path):
    response = make_client().get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_request_validation_maps_to_400_without_echoing_input(make_client):
    client = make_client()

    def echo(n: int) -> dict:
        return {"n": n}

    client.app.add_api_route("/echo", echo, methods=["GET"])
    response = client.get("/echo?n=abc")
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["details"][0]["field"] == "n"
    assert "abc" not in response.text


def test_expected_error_classes_exist():
    assert len(ALL_ERRORS) == 8


@pytest.mark.parametrize("error_class", ALL_ERRORS)
def test_app_errors_map_to_status_and_code(make_client, error_class):
    client = make_client()

    def raise_it() -> None:
        raise error_class()

    client.app.add_api_route("/raise", raise_it, methods=["GET"])
    response = client.get("/raise")
    body = response.json()
    assert response.status_code == error_class.status_code
    assert body["error"]["code"] == error_class.code
    assert body["error"]["message"] == error_class.default_message
