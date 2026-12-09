# E2L-1 Calculator with calculation history Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A calculator web app where the backend evaluates and saves every successful calculation, and the frontend lets the user calculate, view, reuse, delete and clear a shared history that survives a refresh.

**Architecture:** `demo-backend` (FastAPI, PostgreSQL via SQLAlchemy 2 + psycopg 3 + Alembic) is the single evaluator: a pure `Decimal` recursive-descent parser behind `POST /calculations`, plus list, delete-one and clear-all routes, an in-process 120/min/IP limiter and the org error envelope. `demo-frontend` (React 19 + Vite + Tailwind 4) builds the expression string, calls the backend only through `src/api/`, and keeps the history list in `App` (through a `useHistory` hook called by `App`). Backend is built first because the frontend consumes its API.

**Tech Stack:** Backend: Python 3.14, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2, psycopg 3, Alembic, uv, pytest, ruff, PostgreSQL (docker-compose). Frontend: Node 24, React 19, Vite, TypeScript `~6.0`, Tailwind CSS 4, ESLint 10 + Prettier, Vitest + Testing Library.

**Spec:** `docs/specs/E2L-1-calculator-history-design.md` (in this repo, on this branch). Executors read it together with this plan. This plan follows the org conventions in `.claude/conventions/design/` (including `security/`) and the stack files `backend/python/fastapi` (rules `FAPI-01..13`) and `frontend/react` (rules `REACT-01..14`). Neither repo has a Project Context of its own.

## Global Constraints

Every task's requirements implicitly include this section. Values are copied from the design.

