# demo-backend

FastAPI + PostgreSQL service for the calculator app. It evaluates an expression, saves every
successful calculation and lists, deletes and clears the shared history.

**All routes are public by design** (one shared history, no login; approved decision D3). Do not
expose this service to the public internet.

## Prerequisites

Python 3.14, [uv](https://docs.astral.sh/uv/) and Docker.

## Setup

```bash
cp .env.example .env        # set POSTGRES_PASSWORD and use the same password in the URLs
docker compose up -d db
uv sync
uv run alembic upgrade head
```

## Run

```bash
uv run uvicorn app.main:create_app --factory --no-server-header
```

`--factory` is required because the app is built in `create_app()`.

## Test and lint

```bash
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

Tests use the `calculator_test` database from `TEST_DATABASE_URL`; the test run resets its schema.

## API

Success: `{"data": ..., "meta": {"requestId": "..."}}` (lists add `"pagination"`).
Error: `{"error": {"code", "message", "details": [{"field", "issue"}]}, "meta": {"requestId"}}`.

| Method and path | Result |
|---|---|
| `POST /calculations` `{"expression": "2+3*4"}` | 201, the saved calculation |
| `GET /calculations?page=1&pageSize=20` | 200, newest first, with `pagination` |
| `DELETE /calculations/{id}` | 204, 404 if unknown or already deleted |
| `DELETE /calculations` | 204, clears the whole history |
| `GET /health` | 200 `{"status": "ok"}` |

Error codes: `VALIDATION_ERROR` 400, `NOT_FOUND` 404, `METHOD_NOT_ALLOWED` 405,
`INVALID_EXPRESSION` 422, `DIVISION_BY_ZERO` 422, `RESULT_OUT_OF_RANGE` 422, `RATE_LIMITED` 429
(120 requests per minute per IP), `INTERNAL_ERROR` 500.

## Third-party notices

`psycopg` and `psycopg-binary` are licensed LGPL-3.0-only. They are used unmodified as
dynamically linked dependencies (an OSS-17 exception approved for E2L-1). Their license notice
must be kept with any distribution of this service (OSS-28).
