# E2L-1 Calculator with calculation history: design

## Summary for product

**What the customer can do**
- Enter numbers with the on-screen buttons or the keyboard, and add, subtract, multiply, divide, use percentages and decimals.
- Clear the whole entry, or remove the last character typed.
- Press equals to see the answer. Every successful answer is saved to the history automatically.
- See past calculations, each with what was typed, the answer, and the date and time.
- Take a past answer and keep calculating with it, or put a past calculation back in to change it.
- Delete one past calculation, or clear the whole history after confirming.
- Come back later, or refresh the page, and find the history still there.

**What they'll see**
- A calculator with a three-line display: what was typed on top, the answer below it in large text, and a small message line at the bottom. The message line always keeps its space, even when empty, so the display never jumps when a message appears.
- Buttons for 0–9, decimal point, plus, minus, times, divide, percent, clear, backspace and equals.
- A history list next to the calculator on wide screens and below it on phones. Newest entries come first, 20 at a time, with a "Show more" button.
- Each history entry has "Use result", "Edit expression" and a delete button.
- A "Clear history" button that asks "Delete all history? Yes / Cancel" first.
- "No calculations yet" when the history is empty.
- While an answer is being worked out, the message line shows "Saving…".
- Plain messages when something goes wrong: "Can't divide by zero", "Invalid expression", "Number too large", "Can't reach the server, try again", "Too many requests, try again in a moment". Calculator messages appear in the display's message line; history messages appear next to the history list. What was typed stays on screen so it can be fixed.

**Rules and limits**
- Times and divide are worked out before plus and minus, so 2 + 3 × 4 = 14.
- Percent works like a phone calculator: 200 + 10% = 220, 200 − 10% = 180, 200 × 10% = 20, and 50% on its own = 0.5.
- Decimals are exact: 0.1 + 0.2 = 0.3.
- Answers show at most 10 digits after the decimal point.
- An entry can be up to 200 characters long, and each number up to 15 digits.
- Answers of a thousand million million (10^15) or more are refused with "Number too large".
- Only one decimal point per number. Typing a second operator replaces the first one, except that minus after times or divide starts a negative number.
- After an answer, typing a digit starts a new calculation, and typing an operator carries on from the answer.
- Failed calculations are never saved.
- Everyone who uses the app shares one history. There is no login.
- One person (one network address) can make up to 120 requests a minute. Beyond that they're asked to wait a moment.

**Not included**
- Login or a separate history for each person.
- Brackets, memory keys (M+, MR), and scientific functions.
- Exporting or searching the history.

**Decisions that affect the product**
- The history is shared by everyone who can open the app, and anyone can delete entries or clear it.
- Percent follows phone-calculator behaviour rather than always meaning "divide by 100".
- Times and divide come before plus and minus, rather than working strictly left to right.
- Each history entry can be reused either as its answer or as the original calculation.
- Answers are worked out on the server, so the calculator needs the server to be reachable to give an answer.
- Deleting a single entry happens straight away; clearing the whole history asks for confirmation.
- The display has three lines, with a fixed message line at the bottom for "Saving…" and error messages, so the layout never shifts (asked for in design review).

## Context

Ticket E2L-1 asks for a calculator web app that performs basic arithmetic (including percentage and decimals), saves every successful calculation automatically, and lets the user view, reuse, delete and clear that history, which must survive a refresh. The ticket names the stack: React.js frontend, Python FastAPI backend, PostgreSQL database.

Both repos are empty: their `main` branches hold only a README. Neither has a Project Context of its own (no `CLAUDE.md`, `.claude/` or `docs/`), so the org conventions apply directly: `.claude/conventions/design/` (including `security/`), plus the stack files `backend/python/fastapi` and `frontend/react`.

The ticket has no login. The org API security conventions expect every route to be authenticated unless it is declared public (API-01), and treat deletion as a privileged operation (API-05). This design declares every route public, deliberately and with the human's approval (see Decisions).

## Repos

| Order | Repo | What changes | Stack |
|---|---|---|---|
| 1 | demo-backend | New FastAPI + PostgreSQL service: evaluates expressions, saves successful calculations, and serves, deletes and clears history. Carries this design and the plan. | `. → FastAPI` |
| 2 | demo-frontend | New React app: calculator keypad and three-line display, history panel with reuse, delete and clear. Uses demo-backend's API. | `. → React` |

