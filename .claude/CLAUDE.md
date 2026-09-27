# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Jira Worklog Extractor is a FastAPI web application that retrieves and displays time logged in Jira worklogs within a specified date range. It provides a browser-based dashboard for tracking utilization against an 8-hour/day target.

## Tech Stack

- **Backend:** FastAPI with Uvicorn
- **HTTP Client:** httpx (async, replaced requests)
- **Frontend:** Vanilla HTML/JS with Tailwind CSS (served statically)
- **Package Manager:** uv (replaced pip)
- **Validation:** Pydantic v2
- **Deployment:** Docker (multi-stage build, Alpine-based)

## Commands

### Setup & Development

```bash
# Install dependencies (creates/updates .venv)
uv sync

# Run the API server
uv run python -m app.main

# Or run directly via uvicorn
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Docker

```bash
# Build image
docker build . -t jira-worklog:1.0

# Run container
docker run -p 8000:8000 jira-worklog:1.0
```

### Testing

```bash
# No formal test suite exists; manual testing via UI or curl
curl -X POST http://localhost:8000/api/logged-time \
  -H "Content-Type: application/json" \
  -d '{"jira_domain":"https://your-org.atlassian.net","email":"user@example.com","api_token":"token","start_date":"2026-03-01","end_date":"2026-03-28"}'
```

## Code Architecture

### Entry Points

- **`app/main.py`** - FastAPI app initialization with CORS middleware
- **`app/console.py`** - CLI script for manual Jira queries (legacy, not used by API)

### API Structure

```
/api/health           → GET  health check
/api/logged-time      → POST query Jira worklogs
```

- **`app/routers/api.py`** - Route handlers; `/logged-time` aggregates worklogs (filtered to the caller's accountId and the date range) into:
  ```json
  {
    "logged_time_details": {
      "YYYY-MM-DD": {
        "time_spent_seconds": 0,
        "details": [{"issue", "summary", "date", "start_time", "end_time", "time_spent_hours"}]
      }
    },
    "total_logged_hours": 0.0
  }
  ```
  Only days with logs appear as keys; `details` sorted by `start_time` (`HH:MM` string). The frontend depends on this shape.

### Service Layer

- **`app/service/jira_service.py`** - `JiraService` class with Jira API methods:
  - `get_account_id()` - Look up user ID from email
  - `get_issues()` - JQL search for worklog entries
  - `get_worklogs()` - Fetch worklogs for specific issue
  - Uses `@lru_cache()` singleton via `get_jira_service()` dependency

### Request Validation

- **`app/schemas/log_request.py`** - `LogRequest` Pydantic model:
  - Fields: `jira_domain`, `email`, `api_token`, `start_date`, `end_date`
  - Validates: end_date >= start_date, range <= 45 days, `jira_domain` trailing slash stripped

### Frontend

- **`static/index.html`** - Single-page app with:
  - LocalStorage for credentials (90-day expiry) and start date
  - Dashboard with utilization metrics vs 8h/day target
  - Client-side ticket filter: filters the fetched worklog rows by issue key (full key or number substring, case-insensitive), shows a live sum of matched hours; no backend involvement
  - Filter input and matched-hours box are rebuilt as skeleton-loading placeholders during sync (`fetchLogs()`), same treatment as the metrics/results panels, and are hidden entirely if the sync fails
  - Summary | Chart toggle in the dashboard header swaps the metric cards for a per-day bar chart (Chart.js 4.5.1, pinned via cdnjs `chart.umd.js`); chosen view persisted in localStorage (`jira_dashboard_view`)
  - Chart series built client-side by `buildDailySeries()` from each day's `time_spent_seconds`: every weekday in range (0h days shown as a gray stub) plus weekend days that have logs; dates walked in UTC to avoid timezone day-shifts
  - Bars green ≥ 8h / amber < 8h with a solid 8h target line; chart always shows total hours (ignores ticket filter); clicking a bar scrolls to that day's card (`#day-YYYY-MM-DD`)
  - Chart renders lazily: if data arrives while the chart view is hidden, it is drawn on first toggle (a canvas in a hidden container measures 0px wide)
  - API URL: `https://jira-worklog-api.onrender.com/api` (hardcoded)
  - Constants/state at the top of the `<script>`: `DAILY_TARGET_HOURS`, localStorage keys (`jira_credentials`, `jira_start_date`, `jira_dashboard_view`), and `currentData = { data, startDate, endDate, series }`. Some older code still hardcodes `8` instead of `DAILY_TARGET_HOURS`
  - Date helpers: `toUTC()` + `getUTCDay()` for walking/weekday checks on `YYYY-MM-DD` strings (used by `getWorkingDays()` and `buildDailySeries()`); `toLocalISODate()` for "today" in the user's timezone. Never use `new Date('YYYY-MM-DD')` + `getDay()` or `toISOString()` for local dates — both shift a day depending on timezone
  - Any Jira/API text placed in an `innerHTML` template must go through `escapeHtml()` (issue keys in URLs through `encodeURIComponent`)

## Environment Variables

Create `.env` with:
```env
JIRA_DOMAIN=https://your-org.atlassian.net
EMAIL=user@example.com
API_TOKEN=your-api-token
```

## Key Design Decisions

1. **No backend database** - Frontend stores credentials in browser localStorage
2. **Date range limit** - Max 45 days enforced by Pydantic validator
3. **Jira API** - Uses JQL `worklogAuthor = currentUser() AND worklogDate >= "{start}" AND worklogDate <= "{end}"`
4. **Async HTTP client** - All `JiraService` methods use `httpx.AsyncClient` so the event loop is never blocked
5. **HttpUrl normalization** - `jira_domain` is validated then cast to `str` with trailing slash stripped (Pydantic v2 `HttpUrl` always appends one)
6. **Docker multi-stage build** - Uses `uv` for dependency resolution, minimal Alpine runtime
7. **Hardcoded deployment URL** - Frontend points to Render deployment (`onrender.com`)

## Working Directories

- Code lives under `app/`
- Static frontend assets in `static/`
- Virtual environment created at `.venv/` by uv
- Docker builds from root with COPY operations