- Python `>=3.14` (pinned to 3.14 in `.python-version`; the design's floor is 3.12+, and 3.14 satisfies it, FAPI-01), uv with `uv.lock` committed, virtual env in `.venv`, ruff (`extend-exclude = ["docs"]`), pytest with `TestClient`. `uv run pytest -q`, `uv run ruff check .`, `uv run ruff format --check .` must pass.
- Node 24, React 19, Vite, TypeScript `~6.0` with `"strict": true`, Tailwind CSS 4 (imported once in `src/index.css`), npm with committed `package-lock.json`. `npm run lint`, `npm test`, `npm run build` must pass.
- No `eval`/`exec`. `docs_url`, `redoc_url`, `openapi_url` are `None`. Uvicorn runs with `--no-server-header`.
- Limits: expression 1–200 characters from `0-9 . + - * / %`; each number at most 15 digits; results rounded half-even to 10 decimal places, trailing zeros removed, `-0` becomes `0`; `|result| >= 10^15` is refused (`RESULT_OUT_OF_RANGE`). Results are JSON strings.
- Operator order: `*` and `/` before `+` and `-`; no brackets. Percent: after `+`/`-`, a term that is a single factor `b%` means `left * b / 100`; everywhere else `b%` means `b / 100`.
- Request limit (API-35): 120 requests per minute per IP, every endpoint, fixed 60 s window, `429 RATE_LIMITED` with `Retry-After`. Client IP is the connection IP; `X-Forwarded-For` only from an address in `TRUSTED_PROXIES` (API-37).
- Success envelope `{"data", "meta": {"requestId"}}` (lists add `"pagination": {"page","pageSize","totalItems","totalPages"}`); error envelope `{"error": {"code","message","details":[{"field","issue"}]}, "meta": {"requestId"}}`. `X-Request-Id` on every response. Dates are ISO 8601 UTC.
- Error codes: `VALIDATION_ERROR` 400, `NOT_FOUND` 404, `INVALID_EXPRESSION` 422, `DIVISION_BY_ZERO` 422, `RESULT_OUT_OF_RANGE` 422, `RATE_LIMITED` 429, `INTERNAL_ERROR` 500 (generic message, never a stack trace, SQL or path), plus `METHOD_NOT_ALLOWED` 405 for the envelope of a 405.
- Pagination: `page >= 1` default 1, `1 <= pageSize <= 100` default 20, newest first (`created_at DESC, id DESC`).
- Table `calculations` (soft delete via `deleted_at`, every query filters `deleted_at IS NULL`, explicit columns, never `SELECT *`). Migration is reversible.
- All routes are public by approved decision D3 (exception to API-01 and API-05). CORS: allowlist from `CORS_ALLOWED_ORIGINS`, methods `GET, POST, DELETE`, header `Content-Type`, `allow_credentials=False`, `X-Request-Id` exposed.
- Frontend messages (exact text): "Can't divide by zero", "Invalid expression", "Number too large", "Can't reach the server, try again", "Too many requests, try again in a moment", "Saving…", "No calculations yet", "Delete all history? Yes / Cancel". Every request uses `AbortSignal.timeout(10000)`.
- No secrets in either repo. `.env.example` lists every variable with placeholders only. Generated and secret files are git-ignored by the task that creates them.
- New dependencies carry licenses MIT, BSD-3-Clause or Apache-2.0, except `psycopg` and `psycopg-binary` (LGPL-3.0-only), which the developer approved for E2L-1 under OSS-17 (recorded in the ADR). Keep their license notice (OSS-28).
- Code style: functions at most 30 lines and at most 3 parameters (soft), files at most 300 lines (soft), no commented-out code, no magic numbers (named constants), Python `snake_case`, directories `kebab-case` where a new one is created outside the stack layout. Commits use Conventional Commits `type(scope): subject`.

## Review Focus

Inputs and conditions the design implies but its main tests do not exercise. Each has a test in the owning task.

1. Chained percent: `100+10%+10%` must be `121` (each `%` is taken against the value so far), and `2*3+10%` is `6.6`. Tested in Task 4.
2. Overflow and rounding edges: `999999999999999*999999999999999` must be a clean `422 RESULT_OUT_OF_RANGE` (not a Decimal error or 500), and `-0.00000000001+0` must come back as `0`, never `-0`. Tested in Task 4.
3. Whitespace, a trailing newline or `×`/`÷` characters sent by another client: `400 VALIDATION_ERROR`, nothing saved, never a 500. Tested in Task 6.
4. Pressing `=` repeatedly while a request is pending: exactly one save request is sent. Tested in Task 11.
5. A row deleted elsewhere (API answers 404) and "Show more" after a new calculation shifted the pages: the row disappears with no error and no duplicate appears. Tested in Task 13.

## Repo map

| Order | Repo | Tasks | What changes |
|---|---|---|---|
| 1 | demo-backend | 1–7 | New FastAPI + PostgreSQL service: scaffold and settings, error envelope and middleware, rate limit and CORS, expression evaluator, database and migration, calculate and list routes, delete and clear routes. Carries the design and this plan. |
| 2 | demo-frontend | 8–13 | New React app: scaffold and tooling, API client, expression input logic, calculator UI, history UI, App wiring with history state. Uses demo-backend's API. |

## Packages this plan adds

Checked on their registries at plan time (all exist, established, normal release history, source repository present). Versions are the latest stable at that time; install with the commands in Tasks 1 and 8 (they resolve the then-current stable). OSV was not reachable from the planning environment, so Tasks 1 and 8 each include an install-time audit step (OSS-01).

| Repo | Package | Version at check | License | Registry |
|---|---|---|---|---|
| demo-backend | fastapi | 0.166.0 | MIT | https://pypi.org/project/fastapi/ |
| demo-backend | starlette | 1.10.0 | BSD-3-Clause | https://pypi.org/project/starlette/ |
| demo-backend | pydantic | 2.14.4 | MIT | https://pypi.org/project/pydantic/ |
| demo-backend | pydantic-settings | 2.16.4 | MIT | https://pypi.org/project/pydantic-settings/ |
| demo-backend | uvicorn | 0.56.0 | BSD-3-Clause | https://pypi.org/project/uvicorn/ |
| demo-backend | sqlalchemy | 2.1.10 | MIT | https://pypi.org/project/SQLAlchemy/ |
| demo-backend | psycopg[binary] (psycopg, psycopg-binary) | 3.3.10 | LGPL-3.0-only (exception approved, see ADR) | https://pypi.org/project/psycopg/ |
| demo-backend | alembic | 1.20.1 | MIT | https://pypi.org/project/alembic/ |
| demo-backend | pytest (dev) | 9.2.0 | MIT | https://pypi.org/project/pytest/ |
| demo-backend | httpx (dev, needed by TestClient) | 0.29.0 | BSD-3-Clause | https://pypi.org/project/httpx/ |
| demo-backend | ruff (dev) | 0.17.6 | MIT | https://pypi.org/project/ruff/ |
| demo-frontend | react, react-dom | 19.3.1 | MIT | https://www.npmjs.com/package/react |
| demo-frontend | vite | 8.4.2 | MIT | https://www.npmjs.com/package/vite |
| demo-frontend | @vitejs/plugin-react | 6.3.1 | MIT | https://www.npmjs.com/package/@vitejs/plugin-react |
| demo-frontend | typescript (pinned `~6.0`, resolves 6.0.3; latest is 7.0.2 but typescript-eslint 8 supports `<6.1`) | 6.0.3 | Apache-2.0 | https://www.npmjs.com/package/typescript |
| demo-frontend | tailwindcss, @tailwindcss/vite | 4.3.5 | MIT | https://www.npmjs.com/package/tailwindcss |
| demo-frontend | eslint, @eslint/js | 10.16.0, 10.0.1 | MIT | https://www.npmjs.com/package/eslint |
| demo-frontend | typescript-eslint | 8.75.0 | MIT | https://www.npmjs.com/package/typescript-eslint |
| demo-frontend | eslint-plugin-react-hooks | 7.1.1 | MIT | https://www.npmjs.com/package/eslint-plugin-react-hooks |
| demo-frontend | eslint-config-prettier | 10.2.0 | MIT | https://www.npmjs.com/package/eslint-config-prettier |
| demo-frontend | globals | 17.15.0 | MIT | https://www.npmjs.com/package/globals |
| demo-frontend | prettier | 3.10.2 | MIT | https://www.npmjs.com/package/prettier |
| demo-frontend | vitest | 5.1.2 | MIT | https://www.npmjs.com/package/vitest |
| demo-frontend | jsdom | 31.0.1 | MIT | https://www.npmjs.com/package/jsdom |
| demo-frontend | @testing-library/react, /dom, /jest-dom, /user-event | 16.3.3, 10.4.2, 8.0.0, 14.6.14 | MIT | https://www.npmjs.com/package/@testing-library/react |
| demo-frontend | @types/react, @types/react-dom, @types/node (`^24`) | 19.3.3, 19.3.0, 24.19.4 | MIT | https://www.npmjs.com/package/@types/react |

---

## Repo 1: demo-backend

### Task 1 [demo-backend]: Project scaffold and settings

**Files:**
- Create: `pyproject.toml`, `.python-version`, `uv.lock` (generated), `.gitignore`, `.env.example`, `docker-compose.yml`, `docker/initdb/01-create-test-db.sql`, `app/__init__.py`, `app/config.py`, `tests/test_config.py`
- Modify: `README.md` (currently one line; setup, run, test sections are completed in Task 7)

**Interfaces:**
- Produces: `app.config.Settings` (pydantic-settings `BaseSettings`, `model_config = SettingsConfigDict(env_file=".env", extra="ignore")`) with fields `database_url: str` (required), `cors_allowed_origins: str = ""`, `rate_limit_per_minute: int = Field(default=120, ge=1)`, `trusted_proxies: str = ""`, `log_level: str = "INFO"`; properties `cors_origins: list[str]` and `trusted_proxy_addresses: frozenset[str]` (comma-split, stripped, empty items dropped).

- [ ] **Step 1: Create the tooling files and install dependencies**

`.python-version` holds the single line `3.14` so `uv` creates `.venv` on Python 3.14 (commit it).

`pyproject.toml` (the `dependencies` list is filled by `uv add`):
```toml
[project]
name = "demo-backend"
version = "0.1.0"
requires-python = ">=3.14"
dependencies = []

[tool.ruff]
line-length = 100
extend-exclude = ["docs"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```
Run: `uv add fastapi starlette pydantic pydantic-settings uvicorn sqlalchemy "psycopg[binary]" alembic` then `uv add --dev pytest httpx ruff`. Commit `uv.lock`.

`.gitignore`: `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.env`, `.env.*` followed by `!.env.example`.

`.env.example` (placeholders only): `DATABASE_URL=postgresql+psycopg://calculator:change-me@localhost:5432/calculator`, `TEST_DATABASE_URL=postgresql+psycopg://calculator:change-me@localhost:5432/calculator_test`, `POSTGRES_PASSWORD=change-me`, `CORS_ALLOWED_ORIGINS=http://localhost:5173`, `RATE_LIMIT_PER_MINUTE=120`, `TRUSTED_PROXIES=`, `LOG_LEVEL=INFO`.

`docker-compose.yml`: one service `db`, image `postgres:17-alpine`, `POSTGRES_USER=calculator`, `POSTGRES_DB=calculator`, `POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env}` (no default secret), port `127.0.0.1:5432:5432`, a named volume for data, and `./docker/initdb:/docker-entrypoint-initdb.d:ro`. `docker/initdb/01-create-test-db.sql` holds `CREATE DATABASE calculator_test;`.

- [ ] **Step 2: Write the failing tests** in `tests/test_config.py`

```python
import pytest
from pydantic import ValidationError

from app.config import Settings

URL = "postgresql+psycopg://u:p@localhost/db"


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_defaults():
    settings = Settings(_env_file=None, database_url=URL)
    assert settings.rate_limit_per_minute == 120
    assert settings.cors_origins == []
    assert settings.trusted_proxy_addresses == frozenset()
    assert settings.log_level == "INFO"


def test_comma_separated_lists_are_split_and_stripped():
    settings = Settings(
        _env_file=None, database_url=URL,
        cors_allowed_origins="http://a.test, http://b.test,", trusted_proxies="10.0.0.1 ,10.0.0.2",
    )
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
    assert settings.trusted_proxy_addresses == frozenset({"10.0.0.1", "10.0.0.2"})


def test_rate_limit_must_be_positive():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=URL, rate_limit_per_minute=0)
```

- [ ] **Step 3: Run test to verify it fails**

Run: `uv run pytest tests/test_config.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.config'`

- [ ] **Step 4: Implement `Settings` in `app/config.py`** as specified in Interfaces. Constants for defaults (`DEFAULT_RATE_LIMIT_PER_MINUTE = 120`). No work at import time.

- [ ] **Step 5: Run tests and linters**

Run: `uv run pytest -q && uv run ruff check . && uv run ruff format --check .`
Expected: 4 passed, ruff clean.

- [ ] **Step 6: Dependency audit (OSS-01)**

Run: `uv export --no-hashes --no-emit-project -o <scratch>/reqs.txt` then `uvx pip-audit -r <scratch>/reqs.txt` (scratch is outside the repo).
Expected: no Critical or High finding. Any finding is fixed by upgrading to the patched version, or reported in the PR.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml uv.lock .gitignore .env.example docker-compose.yml docker app/__init__.py app/config.py tests/test_config.py README.md
git commit -m "chore(scaffold): add uv project, settings and local postgres compose"
```

### Task 2 [demo-backend]: Error envelope, request context, security headers and health route

**Files:**
- Create: `app/errors.py`, `app/envelope.py`, `app/error_handlers.py`, `app/logging_config.py`, `app/middleware.py`, `app/main.py`, `app/health/__init__.py`, `app/health/router.py`, `tests/conftest.py`, `tests/test_errors_and_envelope.py`, `tests/test_middleware.py`, `tests/health/test_health_api.py`

**Interfaces:**
- Consumes: `Settings` from Task 1.
- Produces:
  - `app.errors`: `ErrorDetail` (`TypedDict` with `field: str`, `issue: str`); `AppError(Exception)` with `status_code: int`, `code: str`, `default_message: str`, `__init__(self, message: str | None = None, details: list[ErrorDetail] | None = None)`. Subclasses: `ValidationError` 400 `VALIDATION_ERROR`, `NotFoundError` 404 `NOT_FOUND`, `MethodNotAllowedError` 405 `METHOD_NOT_ALLOWED`, `InvalidExpressionError` 422 `INVALID_EXPRESSION`, `DivisionByZeroError` 422 `DIVISION_BY_ZERO`, `ResultOutOfRangeError` 422 `RESULT_OUT_OF_RANGE`, `RateLimitedError` 429 `RATE_LIMITED`, `InternalError` 500 `INTERNAL_ERROR` (default message "An internal error occurred").
  - `app.envelope`: `success_body(data: Any, request_id: str, pagination: dict[str, int] | None = None) -> dict[str, Any]`; `error_body(error: AppError, request_id: str) -> dict[str, Any]`.
  - `app.error_handlers`: `error_response(request_id: str, error: AppError, headers: Mapping[str, str] | None = None) -> JSONResponse`; `register_error_handlers(app: FastAPI) -> None` (maps `AppError`, `RequestValidationError` to `ValidationError` with `details=[{"field": <last loc item or "body">, "issue": <pydantic msg>}]` and never the input value, starlette `HTTPException` 404/405 to `NotFoundError`/`MethodNotAllowedError` keeping the exception's headers such as `Allow`, any other HTTPException to `ValidationError` below 500 and `InternalError` otherwise, and bare `Exception` to `InternalError`).
  - `app.logging_config`: `request_id_var: ContextVar[str | None]`, `JsonLogFormatter(logging.Formatter)` (one JSON object per record: `timestamp` UTC ISO 8601, `level`, `message`, `request_id` from the context var, the known extras `method path status duration_ms calculation_id client_ip`, and `stack` from `exc_info`), `configure_logging(level: str) -> None`.
  - `app.middleware`: `RequestContextMiddleware`, `SecurityHeadersMiddleware` (both Starlette `BaseHTTPMiddleware`). Request context generates a fresh UUID4 per request (a client-supplied `X-Request-Id` is ignored), stores it in `request.state.request_id` and `request_id_var`, sets the `X-Request-Id` response header, logs method, path (no query string), status and duration (INFO below 400, WARN for 4xx, ERROR for 5xx; no INFO line for a 2xx `GET /health`), and catches any exception escaping the app: logs it at ERROR with the stack and returns the 500 envelope itself, so the response still passes outward through the other middleware.
  - `app.main.create_app(settings: Settings | None = None) -> FastAPI` (`settings=None` builds `Settings()`). Registers, outermost first: request context, logging config applied once, security headers, then error handlers and the health router. `docs_url=redoc_url=openapi_url=None`.
  - Test fixtures in `tests/conftest.py`: `database_url` (returns a dummy `postgresql+psycopg://...` string for now; Task 5 replaces it with the real test database) and `make_client(**settings_overrides) -> TestClient` (builds `Settings(_env_file=None, database_url=..., cors_allowed_origins="http://localhost:5173", rate_limit_per_minute=1000, **overrides)` and `TestClient(create_app(settings))`).

- [ ] **Step 1: Write the failing tests**

`tests/health/test_health_api.py`:
```python
import uuid


def test_health_returns_envelope_and_request_id(make_client):
    response = make_client().get("/health")
    body = response.json()
    assert response.status_code == 200
    assert body["data"] == {"status": "ok"}
    assert body["meta"]["requestId"] == response.headers["X-Request-Id"]
    uuid.UUID(body["meta"]["requestId"])
```

`tests/test_middleware.py` (names and assertions; write the bodies):
- `test_client_supplied_request_id_is_replaced`: send `X-Request-Id: evil\r\nx`-like value `"evil"`; the response id is a new UUID, not `"evil"`.
- `test_security_headers_on_success_and_error`: for `GET /health` and `GET /nope`, `X-Content-Type-Options == "nosniff"`, `X-Frame-Options == "DENY"`, `Content-Security-Policy == "default-src 'none'; frame-ancestors 'none'"`, `Referrer-Policy == "no-referrer"`, `Cache-Control == "no-store"`, and `"server" not in response.headers`.
- `test_unexpected_exception_returns_generic_500`: add `app.add_api_route("/boom", ...)` raising `RuntimeError("secret detail")` to the app inside the test; response is 500, `error.code == "INTERNAL_ERROR"`, message equals the generic default, `"secret detail"` and `"Traceback"` are not in `response.text`, `X-Request-Id` and the security headers are present, and `caplog` holds an ERROR record with `exc_info`.
- `test_log_levels`: 200 on `/` style route logs INFO, 404 logs WARNING, 500 logs ERROR, and a 200 `GET /health` produces no INFO request record.
- `test_json_log_formatter_outputs_valid_json_with_request_id`: format a record while `request_id_var` is set; `json.loads` succeeds and has `request_id`, `level`, `timestamp`.

`tests/test_errors_and_envelope.py`:
- `test_unknown_route_is_404_envelope`: `GET /nope` → 404, `error.code == "NOT_FOUND"`, `meta.requestId` present.
- `test_wrong_method_is_405_envelope`: `POST /health` → 405, `error.code == "METHOD_NOT_ALLOWED"`, `Allow` header kept.
- `test_docs_routes_are_404`: `/docs`, `/redoc`, `/openapi.json` → 404 envelope.
- `test_request_validation_maps_to_400_without_echoing_input`: add a test route `GET /echo` with `n: int`; `GET /echo?n=abc` → 400, `VALIDATION_ERROR`, `details[0]["field"] == "n"`, `"abc"` not in `response.text`.
- `test_app_errors_map_to_status_and_code` parametrized over every `AppError` subclass (raised by a test route): response status and `error.code` equal the class attributes; `error.message` equals the default message.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_middleware.py tests/test_errors_and_envelope.py tests/health -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.main'` (or `app.errors`)

- [ ] **Step 3: Implement the modules listed in Interfaces**, in this order: `errors.py`, `envelope.py`, `logging_config.py`, `error_handlers.py`, `middleware.py`, `health/router.py` (plain `def`, returns `JSONResponse(success_body({"status": "ok"}, request_id))`; a Pydantic `HealthOut` model with `extra="forbid"` shapes `data`), `main.py`. Add middleware with `app.add_middleware` in reverse order (the last one added is the outermost): add security headers first, then request context. A comment in `create_app` states the intended order: request ID, logging, security headers, CORS (Task 3), rate limit (Task 3). Never log request bodies or `DATABASE_URL`.

- [ ] **Step 4: Run tests and linters**

Run: `uv run pytest -q && uv run ruff check . && uv run ruff format --check .`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat(api): add error envelope, request context, security headers and health route"
```

### Task 3 [demo-backend]: Rate limiter and CORS

**Files:**
- Create: `app/rate_limiter.py`, `tests/test_rate_limiter.py`, `tests/test_cors.py`
- Modify: `app/middleware.py` (add `RateLimitMiddleware` and `client_ip`), `app/main.py` (register CORS and rate limit), `tests/test_middleware.py` (add rate-limit tests)

**Interfaces:**
- Consumes: `create_app`, `error_response`, `RateLimitedError`, `Settings.rate_limit_per_minute`, `Settings.trusted_proxy_addresses`, `Settings.cors_origins`.
- Produces:
  - `app.rate_limiter`: constants `WINDOW_SECONDS = 60`, `MAX_TRACKED_CLIENTS = 10_000`; `@dataclass(frozen=True) RateLimitDecision(allowed: bool, retry_after: int)`; `FixedWindowCounter(limit: int, clock: Callable[[], float] = time.monotonic, max_clients: int = MAX_TRACKED_CLIENTS)` with `hit(key: str) -> RateLimitDecision` and a `size` property (number of tracked keys). A key's window starts at its first hit and lasts 60 s. `retry_after` is the whole seconds (at least 1) to the window end. Expired windows are pruned on hit; if the table is still at `max_clients`, the oldest-inserted key is evicted, so memory stays bounded.
  - `app.middleware.client_ip(request: Request, trusted_proxies: frozenset[str]) -> str`: the connection IP (`request.client.host`); when that address is in `trusted_proxies` and `X-Forwarded-For` is present, walk the list from the right, skip trusted addresses, and return the first untrusted one (fall back to the connection IP).
  - `app.middleware.RateLimitMiddleware(app, limiter: FixedWindowCounter, trusted_proxies: frozenset[str])`: on a refused hit returns `error_response` with `RateLimitedError` and a `Retry-After` header, and logs a WARN `rate limit exceeded` with `client_ip` (WEB-70). Applies to every route, `/health` included.

- [ ] **Step 1: Write the failing tests**

`tests/test_rate_limiter.py` (fake clock: a list or small class whose `now` the test advances):
```python
def test_allows_up_to_limit_then_refuses_with_retry_after():
    clock = FakeClock(100.0)
    counter = FixedWindowCounter(limit=2, clock=clock)
    assert counter.hit("a").allowed and counter.hit("a").allowed
    refused = counter.hit("a")
    assert not refused.allowed and 1 <= refused.retry_after <= 60


def test_window_resets_after_sixty_seconds():
    ...  # advance 60.1 s: allowed again

def test_keys_are_counted_separately():
    ...

def test_memory_is_bounded():
    counter = FixedWindowCounter(limit=5, clock=FakeClock(0.0), max_clients=3)
    for i in range(10):
        counter.hit(f"ip-{i}")
    assert counter.size <= 3

def test_expired_windows_are_pruned():
    ...  # hit "a", advance 61 s, hit "b": size == 1
```

Add to `tests/test_middleware.py`, using `make_client(rate_limit_per_minute=2)`:
- `test_request_over_limit_gets_429_envelope`: third `GET /health` → 429, `error.code == "RATE_LIMITED"`, `Retry-After` is an integer string 1–60, `X-Request-Id` and security headers present.
- `test_forwarded_for_ignored_from_untrusted_connection`: three requests with different `X-Forwarded-For` values still hit the limit (identity is the connection IP).
- `test_forwarded_for_used_from_trusted_proxy`: with `trusted_proxies="testclient"` (the TestClient's host), requests with three different `X-Forwarded-For` values are all allowed, and a fourth with a repeated value is refused when the limit is 2 (per forwarded client).
- `test_default_limit_is_120`: `Settings(_env_file=None, database_url=URL).rate_limit_per_minute == 120` (the "request 121 returns 429" behaviour is covered by the small configured limit above).

`tests/test_cors.py`, with `cors_allowed_origins="http://localhost:5173"`:
- preflight `OPTIONS /health` with `Origin: http://localhost:5173` and `Access-Control-Request-Method: GET` → `Access-Control-Allow-Origin == "http://localhost:5173"`, allowed methods only `GET, POST, DELETE` (no `PUT`, no `PATCH`), allowed headers contain `Content-Type`, no `Access-Control-Allow-Credentials`.
- the same preflight from `http://evil.test` has no `Access-Control-Allow-Origin`.
- `GET /health` from the allowed origin has `Access-Control-Expose-Headers` containing `X-Request-Id`.
- a 429 response to an allowed origin still carries `Access-Control-Allow-Origin` (the browser must be able to read it).

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_rate_limiter.py tests/test_cors.py tests/test_middleware.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.rate_limiter'` and 404-style failures for CORS.

- [ ] **Step 3: Implement** `FixedWindowCounter`, `client_ip`, `RateLimitMiddleware`, and register in `create_app`: `CORSMiddleware(allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"], allow_credentials=False, expose_headers=["X-Request-Id"])` sits inside security headers and outside the rate limit, so a 429 carries CORS headers. Build one `FixedWindowCounter` per app inside `create_app`, never at import time.

- [ ] **Step 4: Run tests and linters**

Run: `uv run pytest -q && uv run ruff check . && uv run ruff format --check .`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat(api): add per-ip rate limit and cors allowlist"
```

### Task 4 [demo-backend]: Expression evaluator

**Files:**
- Create: `app/calculations/__init__.py`, `app/calculations/expression.py`, `tests/calculations/test_expression.py`

**Interfaces:**
- Consumes: `InvalidExpressionError`, `DivisionByZeroError`, `ResultOutOfRangeError` from Task 2.
- Produces (pure module, no FastAPI or DB imports, never `eval`/`exec`):
  - `evaluate_expression(expression: str) -> Decimal`: parse and compute in a local `decimal` context with 28-digit precision, then return the result rounded half-even to 10 decimal places (never `-0`).
  - `format_decimal(value: Decimal) -> str`: plain notation (`format(value, "f")`), trailing zeros and a trailing point removed, `-0` becomes `0`. Never exponent notation.
  - Constants `MAX_NUMBER_DIGITS = 15`, `RESULT_LIMIT = Decimal(10) ** 15`, `RESULT_PLACES = Decimal("1e-10")`.

- [ ] **Step 1: Write the failing tests** in `tests/calculations/test_expression.py`

```python
from decimal import Decimal

import pytest

from app.calculations.expression import evaluate_expression, format_decimal
from app.errors import DivisionByZeroError, InvalidExpressionError, ResultOutOfRangeError


def calc(expression: str) -> str:
    return format_decimal(evaluate_expression(expression))


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2+3*4", "14"), ("10-4/2", "8"), ("2*3+4", "10"),
        ("200+10%", "220"), ("200-10%", "180"), ("200*10%", "20"), ("200/10%", "2000"),
        ("50%", "0.5"), ("5+3*10%", "5.3"), ("2*100+10%", "220"),
        ("100+10%+10%", "121"), ("2*3+10%", "6.6"),          # Review Focus 1
        ("0.1+0.2", "0.3"), (".5+1", "1.5"), ("1/3", "0.3333333333"),
        ("-5+3", "-2"), ("5*-3", "-15"), ("5--3", "8"), ("-5+10%", "-5.5"),
        ("999999999999999", "999999999999999"),               # 15 digits is the maximum
        ("-0.00000000001+0", "0"),                            # Review Focus 2: no -0
        ("0*-5", "0"),
    ],
)
def test_valid_expressions(expression, expected):
    assert calc(expression) == expected


