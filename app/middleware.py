import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.error_handlers import error_response
from app.errors import InternalError, RateLimitedError
from app.logging_config import request_id_var
from app.rate_limiter import FixedWindowCounter

logger = logging.getLogger("app.request")

HTTP_CLIENT_ERROR = 400
HTTP_SERVER_ERROR = 500
MS_PER_SECOND = 1000
HEALTH_PATH = "/health"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), usb=(), payment=()",
}


def _level_for(status: int) -> int:
    if status >= HTTP_SERVER_ERROR:
        return logging.ERROR
    if status >= HTTP_CLIENT_ERROR:
        return logging.WARNING
    return logging.INFO


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                logger.error("unhandled exception", exc_info=True)
                response = error_response(request_id, InternalError())
            response.headers["X-Request-Id"] = request_id
            self._log(request, response.status_code, started)
            return response
        finally:
            request_id_var.reset(token)

    @staticmethod
    def _log(request: Request, status: int, started: float) -> None:
        if request.url.path == HEALTH_PATH and status < HTTP_CLIENT_ERROR:
            return
        logger.log(
            _level_for(status),
            "request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": status,
                "duration_ms": round((time.perf_counter() - started) * MS_PER_SECOND, 2),
            },
        )


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        if "server" in response.headers:
            del response.headers["server"]
        return response


FORWARDED_FOR = "X-Forwarded-For"


def client_ip(request: Request, trusted_proxies: frozenset[str]) -> str:
    connection_ip = request.client.host if request.client else "unknown"
    forwarded = request.headers.get(FORWARDED_FOR)
    if connection_ip not in trusted_proxies or not forwarded:
        return connection_ip
    for address in reversed([part.strip() for part in forwarded.split(",")]):
        if address and address not in trusted_proxies:
            return address
    return connection_ip


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limiter: FixedWindowCounter, trusted_proxies: frozenset[str]) -> None:
        super().__init__(app)
        self._limiter = limiter
        self._trusted_proxies = trusted_proxies

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        ip = client_ip(request, self._trusted_proxies)
        decision = self._limiter.hit(ip)
        if decision.allowed:
            return await call_next(request)
        logger.warning("rate limit exceeded", extra={"client_ip": ip})
        return error_response(
            getattr(request.state, "request_id", ""),
            RateLimitedError(),
            {"Retry-After": str(decision.retry_after)},
        )
