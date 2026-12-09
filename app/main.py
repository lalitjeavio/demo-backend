from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.calculations.router import router as calculations_router
from app.config import Settings
from app.db import create_db_engine, create_session_factory
from app.error_handlers import register_error_handlers
from app.health.router import router as health_router
from app.logging_config import configure_logging
from app.middleware import (
    RateLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.rate_limiter import FixedWindowCounter


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    engine = create_db_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    # Order, outermost first: security headers, request ID and logging (which turns an
    # escaped exception into the 500 envelope, so that response still gets the security
    # headers), CORS, rate limit. The last middleware added is the outermost.
    app.add_middleware(
        RateLimitMiddleware,
        limiter=FixedWindowCounter(settings.rate_limit_per_minute),
        trusted_proxies=settings.trusted_proxy_addresses,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
        expose_headers=["X-Request-Id"],
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(calculations_router)
    return app