@pytest.mark.parametrize("expression", ["5+", "+", "-", "1..2", "1.2.3", "5**2", "%5", "5%%", "5%5",
                                        "1234567890123456", "5.", "", "2 + 3", "4+-"])
def test_malformed_input_is_invalid_expression(expression):
    with pytest.raises(InvalidExpressionError):
        evaluate_expression(expression)


@pytest.mark.parametrize("expression", ["1/0", "5/0%", "0/0", "2*3/0"])
def test_division_by_zero(expression):
    with pytest.raises(DivisionByZeroError):
        evaluate_expression(expression)


@pytest.mark.parametrize("expression", ["999999999999999+1", "999999999999999*999999999999999"])
def test_result_at_or_above_1e15_is_out_of_range(expression):   # Review Focus 2
    with pytest.raises(ResultOutOfRangeError):
        evaluate_expression(expression)


def test_format_decimal_never_uses_exponent_or_trailing_zeros():
    assert format_decimal(Decimal("1E+2")) == "100"
    assert format_decimal(Decimal("0.3000000000")) == "0.3"
    assert format_decimal(Decimal("-0E-10")) == "0"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/calculations/test_expression.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.calculations.expression'`

- [ ] **Step 3: Implement `app/calculations/expression.py`**

Tokenizer: scan the string; a run of digits and `.` is one number token that must match `^(\d+(\.\d+)?|\.\d+)$` and hold at most 15 digits (otherwise `InvalidExpressionError`); `+ - * / %` are operator tokens; any other character is `InvalidExpressionError`. Parser: recursive descent over the grammar in the design (`expression`, `term`, `factor`). The percent rule is the algorithm the signature does not fix, so its shape is:

