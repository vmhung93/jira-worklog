# AGENTS.md

Guidance for AI coding agents working in **Jira Worklog Extractor**.

## Overview & Tech Stack

Jira Worklog Extractor is a FastAPI web application that fetches a user's logged time from Jira Cloud REST API v3 within a date range (max 45 days) and displays a utilization dashboard against an 8h/day target.

- **Backend:** Python `>=3.12`, FastAPI, Uvicorn, Pydantic v2, `httpx` (async), managed with `uv`
- **Frontend:** Single-page static `static/index.html` using vanilla JS, Tailwind CSS (CDN), Chart.js 4.5.1 (`cdnjs`), Lucide Icons (`unpkg`), and Flatpickr 4.6.13 (`cdnjs`, no build step)
- **Container:** Multi-stage Alpine `Dockerfile` running `uvicorn app.main:app` on port `8000`

## Commands

### Setup & Development

```bash
# Install/sync dependencies into .venv
uv sync

# Run API server (app/main.py)
uv run python -m app.main

# Or run with hot reload via uvicorn
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> Note: FastAPI does not mount or serve `static/`. Open `static/index.html` directly in a browser or serve it separately.

### Docker

```bash
docker build . -t jira-worklog:1.0
docker run -p 8000:8000 jira-worklog:1.0
```

### Verification / Manual Testing

No formal automated test suite exists yet. Verify changes manually against a running server via the UI or `curl`:

```bash
# Health check
curl http://localhost:8000/api/health

# Query worklogs
curl -X POST http://localhost:8000/api/logged-time \
  -H "Content-Type: application/json" \
  -d '{"jira_domain":"https://your-org.atlassian.net","email":"user@example.com","api_token":"token","start_date":"2026-03-01","end_date":"2026-03-28"}'

# Add a worklog
curl -X POST http://localhost:8000/api/worklog \
  -H "Content-Type: application/json" \
  -d '{"jira_domain":"https://your-org.atlassian.net","email":"user@example.com","api_token":"token","issue_key":"PROJ-123","started":"2026-03-28T09:00:00-04:00","duration":"1h 30m","comment":"Worked on feature"}'
```

## Environment Variables & Working Directories

- **Environment variables (`.env`):** Only used by the legacy standalone CLI script (`app/console.py`); the FastAPI API accepts credentials per request in `POST /api/logged-time`.
  ```env
  JIRA_DOMAIN=https://your-org.atlassian.net
  EMAIL=user@example.com
  API_TOKEN=your-api-token
  ```
- **Working directories:** Backend code lives under `app/`, static frontend assets under `static/`, the `uv`-managed virtual environment in `.venv/`, and Docker builds from the repo root.

## Architecture & File Map

- **`app/main.py`**: Initializes FastAPI, configures CORS (`allow_origins=["*"]`, `allow_credentials=False`, `allow_methods=["GET", "POST"]`, `allow_headers=["Content-Type"]`), and mounts `api_router`. Does not serve `static/`.
- **`app/routers/api.py`**:
  - `GET /api/health` -> `{"status": "ok"}`
  - `POST /api/logged-time` -> fetches `accountId`, queries issues, fetches worklogs per issue, filters to `accountId == current_account_id` and `start_date <= logged_date <= end_date`, sorts each day's `details` by `start_time` (`HH:MM`), and returns:
    ```json
    {
      "logged_time_details": {
        "YYYY-MM-DD": {
          "time_spent_seconds": 0,
          "details": [
            {
              "issue": "PROJ-123",
              "summary": "...",
              "date": "YYYY-MM-DD",
              "start_time": "09:00",
              "end_time": "10:30",
              "time_spent_hours": 1.5
            }
          ]
        }
      },
      "total_logged_hours": 0.0
    }
    ```
    Only days with logged work appear as keys. `static/index.html` depends directly on this response shape.
  - `POST /api/worklog` (`201`) -> creates a Jira worklog on `issue_key` via `JiraService.add_worklog` and returns `{"id", "issue", "started", "time_spent_seconds", "time_spent_hours"}`.
- **`app/schemas/log_request.py`**: `JiraCredentials` base model (`jira_domain: HttpUrl` normalized via `normalize_jira_domain` to `str` with trailing slashes stripped, `email: EmailStr`, `api_token: str`) and `LogRequest(JiraCredentials)` (`start_date: date`, `end_date: date`, with `validate_date_range` enforcing `0 <= (end_date - start_date) <= 45` days).
- **`app/schemas/worklog_request.py`**: `CreateWorklogRequest(JiraCredentials)` (`issue_key`, `started: AwareDatetime`, `duration: str`, `comment: str | None`) with `parse_duration_to_seconds()` supporting Jira (`w`, `d`, `h`, `m`) and decimal durations (`>= 60s`), uppercase `^[A-Z][A-Z0-9_]*-\d+$` validation, and `jira_started` formatting (`%Y-%m-%dT%H:%M:%S.000%z`).
- **`app/service/jira_service.py`**: `JiraService` (stateless singleton via `@lru_cache()` on `get_jira_service()`) using `httpx.AsyncClient` and Jira Cloud REST API v3 with Basic Auth `(email, api_token)`:
  - `get_account_id`: `GET /rest/api/3/user/search?query={email}`
  - `get_issues`: `GET /rest/api/3/search/jql` (`worklogAuthor = currentUser() AND worklogDate >= "..." AND worklogDate <= "..."`, `fields=["summary"]`, `maxResults=100`)
  - `get_worklogs`: `GET /rest/api/3/issue/{issue_key}/worklog`
  - `add_worklog`: `POST /rest/api/3/issue/{issue_key}/worklog` (accepts `200`/`201`, wraps optional `comment` in Jira v3 ADF doc format, extracts `errorMessages`/`errors` on failure)
- **`app/console.py`**: Legacy standalone CLI script reading `JIRA_DOMAIN`, `EMAIL`, and `API_TOKEN` from `.env`. Unused by the FastAPI app and still imports `requests` (not listed in `pyproject.toml`).
- **`static/index.html`**: Single-page dashboard:
  - Stores credentials in `localStorage` (`jira_credentials` with 90-day expiry, `jira_start_date`, `jira_dashboard_view`).
  - `API_URL` is hardcoded to `https://jira-worklog-api.onrender.com/api` (switch locally when testing against `localhost:8000`).
  - `DAILY_TARGET_HOURS = 8`; top-level state holds `currentData = { data, startDate, endDate, series }`.
  - **Summary | Chart** toggle swaps metric cards and the Chart.js bar chart; `buildDailySeries()` includes all weekdays in range (`0h` shown as a short gray stub) plus weekend days with logs. Bars are green (`>= 8h`) or amber (`< 8h`) with a solid `8h` target line.
  - Lazy chart rendering via `chartNeedsRender` (a canvas inside a `display: none` container measures `0px` wide).
  - Clicking a non-zero chart bar scrolls to `#day-YYYY-MM-DD`.
  - Client-side ticket filter (`#ticketFilter`) filters day cards by issue key substring (case-insensitive) and updates `#filteredSum` live. `#filterControls` shows skeleton placeholders during `fetchLogs()` sync (matching metrics/results) and is cleared/hidden if the sync fails.
  - **Log Time modal (`#logTimeModal`)**: Triggered by the `Log Time` button (Lucide `clock` icon) in the dashboard header; includes free-text Ticket ID, Flatpickr-styled Start Date (`YYYY-MM-DD`, `isValidISODate`; Flatpickr is also used on sidebar `#startDate` and `#endDate`) and free-text 24h `HH:MM` Start Time (`parseStartTime` + `formatLocalOffsetISO`), Jira/decimal Duration with live preview (`parseDurationToSeconds`), and optional Work Description. On success, closes modal, shows `#toast`, and refreshes via `fetchLogs()`.