## Decisions made during design

| # | Decision | Chosen | Alternatives considered | Why |
|---|---|---|---|---|
| D1 | Repos and order | demo-backend first (docs repo), then demo-frontend | — | The frontend uses the backend's API. |
| D2 | Stacks | demo-backend `backend/python/fastapi`; demo-frontend `frontend/react` | Other org stacks | Named by the ticket; both are org defaults. |
| D3 | Whose history | One shared history, no login. All routes are an explicit public exception to API-01, and deletion is exempt from API-05's role check. | Per-browser anonymous cookie ID; real user accounts | Matches the ticket's scope. Safe only where strangers can't reach the app (see Consequences in the ADR). |
| D4 | Operator order | Normal maths order (× ÷ before + −), no brackets | Pocket-calculator left to right | Matches "display the expression" and how people read history. |
| D5 | Percent | Phone style: after + or −, `a ± b%` = `a ± a×b/100`; otherwise `b% = b/100` | Always ÷ 100 | What people mean by "add 10%". |
| D6 | Reuse | Both "Use result" and "Edit expression" per history row | Result only; expression only | Covers both meanings of reuse for one extra button. |
| D7 | Where maths happens | Backend is the single evaluator: it parses, computes, saves and returns the result | Frontend calculates and backend stores; both calculate | One calculator, so history always matches what was shown and can't hold made-up results. |
| D8 | Request limit (API-35, design decision) | 120 requests per minute per IP on every endpoint; 429 `RATE_LIMITED` + `Retry-After` | No numeric limit (starting point); extra 5/min on clear-all | Satisfies API-33 for public routes without affecting normal use. |
| D9 | Rate limiter implementation (my call) | Small in-process fixed-window middleware with memory bounded by pruning; no extra library | A third-party limiter | No dependency to vet; no shared cache exists (API-36 doesn't apply). |
| D10 | Deletion (database conventions) | Soft delete via `deleted_at`; clear-all sets `deleted_at` on every active row | Hard delete | Org rule for user-facing data. |
| D11 | Number handling (my call) | Python `Decimal`; results rounded half-even to 10 decimal places, trailing zeros removed, sent as a JSON string; ≥ 10^15 refused; at most 15 digits per number, 200 characters per expression | Floats | Exact decimals (0.1 + 0.2 = 0.3) that survive JSON. |
| D12 | UI behaviours (my call) | Keyboard support; input guards (single decimal point, operator replacement, unary minus after × ÷, % only after a number); digit after a result starts fresh, operator continues; single delete is immediate, clear-all is confirmed inline | — | Standard calculator behaviour; prevents most invalid input before it reaches the server. |
| D13 | Local Postgres (my call) | `docker-compose.yml` in demo-backend runs Postgres for development and tests | SQLite for tests | Tests exercise the real database engine without a cloud service. |
| D14 | History state (my call) | `App.tsx` holds the history list shared by the calculator and history features | A state store | REACT-03: local state first; only two features share it. |
| D15 | Display layout (design review) | Three lines: expression, result in large text, and a fixed-height message line at the bottom for "Saving…" and calculator error messages | Two lines with messages in place of the result; previous calculation on a top line | The reviewer asked for a three-line display; a fixed message line keeps the layout steady when errors appear. A live answer while typing was ruled out: only the backend calculates (D7), so it would mean a request per keystroke against the 120/min limit (D8). |

## Architecture

```
Browser (demo-frontend, React SPA)
  ├─ calculator feature ──┐
  ├─ history feature ─────┤  src/api/calculationsApi.ts (only backend caller)
  └─ App.tsx (history state)        │  HTTPS JSON, CORS allowlist, no credentials
                                    ▼
demo-backend (FastAPI)
  middleware: request ID → JSON logging → security headers → rate limit (120/min/IP)
  calculations router (thin) → service → expression evaluator (pure, Decimal)
                                     └→ repository (SQLAlchemy 2, psycopg 3, pool)
                                                 ▼
                                    PostgreSQL: table `calculations`
```

The backend is stateless apart from the database and the in-process rate-limit counters. The frontend never computes results. It builds the expression string, sends it, and shows what comes back.

## Components

### demo-backend

Follows the `backend/python/fastapi` layout: Python 3.12+, uv with `uv.lock` committed, ruff, pytest.

- `app/main.py`: `create_app()` registers the middleware, error handlers and routers. `docs_url`, `redoc_url` and `openapi_url` are `None` (FAPI-08). Run with Uvicorn `--no-server-header`.
- `app/config.py`: one `pydantic-settings` class. `DATABASE_URL` is required and startup fails if it's missing. Also `CORS_ALLOWED_ORIGINS` (comma-separated), `RATE_LIMIT_PER_MINUTE` (default 120), `TRUSTED_PROXIES` (comma-separated, default empty) and `LOG_LEVEL`.
- `app/errors.py`: `AppError` base plus `ValidationError` (400), `NotFoundError` (404), `InvalidExpressionError`, `DivisionByZeroError` and `ResultOutOfRangeError` (422), `RateLimitedError` (429) and `InternalError` (500), each with its error code.
- `app/error_handlers.py`: maps every `AppError`, FastAPI/Pydantic request-validation errors, `HTTPException` (404, 405), malformed JSON and unexpected exceptions to the org error envelope (FAPI-06). A client error never returns 500, and 500 responses carry a generic message only.
- `app/middleware.py`:
  - **Request ID:** generates a UUID per request, puts it in the logs, `meta.requestId` and the `X-Request-Id` header.
  - **Structured JSON logging:** method, path, status and duration at INFO; 4xx at WARN; 5xx at ERROR with the stack trace.
  - **Security headers** on every response: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and no `Server` header.
  - **Rate limiter:** fixed 60-second window per client IP, limit from `RATE_LIMIT_PER_MINUTE`. Over the limit it returns 429 `RATE_LIMITED` with `Retry-After` (seconds to the end of the window). Expired windows are pruned so memory stays bounded. The client IP is the connection IP; `X-Forwarded-For` is used only when the connection comes from an address in `TRUSTED_PROXIES` (API-37).
- CORS through `CORSMiddleware`: `allow_origins` from `CORS_ALLOWED_ORIGINS`, methods `GET, POST, DELETE`, header `Content-Type`, `allow_credentials=False`, and `X-Request-Id` exposed (FAPI-09).
- `app/db.py`: SQLAlchemy 2 engine (psycopg 3) with explicit pool limits and a session dependency.
- `app/calculations/`
  - `router.py`: HTTP only. Parses the request, calls the service and returns the envelope. Routes are plain `def`, because the database calls block (FAPI-10).
  - `schemas.py`: Pydantic v2 models with `extra="forbid"`:
    - `CalculationCreate`: `expression`, 1–200 characters, matching `^[0-9.+\-*/%]+$`.
    - `CalculationOut`: `id`, `expression`, `result` (string) and `createdAt`.
    - Pagination query: `page ≥ 1`, `1 ≤ pageSize ≤ 100`.
  - `expression.py`: pure, with no FastAPI or DB imports. It has a tokenizer and a recursive-descent parser over `Decimal` (a local context with 28-digit precision), and never uses `eval`/`exec`. Grammar:
    ```
    expression := term (('+' | '-') term)*
    term       := factor (('*' | '/') factor)*
    factor     := '-'? number '%'?
    number     := digit{1,15} ('.' digit+)?  |  '.' digit+     (at most 15 digits in total)
    ```
    Percent: when the term right after a `+` or `-` is a single factor carrying `%`, its value is `left × b / 100`, where `left` is the value of the expression so far. In every other position, `b%` is `b / 100`. Examples: `200+10%` = 220; `200-10%` = 180; `200*10%` = 20; `50%` = 0.5; `5+3*10%` = 5.3; `2*100+10%` = 220.
    The result is rounded half-even to 10 decimal places, trailing zeros are removed, and `-0` becomes `0`. If `|result| ≥ 10^15` it raises `ResultOutOfRangeError`.
    Errors: a dangling operator, two operators in a row (except a unary minus at the start or right after an operator), a lone or second decimal point, a number with more than 15 digits, or `%` not after a number raise `InvalidExpressionError`. Dividing by zero raises `DivisionByZeroError`.
  - `service.py`: `create_calculation(expression)` evaluates, then saves only on success. Also `list_calculations(page, page_size)`, `delete_calculation(id)` (raises `NotFoundError` when the id is unknown or already deleted) and `clear_calculations()`. No FastAPI imports (FAPI-02).
  - `repository.py`: every query filters `deleted_at IS NULL` and selects explicit columns, never `SELECT *`. List is ordered by `created_at DESC, id DESC` with `LIMIT/OFFSET` and a count. Delete and clear set `deleted_at = now()` and `updated_at = now()`.
  - `models.py`: SQLAlchemy model for `calculations`.
- `app/health/router.py`: `GET /health` returns `{status: "ok"}`.
- `alembic/`: one reversible migration that creates the table and index (both `upgrade` and `downgrade`):
  ```
  calculations
    id          UUID PRIMARY KEY            -- generated by the app (uuid4)
    expression  TEXT NOT NULL
    result      NUMERIC(30,10) NOT NULL
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
    deleted_at  TIMESTAMPTZ NULL            -- null = active
  idx_calculations_created_at ON calculations (created_at DESC) WHERE deleted_at IS NULL
  ```
- `docker-compose.yml` (local Postgres), `.env.example` (every variable, placeholder values only), `.gitignore` (`.env*` except `.env.example`, `.venv`), `README.md` (setup, migrate, run, test).

### demo-frontend

Follows the `frontend/react` layout: Node 24, React 19, Vite, TypeScript `~6.0` strict, Tailwind CSS 4, ESLint and Prettier, Vitest with Testing Library, and a committed `package-lock.json`.

- `src/main.tsx`, `src/index.css` (Tailwind entry).
- `src/App.tsx`: composes the features and owns the history state: items, page, total and loading/error. It also creates the API client and passes it down (REACT-08). After a successful `=`, it prepends the new item. Responsive layout: side by side at `md` and wider, stacked below.
- `src/calculator/`
  - `Calculator.tsx`: holds the expression, the last result, the error and the pending state. On `=` it calls `api.createCalculation` and disables `=` while the request is pending (REACT-07). It handles keyboard input: digits, `.`, `+ - * /`, `%`, Enter or `=`, Backspace and Escape.
  - `Keypad.tsx`, `Display.tsx`: buttons and the three-line display (D15):
    - line 1: the expression, shown with `×` and `÷`;
    - line 2: the result in large text;
    - line 3: the message line, always rendered at a fixed height and empty when there's nothing to say. It shows "Saving…" while `=` is pending and the mapped error message when a calculation fails.
    - Lines 2 and 3 are an `aria-live="polite"` region (REACT-09).
  - `expressionInput.ts`: pure functions with no React:
    - `appendKey(state, key)` applies the input guards from D12, and the after-result rule (a digit starts fresh, an operator continues from the result).
    - `backspace(state)` and `clear()`.
    - `toApiExpression` and `toDisplayExpression` map between ASCII and × ÷.
- `src/history/`
  - `HistoryPanel.tsx`: the list, "Show more", the empty state, and "Clear history" with an inline "Delete all history? Yes / Cancel" confirm.
  - `HistoryItem.tsx`: shows `expression = result` and the date/time, with "Use result", "Edit expression" and a delete button (`aria-label="Delete calculation <expression>"`). Text is rendered as text only (REACT-10).
  - `formatDateTime.ts`: `Intl.DateTimeFormat` with the browser locale, date and time to the minute.
- `src/api/`
  - `calculationsApi.ts`: `createCalculation`, `listCalculations(page, pageSize)`, `deleteCalculation(id)` and `clearCalculations()`. The base URL comes from `import.meta.env.VITE_API_BASE_URL`. Every request uses `AbortSignal.timeout(10000)` (REACT-06).
  - `apiError.ts`: one `ApiError` type with `code` (the backend code, or `NETWORK_ERROR`/`TIMEOUT`) and a generic user message.
  - `errorMessages.ts`: maps each code to the user messages in the Summary.
- `.env.example` (`VITE_API_BASE_URL`), `README.md` (setup, run, test, build).

## Interfaces

**Provider:** demo-backend. **Consumer:** demo-frontend (`src/api/` only). Base URL: configured (`VITE_API_BASE_URL`). All routes are public (D3). JSON bodies with `Content-Type: application/json`. Every response carries `X-Request-Id`. Dates are ISO 8601 UTC (`2026-12-09T11:37:00Z`).

**Success envelope:** `{"data": <object|array>, "meta": {"requestId": "<uuid>"}}`. Lists add `"pagination": {"page", "pageSize", "totalItems", "totalPages"}`.

**Error envelope:** `{"error": {"code": "<CODE>", "message": "<human readable>", "details": [{"field", "issue"}]}, "meta": {"requestId": "<uuid>"}}`.

**Calculation object:**
```json
{ "id": "3f1c…-uuid", "expression": "200+10%", "result": "220", "createdAt": "2026-12-09T11:37:00Z" }
```
`expression` is ASCII (`*` and `/`, no spaces), stored as received. `result` is a decimal string, at most 10 decimal places, with no trailing zeros.

| # | Method & path | Request | Success | Errors |
|---|---|---|---|---|
| 1 | `POST /calculations` | `{"expression": "200+10%"}`, 1–200 characters from `0-9 . + - * / %`, no extra fields | `201`, data = calculation object | `400 VALIDATION_ERROR` (missing, wrong type, too long, bad characters, extra fields, malformed JSON); `422 INVALID_EXPRESSION`; `422 DIVISION_BY_ZERO`; `422 RESULT_OUT_OF_RANGE`. Nothing is saved on any error. |
| 2 | `GET /calculations?page=1&pageSize=20` | `page ≥ 1` (default 1), `1 ≤ pageSize ≤ 100` (default 20) | `200`, data = array of calculation objects, newest first, plus pagination | `400 VALIDATION_ERROR` |
| 3 | `DELETE /calculations/{id}` | `id` UUID | `204`, no body | `400 VALIDATION_ERROR` (not a UUID); `404 NOT_FOUND` (unknown or already deleted) |
| 4 | `DELETE /calculations` | — | `204`, no body (also when history is already empty) | — |
| 5 | `GET /health` | — | `200`, `{"data": {"status": "ok"}, "meta": {...}}` | — |

**On every route:** `429 RATE_LIMITED` with a `Retry-After` header after 120 requests per minute from one IP; `405` and unknown paths (`404 NOT_FOUND`) in the error envelope; `500 INTERNAL_ERROR` with a generic message.

**CORS:** origins from `CORS_ALLOWED_ORIGINS`; methods `GET, POST, DELETE`; header `Content-Type`; no credentials; `X-Request-Id` exposed.

**Frontend message mapping:** `DIVISION_BY_ZERO` → "Can't divide by zero"; `INVALID_EXPRESSION` and `VALIDATION_ERROR` → "Invalid expression"; `RESULT_OUT_OF_RANGE` → "Number too large"; `RATE_LIMITED` → "Too many requests, try again in a moment"; `NETWORK_ERROR`, `TIMEOUT`, `INTERNAL_ERROR` and anything else → "Can't reach the server, try again". On the calculator side they appear in the display's message line; on the history side the same codes produce the same messages next to the list.

## Data flow

1. **Calculate:** the user types and presses `=`. `Calculator` converts the expression to ASCII and calls `POST /calculations`.
   - The backend applies the rate limit, validates the schema, evaluates with `expression.py` and inserts the row in one transaction, then returns 201.
   - The frontend shows the result, prepends the item to the history in `App`, and increments the total.
   - While the request is pending, the display's message line shows "Saving…".
   - On an error response the expression stays, the mapped message shows in the display's message line, and nothing is saved.
2. **Load history:** on first render `App` calls `GET /calculations?page=1&pageSize=20`. "Show more" requests the next page and appends it, skipping any id already shown (an item prepended after the first load can shift the pages). "Show more" is hidden once `page ≥ totalPages`.
3. **Use result / Edit expression:** client-side only. The calculator's state becomes the result as a fresh entry (so a following operator continues from it), or the expression converted to × ÷ for editing.
4. **Delete one:** `DELETE /calculations/{id}`. On 204 or 404 the row is removed from the list and the total decremented, since 404 means it's already gone, perhaps deleted by another user of the shared history. Other errors show the mapped message and keep the row.
5. **Clear all:** confirm, then `DELETE /calculations`. On 204 the list empties and shows "No calculations yet".
6. **Refresh or reopen:** step 2 runs again. The history comes from the database, so it persists.

## Error handling

- **Backend:**
  - Errors are raised as specific `AppError` subclasses in the service and evaluator. They're caught only at the boundary by `error_handlers.py`, which writes the org envelope with the request ID.
  - 4xx are logged at WARN and 5xx at ERROR with full context. Responses never contain stack traces, SQL or internal paths (API-24).
  - Database connection failures surface as `500 INTERNAL_ERROR`.
  - Evaluation happens before the insert, so a failed calculation never touches the database.
- **Logging:** structured JSON with the request ID. Successful creations are logged at INFO with the calculation id (expressions hold no PII, but logs carry ids, not bodies). No secrets are ever logged; `DATABASE_URL` is never logged.
- **Frontend:**
  - Every API call goes through `calculationsApi.ts` and fails into `ApiError`; there are no unhandled promise rejections.
  - Calculator errors are shown with the mapped generic message in the display's message line, inside the `aria-live` region; history errors appear next to the list.
  - Buttons that trigger a request are disabled while it's pending.
  - A failed history load shows "Can't reach the server, try again" with a retry button in the history panel.

## Testing

### demo-backend

pytest with `TestClient`. API and repository tests run against the local Postgres from `docker-compose.yml`, with a fresh schema per test session and tables truncated between tests. `uv run pytest -q`, `uv run ruff check .` and `uv run ruff format --check .` must pass.

- **`expression.py` unit tests:**
  - Order of operations: `2+3*4` = 14, `10-4/2` = 8.
  - Every % case from Components (`200+10%`, `200-10%`, `200*10%`, `200/10%`, `50%`, `5+3*10%`, `2*100+10%`).
  - Decimals: `0.1+0.2` = 0.3, `.5+1` = 1.5, `1/3` = 0.3333333333.
  - Negatives: `-5+3`, `5*-3`.
  - Errors: division by zero; malformed input (`5+`, `+`, `1..2`, `1.2.3`, `5**2`, `%5`); more than 15 digits; a result ≥ 10^15; `-0` normalised to `0`.
- **API tests, one per acceptance criterion:**
  - POST success returns 201 and the row is saved.
  - POST with each error code saves nothing.
  - 400 cases: extra field, bad characters, over 200 characters, malformed JSON.
  - GET returns newest first, with paging and pageSize bounds.
  - DELETE one returns 204, and the row disappears from GET.
  - DELETE an unknown or already deleted id returns 404; a non-UUID returns 400.
  - DELETE all returns 204 and GET is then empty.
  - Envelope and `X-Request-Id` on success and error.
  - Unknown route and 405 come back in the envelope.
  - Security headers are present and the `Server` header is absent.
  - The CORS allowlist accepts a configured origin and rejects another.
  - Rate limit: request 121 within a window returns 429 with `Retry-After`, using a small configured limit in tests.
  - Docs routes return 404.
- **Migration test:** upgrade, then downgrade, then upgrade, on an empty database.

### demo-frontend

Vitest with Testing Library, using a fake API client passed in (REACT-08) and `afterEach(cleanup)` in the setup. `npm run lint`, `npm test` and `npm run build` must pass.

- **`expressionInput.ts` unit tests:**
  - A single decimal point per number.
  - Operator replacement, and unary minus after × ÷.
  - `%` only after a number.
  - Backspace and clear.
  - A digit after a result starts fresh; an operator after a result continues from it.
  - ASCII and display mapping.
- **Component tests (what the user sees):**
  - Keypad and keyboard input build the displayed expression.
  - The display renders three lines; the message line is present and keeps its space when empty.
  - `=` calls the API with the ASCII expression and shows the result; while pending, `=` is disabled and the message line shows "Saving…".
  - Each error code shows its message in the message line and keeps the expression.
  - History loads on start with date/time shown, "Show more" appends without duplicates, and the empty state appears when there are no entries.
  - "Use result" and "Edit expression" fill the calculator.
  - Delete removes the row, including when the API answers 404.
  - Clear asks for confirmation; Cancel keeps the list and Yes empties it.
  - A failed history load shows a retry option.
  - The result and message lines are an `aria-live` region.

## Out of scope

- Login, user accounts, or per-browser or per-person history (D3).
- Brackets, memory keys, scientific functions, and keyboard shortcuts beyond those listed.
- Exporting, searching or filtering history.
- A hard-delete or retention job for soft-deleted rows.
- Offline calculation when the backend is unreachable (D7).
- Deployment, hosting and CI pipelines. Each repo's README covers local setup only.
- A shared rate-limit store across several backend instances (see the ADR's Consequences).