```python
def _parse_factor(self) -> tuple[Decimal, bool]:
    """'-'? number '%'? -> (signed number, has_percent)."""

def _parse_term(self) -> tuple[Decimal, Decimal | None]:
    number, has_percent = self._parse_factor()
    value = number / 100 if has_percent else number
    percent_base = number if has_percent else None      # only a single factor keeps it
    while self._peek() in ("*", "/"):
        operator = self._advance()
        number, has_percent = self._parse_factor()
        operand = number / 100 if has_percent else number
        value = value * operand if operator == "*" else self._divide(value, operand)
        percent_base = None
    return value, percent_base

def _parse_expression(self) -> Decimal:
    total, _ = self._parse_term()
    while self._peek() in ("+", "-"):
        operator = self._advance()
        term_value, percent_base = self._parse_term()
        addend = total * percent_base / 100 if percent_base is not None else term_value
        total = total + addend if operator == "+" else total - addend
    return total
```
`_divide` raises `DivisionByZeroError` when the divisor is `0`. After `_parse_expression`, any remaining token is `InvalidExpressionError`; running out of tokens where a number is needed is also `InvalidExpressionError`. Finalising: if `abs(value) >= RESULT_LIMIT` raise `ResultOutOfRangeError` (check before quantizing, because a 30-digit value cannot be quantized in a 28-digit context); quantize to `RESULT_PLACES` with `ROUND_HALF_EVEN`; check the limit again (rounding can reach exactly 10^15); turn a zero into `Decimal(0)` so `-0` never escapes. Wrap the whole computation in `with localcontext() as context: context.prec = 28`.

- [ ] **Step 4: Run tests and linters**

Run: `uv run pytest tests/calculations/test_expression.py -q && uv run ruff check . && uv run ruff format --check .`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add app/calculations tests/calculations
git commit -m "feat(calculations): add pure decimal expression evaluator"
```

### Task 5 [demo-backend]: Database layer and migration

**Files:**
- Create: `app/db.py`, `app/calculations/models.py`, `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/0001_create_calculations.py`, `tests/test_migration.py`
- Modify: `app/main.py` (engine and session factory in `create_app`), `tests/conftest.py` (real test-database fixtures)

**Interfaces:**
- Consumes: `Settings.database_url`, `create_app`.
- Produces:
  - `app.db`: `Base(DeclarativeBase)`; `create_db_engine(database_url: str) -> Engine` (explicit pool limits: `pool_size=5`, `max_overflow=5`, `pool_timeout=10`, `pool_pre_ping=True`, named constants); `create_session_factory(engine: Engine) -> sessionmaker[Session]`; `get_session(request: Request) -> Iterator[Session]` (FastAPI dependency reading `request.app.state.session_factory`, always closes the session).
  - `app.calculations.models.Calculation`: `__tablename__ = "calculations"`; typed `Mapped` columns `id: UUID` (primary key, generated by the app with `uuid4`), `expression: str`, `result: Decimal` (`NUMERIC(30,10)`), `created_at`, `updated_at`, `deleted_at` (timezone-aware, `deleted_at` nullable).
  - `create_app` stores `app.state.engine` and `app.state.session_factory` and disposes the engine in a lifespan shutdown. Creating an engine opens no connection, so `create_app` still does no I/O.
  - Migration `0001` (`upgrade` and `downgrade`): table `calculations` with `id UUID PRIMARY KEY`, `expression TEXT NOT NULL`, `result NUMERIC(30,10) NOT NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`, `deleted_at TIMESTAMPTZ NULL`; index `idx_calculations_created_at` on `(created_at DESC) WHERE deleted_at IS NULL`. `alembic/env.py` takes the URL from `config.get_main_option("sqlalchemy.url")` when set (tests), else `Settings().database_url`, and uses `Base.metadata` after importing the models.
  - Test fixtures (replacing the dummy `database_url`): `database_url` (session scope; the `TEST_DATABASE_URL` value read through a small `pydantic-settings` class in `conftest.py` that reads `.env`, so a plain `uv run pytest -q` works after `cp .env.example .env`), `db_engine` (session scope: drops and recreates schema `public`, runs `alembic upgrade head` through `alembic.command` with `sqlalchemy.url` set, yields the engine), `clean_tables` (function scope, autouse for tests that use `db_engine`: `TRUNCATE calculations`), `seed_calculation(expression, result, created_at=None, deleted_at=None) -> UUID`, and `count_rows(include_deleted: bool = False) -> int`.

- [ ] **Step 1: Write the failing tests** in `tests/test_migration.py`

```python
def test_upgrade_downgrade_upgrade_on_empty_database(db_engine, alembic_config):
    reset_schema(db_engine)
    try:
        command.upgrade(alembic_config, "head")
        assert "calculations" in sa.inspect(db_engine).get_table_names()
        command.downgrade(alembic_config, "base")
        assert "calculations" not in sa.inspect(db_engine).get_table_names()
        command.upgrade(alembic_config, "head")
        assert "calculations" in sa.inspect(db_engine).get_table_names()
    finally:
        reset_schema(db_engine)
        command.upgrade(alembic_config, "head")


def test_table_has_required_columns_and_partial_index(db_engine):
    columns = {c["name"]: c for c in sa.inspect(db_engine).get_columns("calculations")}
    assert set(columns) == {"id", "expression", "result", "created_at", "updated_at", "deleted_at"}
    assert columns["deleted_at"]["nullable"] is True
    assert columns["result"]["nullable"] is False
    with db_engine.connect() as connection:
        definition = connection.execute(sa.text(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'idx_calculations_created_at'"
        )).scalar_one()
    assert "created_at DESC" in definition and "deleted_at IS NULL" in definition
```
(`reset_schema` drops and recreates schema `public`; `alembic_config` is a fixture building `Config("alembic.ini")` with the test URL.)

- [ ] **Step 2: Run test to verify it fails**

Prerequisite: `cp .env.example .env`, set `POSTGRES_PASSWORD` and matching passwords in `.env`, then `docker compose up -d db`.
Run: `uv run pytest tests/test_migration.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.db'` (or a missing `alembic` revision)

- [ ] **Step 3: Implement** `db.py`, `models.py`, the Alembic files, the migration (`op.create_table`, then `op.create_index("idx_calculations_created_at", "calculations", [sa.text("created_at DESC")], postgresql_where=sa.text("deleted_at IS NULL"))`; `downgrade` drops the index and then the table), the `create_app` wiring and the conftest fixtures.

