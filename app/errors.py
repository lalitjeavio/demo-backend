from typing import TypedDict


class ErrorDetail(TypedDict):
    field: str
    issue: str


class AppError(Exception):
    status_code: int = 500
    code: str = "INTERNAL_ERROR"
    default_message: str = "An internal error occurred"

    def __init__(self, message: str | None = None, details: list[ErrorDetail] | None = None):
        self.message = message or self.default_message
        self.details: list[ErrorDetail] = details or []
        super().__init__(self.message)


class ValidationError(AppError):
    status_code = 400
    code = "VALIDATION_ERROR"
    default_message = "The request is not valid"


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"
    default_message = "The resource was not found"


class MethodNotAllowedError(AppError):
    status_code = 405
    code = "METHOD_NOT_ALLOWED"
    default_message = "The method is not allowed for this route"


class InvalidExpressionError(AppError):
    status_code = 422
    code = "INVALID_EXPRESSION"
    default_message = "The expression is not valid"


class DivisionByZeroError(AppError):
    status_code = 422
    code = "DIVISION_BY_ZERO"
    default_message = "Division by zero"


class ResultOutOfRangeError(AppError):
    status_code = 422
    code = "RESULT_OUT_OF_RANGE"
    default_message = "The result is too large"


class RateLimitedError(AppError):
    status_code = 429
    code = "RATE_LIMITED"
    default_message = "Too many requests"


class InternalError(AppError):
    status_code = 500
    code = "INTERNAL_ERROR"
    default_message = "An internal error occurred"
