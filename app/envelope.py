from typing import Any

from app.errors import AppError


def success_body(
    data: Any, request_id: str, pagination: dict[str, int] | None = None
) -> dict[str, Any]:
    body: dict[str, Any] = {"data": data, "meta": {"requestId": request_id}}
    if pagination is not None:
        body["pagination"] = pagination
    return body


def error_body(error: AppError, request_id: str) -> dict[str, Any]:
    return {
        "error": {"code": error.code, "message": error.message, "details": error.details},
        "meta": {"requestId": request_id},
    }