- [ ] **Step 4: Run tests and linters**

Run: `uv run pytest -q && uv run ruff check . && uv run ruff format --check .`
Expected: all pass (earlier tests still use `make_client`, which now builds the engine lazily).

- [ ] **Step 5: Commit**

```bash
git add app alembic alembic.ini tests
git commit -m "feat(db): add calculations table migration, models and session wiring"
```

### Task 6 [demo-backend]: Calculate and list routes

**Files:**
- Create: `app/calculations/schemas.py`, `app/calculations/repository.py`, `app/calculations/service.py`, `app/calculations/router.py`, `tests/calculations/test_calculations_api.py`
- Modify: `app/main.py` (include the router)

**Interfaces:**
- Consumes: `evaluate_expression`, `format_decimal` (Task 4), `Calculation`, `get_session`, `success_body`, errors, `make_client`, `db_engine`, `seed_calculation`, `count_rows` (Task 5).
- Produces:
  - `schemas.CalculationCreate` (`extra="forbid"`; `expression: str = Field(min_length=1, max_length=200, pattern=r"^[0-9.+\-*/%]+$")`); `schemas.CalculationOut` (`id: UUID`, `expression: str`, `result: str` converted from `Decimal` with `format_decimal` in a `mode="before"` validator, `created_at` serialised under the key `createdAt` as ISO 8601 UTC ending in `Z`; `from_attributes=True`, `extra="forbid"`); `schemas.Pagination` (`page`, `pageSize`, `totalItems`, `totalPages`).
  - `repository.insert_calculation(session: Session, expression: str, result: Decimal) -> Calculation`; `repository.list_active(session: Session, page: int, page_size: int) -> tuple[list[Calculation], int]` (selects explicit columns, `deleted_at IS NULL`, order `created_at DESC, id DESC`, `LIMIT/OFFSET`, plus the active count).
  - `service.create_calculation(session: Session, expression: str) -> Calculation` (evaluates first, inserts only on success, commits, logs INFO `calculation created` with `calculation_id` only); `service.list_calculations(session: Session, page: int, page_size: int) -> tuple[list[Calculation], int]`. No FastAPI imports.
  - Routes (plain `def`, thin): `POST /calculations` → 201, data = calculation object; `GET /calculations?page=1&pageSize=20` → 200, data = array, `pagination` with `totalPages = ceil(totalItems / pageSize)`; query model `page: int >= 1`, `pageSize: int` in `1..100` (alias `pageSize`).

- [ ] **Step 1: Write the failing tests** in `tests/calculations/test_calculations_api.py`

```python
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
    [("5+", 422, "INVALID_EXPRESSION"), ("1/0", 422, "DIVISION_BY_ZERO"),
     ("999999999999999+1", 422, "RESULT_OUT_OF_RANGE")],
)
def test_failed_calculations_are_not_saved(make_client, count_rows, expression, status, code):
    response = make_client().post("/calculations", json={"expression": expression})
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert count_rows() == 0
```
Further tests, each asserting `count_rows() == 0` afterwards (Review Focus 3 included):
- `test_post_validation_errors` parametrized → 400 `VALIDATION_ERROR`: missing field, `{"expression": 5}`, `{"expression": ""}`, 201 characters, `"2 + 3"` (spaces), `"2×3"`, `"÷"`, `"1+1\n"` (trailing newline), `{"expression": "1+1", "extra": 1}`, malformed JSON body, and `Content-Type: text/plain` (API-13).
- `test_post_accepts_exactly_200_characters`: a valid 200-character expression (for example 100 pairs of `"1+"`... ending in a digit) → 201.
- `test_get_lists_newest_first_with_pagination`: seed three rows with distinct `created_at`; `GET /calculations?page=1&pageSize=2` returns the two newest in order, `pagination == {"page": 1, "pageSize": 2, "totalItems": 3, "totalPages": 2}`; page 2 returns the third.
- `test_get_defaults_and_bounds`: no params → `pageSize == 20`, `page == 1`; `page=0`, `pageSize=0`, `pageSize=101` → 400 `VALIDATION_ERROR`; `pageSize=100` → 200.
- `test_get_excludes_soft_deleted_rows`: seeded row with `deleted_at` set is not listed and not counted.
- `test_empty_list_has_zero_total_pages`.
- `test_unexpected_database_failure_is_generic_500`: override `get_session` (via `app.dependency_overrides`) with a dependency raising `sqlalchemy.exc.OperationalError`; response 500 `INTERNAL_ERROR`, no SQL or host in the body.
- `test_creation_logs_id_not_body`: `caplog` has an INFO `calculation created` record with `calculation_id` and none of the records contain the expression text.

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/calculations/test_calculations_api.py -q`
Expected: FAIL with 404 responses (routes do not exist yet)

- [ ] **Step 3: Implement** schemas, repository, service and router as specified; include the router in `create_app`. The router builds responses with `success_body(CalculationOut.model_validate(row).model_dump(mode="json", by_alias=True), request_id)` and reads the request ID from `request.state.request_id`.

- [ ] **Step 4: Run tests and linters**

Run: `uv run pytest -q && uv run ruff check . && uv run ruff format --check .`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat(calculations): add create and list routes"
```

### Task 7 [demo-backend]: Delete and clear routes, README

**Files:**
- Modify: `app/calculations/repository.py`, `app/calculations/service.py`, `app/calculations/router.py`, `README.md`
- Create: `tests/calculations/test_repository.py`
- Modify (tests): `tests/calculations/test_calculations_api.py`

**Interfaces:**
- Consumes: Task 6 modules.
- Produces:
  - `repository.soft_delete(session: Session, calculation_id: UUID) -> bool` (sets `deleted_at = now()` and `updated_at = now()` on an active row, returns whether a row changed); `repository.soft_delete_all(session: Session) -> int` (the same for every active row).
  - `service.delete_calculation(session: Session, calculation_id: UUID) -> None` (raises `NotFoundError` for an unknown or already deleted id; commits); `service.clear_calculations(session: Session) -> None`.
  - Routes: `DELETE /calculations/{id}` (`id: UUID`) → 204 no body; `DELETE /calculations` → 204 no body, also when history is empty.

- [ ] **Step 1: Write the failing tests**

In `test_calculations_api.py`:
- `test_delete_one_returns_204_and_row_leaves_the_list`: seed two rows, `DELETE /calculations/{id}` → 204, empty body; `GET /calculations` lists only the other; `count_rows(include_deleted=True) == 2` (soft delete).
- `test_delete_unknown_or_already_deleted_is_404`: random UUID → 404 `NOT_FOUND`; deleting the same id twice → second is 404.
- `test_delete_non_uuid_is_400`: `DELETE /calculations/abc` → 400 `VALIDATION_ERROR`.
- `test_clear_all_returns_204_and_list_is_empty`; `test_clear_all_on_empty_history_is_204`.
- `test_204_responses_still_carry_request_id_and_security_headers`.

