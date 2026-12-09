from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.envelope import error_body
from app.errors import (
    AppError,
    ErrorDetail,
    InternalError,
    MethodNotAllowedError,
    NotFoundError,
    ValidationError,
)

HTTP_NOT_FOUND = 404
HTTP_METHOD_NOT_ALLOWED = 405
HTTP_SERVER_ERROR = 500


def error_response(
    request_id: str, error: AppError, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        error_body(error, request_id),
        status_code=error.status_code,
        headers=dict(headers) if headers else None,
    )


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")


def _validation_details(exc: RequestValidationError) -> list[ErrorDetail]:
    details: list[ErrorDetail] = []
    for item in exc.errors():
        location = item.get("loc") or ()
        field = str(location[-1]) if location else "body"
        details.append({"field": field, "issue": str(item.get("msg", "invalid"))})
    return details


def _http_error(exc: StarletteHTTPException) -> AppError:
    if exc.status_code == HTTP_NOT_FOUND:
        return NotFoundError()
    if exc.status_code == HTTP_METHOD_NOT_ALLOWED:
        return MethodNotAllowedError()
    if exc.status_code < HTTP_SERVER_ERROR:
        return ValidationError()
    return InternalError()


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return error_response(_request_id(request), exc)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        error = ValidationError(details=_validation_details(exc))
        return error_response(_request_id(request), error)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        headers = exc.headers if exc.status_code < HTTP_SERVER_ERROR else None
        return error_response(_request_id(request), _http_error(exc), headers)