## Rules & Conventions (Do Not Break)

- **Keep HTTP calls async:** All `JiraService` methods must remain `async def` using `httpx.AsyncClient`; do not revert to synchronous `requests`.
- **Preserve HTTP error propagation:** Keep `except HTTPException: raise` in `app/routers/api.py` so Jira API status codes pass through instead of turning into `500`.
- **XSS safety in frontend:** Any Jira/API string interpolated into `innerHTML` (summaries, issue keys, times, error messages) must pass through `escapeHtml()`. Issue keys in URLs must use `encodeURIComponent()`.
- **Timezone-safe date handling in JS:** Use `toUTC()` + `getUTCDay()` when iterating `YYYY-MM-DD` strings or checking weekdays (`getWorkingDays()`, `buildDailySeries()`), and `toLocalISODate()` for local "today". Never use `new Date('YYYY-MM-DD')` + `getDay()` or `toISOString()` for local calendar dates.
- **Intentional design choices (do not "fix" unprompted):**
  - No backend database; credentials live in browser `localStorage`.
  - No frontend build step (Tailwind and Chart.js loaded via CDN).
  - 45-day max date range limit in `LogRequest`.
  - `@lru_cache()` stateless singleton on `get_jira_service()`.
  - Bar chart deliberately shows total hours per day and ignores the ticket filter.
  - `details` sorted by `"%H:%M"` `start_time` string (midnight wrap-around is accepted for current use).

## Known Limitations & Low-Priority Open Items

- **No automated tests** in the repository.
- **Sequential & unpaginated Jira requests:** `app/routers/api.py` fetches worklogs sequentially per issue, `JiraService` instantiates a new `httpx.AsyncClient` per call, and neither `/search/jql` (`maxResults=100`) nor `/worklog` paginates.
- **Domain input vs validation:** Frontend placeholder shows `your-org.atlassian.net` without a scheme, whereas `LogRequest.jira_domain` requires `HttpUrl` (`https://...`).
- **Zero working days edge case:** Weekend-only ranges (`workingDays === 0`) produce `Infinity%` or `NaN%` in `displayDashboard()`.
- **Minor frontend cleanup items:** Some spots in `displayDashboard()` and `renderResults()` still hardcode `8` instead of `DAILY_TARGET_HOURS`; `displayDashboard()` declares an unused `credentials` variable; overlapping `fetchLogs()` calls have no request cancellation/sequence guard.