In `tests/calculations/test_repository.py`:
- `test_soft_delete_sets_deleted_at_and_updated_at`: seed a row with an old `updated_at`; after `soft_delete`, read it directly with SQL: `deleted_at` is not null and `updated_at` is newer.
- `test_soft_delete_returns_false_for_missing_or_deleted_row`.
- `test_list_active_never_returns_deleted_rows_and_count_ignores_them`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/calculations -q`
Expected: FAIL (405 on the delete paths, `AttributeError: soft_delete` in the repository tests)

- [ ] **Step 3: Implement** the repository, service and router additions. A single-row delete is one `UPDATE ... WHERE id = :id AND deleted_at IS NULL` (parameterised through SQLAlchemy Core/ORM, never string-built) and checks the affected row count.

- [ ] **Step 4: Finish `README.md`**: prerequisites (Python 3.14, uv, Docker), `cp .env.example .env`, `docker compose up -d db`, `uv sync`, `uv run alembic upgrade head`, run `uv run uvicorn app.main:create_app --factory --no-server-header` (the `--factory` flag is required because the app is built in `create_app()`), test `uv run pytest -q`, lint `uv run ruff check . && uv run ruff format --check .`, and the endpoint list with the envelope. Mention that all routes are public by design (shared history, no login) and not for public internet exposure. Add a `THIRD_PARTY.md` line or README note keeping the `psycopg` LGPL-3.0 notice (OSS-28).

- [ ] **Step 5: Run the full backend checks**

Run: `uv run pytest -q && uv run ruff check . && uv run ruff format --check .`
Expected: all pass. Manual smoke check (real run, after `alembic upgrade head`): start the server and `curl -s -X POST localhost:8000/calculations -H 'Content-Type: application/json' -d '{"expression":"2+3*4"}'` returns `"result":"14"`.

- [ ] **Step 6: Commit**

```bash
git add app tests README.md
git commit -m "feat(calculations): add delete-one and clear-all routes, finish readme"
```

---

## Repo 2: demo-frontend

All paths below are relative to `demo-frontend`. Provider contract: `docs/specs/E2L-1-calculator-history-design.md` §Interfaces (in demo-backend). The frontend never computes results; it only builds the expression string and shows what the backend returns.

### Task 8 [demo-frontend]: Project scaffold and tooling

**Files:**
- Create: `package.json`, `package-lock.json` (generated), `.nvmrc`, `.gitignore`, `.prettierrc.json`, `.prettierignore`, `eslint.config.js`, `index.html`, `vite.config.ts`, `tsconfig.json`, `.env.example`, `src/main.tsx`, `src/index.css`, `src/vite-env.d.ts`, `src/App.tsx`, `src/App.test.tsx`, `src/test/setup.ts`
- Modify: `README.md` (completed in Task 13)

**Interfaces:**
- Produces: npm scripts `dev` (`vite`), `build` (`tsc --noEmit && vite build`), `test` (`vitest run`), `lint` (`eslint . && prettier --check .`), `format` (`prettier --write .`); a placeholder `App` default export (replaced in Task 13); Vitest config with `jsdom`, `setupFiles: ['./src/test/setup.ts']`; `src/test/setup.ts` registers `@testing-library/jest-dom/vitest` and `afterEach(cleanup)` (REACT-12).

- [ ] **Step 1: Create the tooling and install**

Run: `npm init -y` then set `"type": "module"`, `"private": true`, `"engines": {"node": ">=24"}`. Install runtime: `npm install react react-dom`. Install dev: `npm install -D vite @vitejs/plugin-react "typescript@~6.0" tailwindcss @tailwindcss/vite eslint @eslint/js typescript-eslint eslint-plugin-react-hooks eslint-config-prettier globals prettier vitest jsdom @testing-library/react @testing-library/dom @testing-library/jest-dom @testing-library/user-event @types/react @types/react-dom "@types/node@^24"`. Never use `--legacy-peer-deps`, `--force` or `--ignore-scripts`-style overrides to get past a peer error (OSS-08); a peer error is reported instead.

Files:
- `.nvmrc`: `24`. `.gitignore`: `node_modules/`, `dist/`, `coverage/`, `*.log`, `.env`, `.env.*`, `!.env.example`. `.prettierignore`: `dist/`, `package-lock.json`. `.prettierrc.json`: `{ "singleQuote": true }`. `.env.example`: `VITE_API_BASE_URL=http://localhost:8000` (local development value only).
- `tsconfig.json`: `strict: true`, `target`/`lib` ES2023 + DOM, `jsx: "react-jsx"`, `module: "ESNext"`, `moduleResolution: "bundler"`, `noEmit: true`, `types: ["vite/client"]`, `include: ["src", "vite.config.ts"]`.
- `vite.config.ts`: `defineConfig` imported from `vitest/config`, plugins `[react(), tailwindcss()]`, `test: { environment: 'jsdom', setupFiles: ['./src/test/setup.ts'], restoreMocks: true }`.
- `eslint.config.js` (flat): ignore `dist`; `@eslint/js` recommended, `typescript-eslint` recommended, the react-hooks plugin's flat recommended config, browser `globals`, `eslint-config-prettier` last.
- `src/index.css`: `@import "tailwindcss";` (the only place Tailwind is imported, REACT-13). `index.html` with `<div id="root">` and `src/main.tsx` loading `index.css`. `src/vite-env.d.ts`: `/// <reference types="vite/client" />`.

- [ ] **Step 2: Write the failing test** `src/App.test.tsx`

```tsx
import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import App from './App';

it('renders the calculator heading', () => {
  render(<App />);
  expect(screen.getByRole('heading', { name: /calculator/i })).toBeInTheDocument();
});
```

- [ ] **Step 3: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with "Failed to resolve import './App'"

- [ ] **Step 4: Implement the placeholder** `src/App.tsx` (`export default function App()` rendering `<h1>Calculator</h1>`) and `src/main.tsx` (`createRoot(...).render(<StrictMode><App /></StrictMode>)`).

- [ ] **Step 5: Run all checks and the audit (OSS-01)**

Run: `npm run lint && npm test && npm run build && npm audit`
Expected: lint clean, 1 test passed, build succeeds, no high or critical advisory (a finding is fixed by upgrading to the patched version, or reported in the PR).

- [ ] **Step 6: Commit**

```bash
git add package.json package-lock.json .nvmrc .gitignore .prettierrc.json .prettierignore eslint.config.js index.html vite.config.ts tsconfig.json .env.example src README.md
git commit -m "chore(scaffold): add vite react typescript project with lint and test tooling"
```

### Task 9 [demo-frontend]: API client

**Files:**
- Create: `src/api/types.ts`, `src/api/apiError.ts`, `src/api/errorMessages.ts`, `src/api/calculationsApi.ts`, `src/api/errorMessages.test.ts`, `src/api/calculationsApi.test.ts`, `src/test/fakeApi.ts`

**Interfaces:**
- Produces:
  - `types.ts`: `CalculationItem { id: string; expression: string; result: string; createdAt: string }`, `Pagination { page: number; pageSize: number; totalItems: number; totalPages: number }`, `CalculationPage { items: CalculationItem[]; pagination: Pagination }`.
  - `errorMessages.ts`: `messageForCode(code: string): string` per the design's mapping (`DIVISION_BY_ZERO` → "Can't divide by zero"; `INVALID_EXPRESSION`, `VALIDATION_ERROR` → "Invalid expression"; `RESULT_OUT_OF_RANGE` → "Number too large"; `RATE_LIMITED` → "Too many requests, try again in a moment"; `NETWORK_ERROR`, `TIMEOUT`, `INTERNAL_ERROR` and anything else → "Can't reach the server, try again").
  - `apiError.ts`: `class ApiError extends Error { readonly code: string; readonly status: number | null; constructor(code: string, status: number | null = null) }`, where `message` is `messageForCode(code)` (generic, safe to show).
  - `calculationsApi.ts`: `interface CalculationsApi { createCalculation(expression: string): Promise<CalculationItem>; listCalculations(page: number, pageSize: number): Promise<CalculationPage>; deleteCalculation(id: string): Promise<void>; clearCalculations(): Promise<void> }` and `createCalculationsApi(baseUrl: string | undefined = import.meta.env.VITE_API_BASE_URL, fetchFn: typeof fetch = (...args) => fetch(...args)): CalculationsApi`. Throws a clear `Error` at creation when the base URL is missing (no silent fallback). Constant `REQUEST_TIMEOUT_MS = 10_000`.
  - `test/fakeApi.ts`: `createFakeApi(overrides?: Partial<CalculationsApi>): CalculationsApi` whose four methods are `vi.fn()` with sensible resolved defaults (empty page, `undefined`), for the component tests.

- [ ] **Step 1: Write the failing tests**

`errorMessages.test.ts`: one table-driven test over every code in the design's mapping plus an unknown code.

`calculationsApi.test.ts`, with a stub `fetchFn`:
```ts
it('POSTs the expression and returns the calculation', async () => {
  const fetchFn = vi.fn().mockResolvedValue(
    jsonResponse(201, { data: { id: 'a', expression: '2+3', result: '5', createdAt: '2026-12-09T11:37:00Z' }, meta: { requestId: 'r' } }),
  );
  const api = createCalculationsApi('https://api.test', fetchFn);
  const item = await api.createCalculation('2+3');
  expect(item).toEqual({ id: 'a', expression: '2+3', result: '5', createdAt: '2026-12-09T11:37:00Z' });
  const [url, init] = fetchFn.mock.calls[0];
  expect(url).toBe('https://api.test/calculations');
  expect(init.method).toBe('POST');
  expect(init.headers['Content-Type']).toBe('application/json');
  expect(JSON.parse(init.body)).toEqual({ expression: '2+3' });
  expect(init.signal).toBeInstanceOf(AbortSignal);
});
```
Further tests: `listCalculations(2, 20)` requests `/calculations?page=2&pageSize=20` and maps `data` and `pagination`; `deleteCalculation('x')` sends `DELETE /calculations/x` and resolves on 204; `clearCalculations()` sends `DELETE /calculations`; an error envelope `{error: {code: 'DIVISION_BY_ZERO'}}` with status 422 rejects with `ApiError` whose `code` is `DIVISION_BY_ZERO`, `status` 422 and `message` "Can't divide by zero"; a 404 on delete rejects with code `NOT_FOUND`; a non-JSON or unexpected body rejects with `INTERNAL_ERROR`; a `fetch` that rejects with `TypeError` becomes `NETWORK_ERROR`; a rejection with `DOMException` named `TimeoutError` becomes `TIMEOUT`; creating the client without a base URL throws.

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- src/api`
Expected: FAIL with "Failed to resolve import" for the `src/api` modules

- [ ] **Step 3: Implement** the modules per Interfaces. All requests go through one private `request()` helper that applies `AbortSignal.timeout(REQUEST_TIMEOUT_MS)`, parses the envelope, and converts every failure into `ApiError` (no unhandled rejections, no raw server text surfaced).

- [ ] **Step 4: Run checks**

Run: `npm run lint && npm test && npm run build`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/api src/test/fakeApi.ts
git commit -m "feat(api): add typed calculations api client with error mapping"
```

### Task 10 [demo-frontend]: Expression input logic

**Files:**
- Create: `src/calculator/expressionInput.ts`, `src/calculator/expressionInput.test.ts`

**Interfaces:**
- Produces (pure, no React, REACT-04):
  - `interface InputState { expression: string; result: string | null }` (`expression` is ASCII; a non-null `result` means the expression was just calculated and `result` is its answer).
  - `appendKey(state: InputState, key: string): InputState` for `key` in `0-9 . + - * / %`; any other key, and any key an input guard blocks, returns `state` unchanged.
  - `backspace(state: InputState): InputState`; `clear(): InputState`; `fromResult(result: string): InputState` (`{ expression: result, result }`); `fromExpression(expression: string): InputState` (`{ expression, result: null }`).
  - `toApiExpression(display: string): string` (`×` → `*`, `÷` → `/`); `toDisplayExpression(ascii: string): string` (`*` → `×`, `/` → `÷`).
  - Constants `MAX_EXPRESSION_LENGTH = 200`, `MAX_NUMBER_DIGITS = 15`.
- Guard rules (D12): a number has at most one `.` and at most 15 digits (`.` is also blocked at 15 digits); a digit or `.` after `%` is ignored; `%` only right after a digit; an operator or `%` right after `.` is ignored; at the start only `-` and `.`/digits are accepted; a second operator replaces the first, except `-` after `*` or `/` is appended (negative number); an operator that would leave only a leading operator (for example `+` after `-` alone) is ignored; the 200-character limit blocks every key. After a result: a digit or `.` starts a fresh entry; an operator or `%` continues from the result (`result + key`); backspace removes the last character of the expression and clears `result`.

- [ ] **Step 1: Write the failing tests** `src/calculator/expressionInput.test.ts`

```ts
const typed = (expression: string): InputState => ({ expression, result: null });

it.each([
  ['', '5', '5'], ['5', '.', '5.'], ['5.2', '.', '5.2'], ['5+2', '.', '5+2.'], ['', '.', '.'],
  ['5%', '3', '5%'], ['5%', '.', '5%'],
  ['5+', '*', '5*'], ['5*', '-', '5*-'], ['5*-', '+', '5+'], ['5-', '-', '5-'],
  ['', '+', ''], ['', '-', '-'], ['-', '+', '-'], ['', '%', ''],
  ['5', '%', '5%'], ['5%', '%', '5%'], ['5+', '%', '5+'], ['5.', '+', '5.'], ['5.', '%', '5.'],
  ['123456789012345', '6', '123456789012345'], ['123456789012345', '.', '123456789012345'],
  ['1234567890123.45', '6', '1234567890123.45'], ['12', 'x', '12'],
  ['1'.repeat(198) + '+', '1', '1'.repeat(198) + '+1'], ['1+'.repeat(100), '1', '1+'.repeat(100)],
])('appendKey(%j, %j) -> %j', (expression, key, expected) => {
  expect(appendKey(typed(expression), key).expression).toBe(expected);
});

it('starts fresh on a digit after a result and continues on an operator', () => {
  const answered = { expression: '2+3', result: '5' };
  expect(appendKey(answered, '7')).toEqual({ expression: '7', result: null });
  expect(appendKey(answered, '*')).toEqual({ expression: '5*', result: null });
  expect(appendKey(answered, '%')).toEqual({ expression: '5%', result: null });
  expect(appendKey({ expression: '1-6', result: '-5' }, '+')).toEqual({ expression: '-5+', result: null });
});

it('backspace removes the last character and clears the result', () => {
  expect(backspace(typed('12'))).toEqual(typed('1'));
  expect(backspace(typed(''))).toEqual(typed(''));
  expect(backspace({ expression: '2+3', result: '5' })).toEqual(typed('2+'));
});

it('clear, fromResult, fromExpression and the display mapping', () => {
  expect(clear()).toEqual(typed(''));
  expect(fromResult('220')).toEqual({ expression: '220', result: '220' });
  expect(fromExpression('2*3')).toEqual(typed('2*3'));
  expect(toApiExpression('5×3÷2')).toBe('5*3/2');
  expect(toDisplayExpression('5*3/2')).toBe('5×3÷2');
});
```
(The 200-character cases: a 199-character expression accepts one more key and reaches exactly 200; a 200-character expression ignores every key. The first case's long digit run is only to reach the length: its current number after `+` is empty, so the 15-digit guard does not apply.)

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- src/calculator/expressionInput`
Expected: FAIL with "Failed to resolve import './expressionInput'"

- [ ] **Step 3: Implement** the functions in `expressionInput.ts`. Helpers (not exported): `currentNumber(expression)` returns the trailing run of `[0-9.]`; `lastChar`. Keep each function under 30 lines by giving the digit, point, operator and percent rules a helper each.

- [ ] **Step 4: Run checks**

Run: `npm run lint && npm test && npm run build`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/calculator
git commit -m "feat(calculator): add pure expression input guards"
```

### Task 11 [demo-frontend]: Calculator UI

**Files:**
- Create: `src/calculator/Display.tsx`, `src/calculator/Keypad.tsx`, `src/calculator/Calculator.tsx`, `src/calculator/Calculator.test.tsx`

**Interfaces:**
- Consumes: `expressionInput` (Task 10), `CalculationsApi`, `CalculationItem`, `ApiError`, `messageForCode` (Task 9), `createFakeApi` (Task 9).
- Produces:
  - `Display({ expression, result, message }: { expression: string; result: string; message: string })`: three lines. Line 1 `aria-label="Expression"` shows `toDisplayExpression(expression)`; line 2 `aria-label="Result"` in large text; line 3 `aria-label="Message"`, always rendered with the fixed height class `h-6`, empty when there is no message. Lines 2 and 3 sit inside one wrapper with `aria-live="polite"` (REACT-09).
  - `Keypad({ onKey, onClear, onBackspace, onEquals, isEqualsDisabled })`: buttons named by accessible name: `0`–`9`, `Decimal point`, `Add`, `Subtract`, `Multiply`, `Divide`, `Percent`, `Clear`, `Backspace`, `Equals` (visible symbols `+ − × ÷ % C ⌫ =`). Keys call `onKey` with the ASCII key (`*`, `/`, `-`).
  - `Calculator({ api, onCalculated, initialInput }: { api: CalculationsApi; onCalculated: (item: CalculationItem) => void; initialInput?: InputState })`. State: `input`, `message`, `isPending`. `=` with an empty expression or while pending does nothing; otherwise it sets `isPending`, shows "Saving…" in the message line, calls `api.createCalculation(toApiExpression(expression))`, and on success sets `{ expression, result: item.result }`, clears the message and calls `onCalculated(item)`; on failure shows `error.message` (an `ApiError`'s generic message; anything else maps through `messageForCode('UNKNOWN')`), keeps the expression, shows no result. `Equals` is disabled while pending. Keyboard (a `keydown` listener on `document`, removed on unmount): digits, `.`, `+ - * /`, `%`, `Enter` or `=` → equals, `Backspace`, `Escape` → clear. `Enter` is ignored when the event target is a button (the browser already clicks it).
  - Callers that need to load a value (history "Use result" / "Edit expression") remount `Calculator` with a new `key` and `initialInput`, so no effect copies props into state.

- [ ] **Step 1: Write the failing tests** `src/calculator/Calculator.test.tsx` (user-event, a fake API from `createFakeApi`)

```tsx
it('builds the expression from button clicks', async () => {
  const user = userEvent.setup();
  render(<Calculator api={createFakeApi()} onCalculated={vi.fn()} />);
  await user.click(screen.getByRole('button', { name: '2' }));
  await user.click(screen.getByRole('button', { name: 'Multiply' }));
  await user.click(screen.getByRole('button', { name: '3' }));
  expect(screen.getByLabelText('Expression')).toHaveTextContent('2×3');
});

it('calls the API with the ASCII expression and shows the result', async () => {
  const user = userEvent.setup();
  const item = { id: 'a', expression: '2*3', result: '6', createdAt: '2026-12-09T11:37:00Z' };
  const api = createFakeApi({ createCalculation: vi.fn().mockResolvedValue(item) });
  const onCalculated = vi.fn();
  render(<Calculator api={api} onCalculated={onCalculated} />);
  await user.keyboard('2*3{Enter}');
  expect(api.createCalculation).toHaveBeenCalledWith('2*3');
  expect(await screen.findByLabelText('Result')).toHaveTextContent('6');
  expect(onCalculated).toHaveBeenCalledWith(item);
});
```
Further tests:
- keyboard: `2+3` builds `2+3`; `{Backspace}` removes the `3`; `{Escape}` clears.
- the display has the three labelled lines; the message line is empty, present and has class `h-6`; the Result and Message lines are inside an `aria-live="polite"` ancestor.
- pending (Review Focus 4): the fake `createCalculation` returns a promise the test resolves later; after the first `=`, the `Equals` button is disabled, the message line shows "Saving…", pressing `{Enter}` and clicking `Equals` again leaves `createCalculation` called exactly once; after resolving, the message line is empty again.
- every error code: `it.each` over `[['DIVISION_BY_ZERO', "Can't divide by zero"], ['INVALID_EXPRESSION', 'Invalid expression'], ['VALIDATION_ERROR', 'Invalid expression'], ['RESULT_OUT_OF_RANGE', 'Number too large'], ['RATE_LIMITED', 'Too many requests, try again in a moment'], ['NETWORK_ERROR', "Can't reach the server, try again"]]` with a rejecting fake (`new ApiError(code, 422)`): the message line shows the text, the expression is still on screen, and `onCalculated` was not called.
- `initialInput={fromResult('220')}` shows `220` in the Expression line, and a following `+` continues from it (`220+`).
- a digit after a successful result starts a fresh entry.

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- src/calculator/Calculator`
Expected: FAIL with "Failed to resolve import './Calculator'"

- [ ] **Step 3: Implement** `Display.tsx`, `Keypad.tsx`, `Calculator.tsx` (one component per file, function components, Tailwind utility classes only, REACT-02/13). Keep the `=` handler in its own function under 30 lines.

- [ ] **Step 4: Run checks**

Run: `npm run lint && npm test && npm run build`
Expected: all pass. If `react-hooks/set-state-in-effect` or another hooks rule complains, restructure the code (move synchronous state updates out of the effect body) rather than disabling the rule.

- [ ] **Step 5: Commit**

```bash
git add src/calculator
git commit -m "feat(calculator): add three-line display, keypad and calculate flow"
```

### Task 12 [demo-frontend]: History UI components

**Files:**
- Create: `src/history/formatDateTime.ts`, `src/history/formatDateTime.test.ts`, `src/history/HistoryItem.tsx`, `src/history/HistoryPanel.tsx`, `src/history/HistoryPanel.test.tsx`

**Interfaces:**
- Consumes: `CalculationItem` (Task 9), `toDisplayExpression` (Task 10).
- Produces:
  - `formatDateTime(isoString: string, options?: { locale?: string; timeZone?: string }): string` using `Intl.DateTimeFormat` (browser locale by default; `dateStyle: 'medium'`, `timeStyle: 'short'`).
  - `HistoryItem({ item, isBusy, onUseResult, onEditExpression, onDelete }: { item: CalculationItem; isBusy: boolean; onUseResult: (result: string) => void; onEditExpression: (expression: string) => void; onDelete: (id: string) => void })`: an `<li>` showing `expression = result` (expression through `toDisplayExpression`) as text only (REACT-10), a `<time dateTime={item.createdAt}>` with the formatted date and time, buttons "Use result", "Edit expression" and a delete button with `aria-label="Delete calculation <expression>"`. Buttons are disabled while `isBusy`.
  - `HistoryPanel(props: HistoryPanelProps)` with `interface HistoryPanelProps { items: CalculationItem[]; status: 'loading' | 'ready' | 'error'; hasMore: boolean; isLoadingMore: boolean; isBusy: boolean; message: string | null; onShowMore: () => void; onRetry: () => void; onUseResult: (result: string) => void; onEditExpression: (expression: string) => void; onDelete: (id: string) => void; onClear: () => void }`. Renders the list, "Show more" (only when `hasMore`, disabled while `isLoadingMore`), "No calculations yet" when ready and empty, "Loading…" while loading, a "Retry" button with the text "Can't reach the server, try again" when `status === 'error'`, `message` in an `aria-live="polite"` region next to the list, and "Clear history" (hidden when the list is empty) with a local inline confirm "Delete all history? Yes / Cancel": "Cancel" hides the confirm and calls nothing, "Yes" calls `onClear` and hides it.

- [ ] **Step 1: Write the failing tests**

`formatDateTime.test.ts`: `formatDateTime('2026-12-09T11:37:00Z', { locale: 'en-US', timeZone: 'UTC' })` contains `Dec 9, 2026` and matches `/11:37/`.

`HistoryPanel.test.tsx` (props-driven, no API):
- a row shows `200+10% = 220` style text (with `×`/`÷` for `*`/`/`) and the formatted date and time.
- "Use result" calls `onUseResult` with the row's result; "Edit expression" calls `onEditExpression` with the row's ASCII expression; the delete button (found by its accessible name, `Delete calculation <expression>` with the expression in its display form such as `2×3`) calls `onDelete` with the id.
- "Show more" is rendered only when `hasMore` and calls `onShowMore`; hidden when `hasMore` is false.
- the empty state "No calculations yet" appears for `status: 'ready'` with no items, and "Clear history" is absent then.
- "Clear history" shows "Delete all history? Yes / Cancel"; Cancel leaves `onClear` uncalled and hides the confirm; Yes calls `onClear` once.
- `status: 'error'` shows a "Retry" button that calls `onRetry`.
- `message` text is rendered inside an `aria-live="polite"` region.
- a row whose expression contains `<img src=x onerror=alert(1)>` is rendered as literal text (no element is created).

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- src/history`
Expected: FAIL with "Failed to resolve import" for the `src/history` modules

- [ ] **Step 3: Implement** the three modules (one component per file, Tailwind classes, no `dangerouslySetInnerHTML`).

- [ ] **Step 4: Run checks**

Run: `npm run lint && npm test && npm run build`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/history
git commit -m "feat(history): add history list, item and clear confirmation components"
```

### Task 13 [demo-frontend]: App wiring, history state and README

**Files:**
- Create: `src/history/useHistory.ts`, `src/history/useHistory.test.ts`
- Modify: `src/App.tsx`, `src/App.test.tsx`, `src/main.tsx`, `README.md`

**Interfaces:**
- Consumes: `Calculator` (Task 11), `HistoryPanel` (Task 12), `CalculationsApi`, `createCalculationsApi`, `ApiError`, `messageForCode` (Task 9), `fromResult`/`fromExpression` (Task 10), `createFakeApi` (Task 9).
- Produces:
  - `useHistory(api: CalculationsApi): UseHistory` (called by `App`, so `App` owns the history state, D14) with `interface UseHistory { items: CalculationItem[]; status: 'loading' | 'ready' | 'error'; hasMore: boolean; isLoadingMore: boolean; isBusy: boolean; message: string | null; reload: () => void; showMore: () => void; prepend: (item: CalculationItem) => void; remove: (id: string) => Promise<void>; clearAll: () => Promise<void> }`. Page size constant `HISTORY_PAGE_SIZE = 20`. On mount it loads page 1; `showMore` requests the next page, appends it and skips any id already shown; `hasMore` is `page < totalPages`; `prepend` puts a new item first and raises `totalItems`; `remove` calls `api.deleteCalculation` and removes the row on success **and on an `ApiError` with code `NOT_FOUND`**, any other error keeps the row and sets `message`; `clearAll` calls `api.clearCalculations` and on success empties the list, on error keeps it and sets `message`. A failed first load sets `status: 'error'`. The mount load must not call `setState` synchronously inside the effect body (react-hooks lint): request first, set state in the promise callbacks; `reload` (a click handler) may set `status: 'loading'` first.
  - `App({ api }: { api: CalculationsApi })`: composes `Calculator` and `HistoryPanel`; holds `loadRequest: { id: number; input: InputState } | null`; `Calculator` gets `key={loadRequest?.id ?? 0}` and `initialInput={loadRequest?.input}`; "Use result" sets `fromResult(result)`, "Edit expression" sets `fromExpression(expression)` (the stored ASCII; `Calculator` shows it with `×`/`÷`); `onCalculated` calls `history.prepend`. Layout: `<main>` with a grid, one column below `md` and two columns at `md` and wider.
  - `main.tsx` creates the client once with `createCalculationsApi()` and passes it to `App`.

- [ ] **Step 1: Write the failing tests**

`useHistory.test.ts` (with `renderHook`, fake API): loads page 1 with `listCalculations(1, 20)`; a failed first load sets `status: 'error'` and `reload` loads again; `showMore` appends and skips an id already present (Review Focus 5); `hasMore` turns false at the last page; `prepend` puts the item first; `remove` with a `NOT_FOUND` rejection removes the row and leaves `message` null; `remove` with `INTERNAL_ERROR` keeps the row and sets `message` to "Can't reach the server, try again"; `clearAll` empties the list; `clearAll` failure keeps it and sets `message`.

`src/App.test.tsx` (full flows with `createFakeApi`, replacing the Task 8 placeholder test):
```tsx
it('loads history on start and shows date and time', async () => {
  const api = createFakeApi({ listCalculations: vi.fn().mockResolvedValue(page([itemA, itemB], 1, 1)) });
  render(<App api={api} />);
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
  // the <time> elements carry the ISO value regardless of locale
  expect(document.querySelectorAll('time[datetime="2026-12-09T11:37:00Z"]')).toHaveLength(1);
});
```
Further tests:
- empty history shows "No calculations yet".
- a successful `=` shows the result and prepends the new row to the list.
- "Use result" on a row fills the calculator's Expression line with the result; "Edit expression" fills it with the row's expression shown with `×`/`÷`.
- delete removes the row; when `deleteCalculation` rejects with `ApiError('NOT_FOUND', 404)` the row is still removed with no error shown (Review Focus 5); any other error keeps the row and shows the message next to the list.
- "Show more": page 1 returns `[a, b]` with `totalPages: 2`, page 2 returns `[b, c]` → three rows, no duplicate; the button disappears after the last page.
- clear: Cancel keeps the rows; Yes calls `clearCalculations` and shows "No calculations yet".
- a failed history load shows "Retry"; clicking it loads and shows the rows.

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm test`
Expected: FAIL ("Failed to resolve import './useHistory'" and the placeholder `App` not accepting `api`)

- [ ] **Step 3: Implement** `useHistory.ts`, `App.tsx` and `main.tsx` as specified.

- [ ] **Step 4: Write `README.md`**: prerequisites (Node 24), `cp .env.example .env` and set `VITE_API_BASE_URL`, `npm install`, `npm run dev`, `npm test`, `npm run lint`, `npm run build`, and a note that the backend must be running and its `CORS_ALLOWED_ORIGINS` must include the frontend's origin.

- [ ] **Step 5: Run all checks**

Run: `npm run lint && npm test && npm run build && npm audit`
Expected: all pass, no high or critical advisory.

- [ ] **Step 6: End-to-end smoke check (real run, both apps)**

Start the backend (its README) and `npm run dev`. In the browser: `2+3×4` then `=` shows `14` and the row appears in history; refresh keeps the history; "Use result" and "Edit expression" fill the calculator; delete one row; "Clear history" → Yes empties it; `1÷0` then `=` shows "Can't divide by zero" and saves nothing.

- [ ] **Step 7: Commit**

```bash
git add src README.md
git commit -m "feat(app): wire calculator and history with shared history state"
```
