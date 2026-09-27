---
name: Project Context — Review State (updated 2026-09-27)
description: Resolved issues (incl. 2026-09-27 XSS + timezone fixes), intentional design decisions not to re-flag, and remaining low-priority frontend issues
type: project
---

## Resolved Issues (applied 2026-04-01)

**Async HTTP** — All three `JiraService` methods are now `async def` using `httpx.AsyncClient`. The `requests` library has been removed from the API (only the legacy `app/console.py` still imports it). Do not suggest reverting to synchronous HTTP.

**HttpUrl trailing slash** — A `normalize_jira_domain` validator in `LogRequest` strips the trailing slash Pydantic v2 injects from `HttpUrl`. The field is a plain `str` after validation, so f-string URL construction in the service layer is safe.

**CORS config** — `allow_credentials` is now `False`; `allow_methods` and `allow_headers` are narrowed to `["GET", "POST"]` and `["Content-Type"]`.

**Frontend color map** — `createMetricCard` uses a structured `{ text, bg, border }` object.

**Bare raise** — `except HTTPException: raise` in `api.py`.

---

## Stable Patterns (do not flag)

**`@lru_cache()` on `get_jira_service()`** — intentional singleton. `JiraService` holds no per-request state; credentials are method arguments.

**`start_time` sort in `api.py`** — sorts `"%H:%M"` strings. Would break across midnight; accepted for the current use case.

**45-day range limit** — raised from 31 on 2026-09-22 on purpose.

**Chart ignores the ticket filter** — the bar chart always shows total hours per day. This is deliberate.

**Lazy chart render (`chartNeedsRender`)** — needed because a canvas in a `display:none` container measures 0px. Not dead state.

**Chart.js from cdnjs, Tailwind from CDN** — no build step by design.

---

## Fixed 2026-09-27

**XSS via `innerHTML`** — Jira summaries, issue keys, times and error text now go through `escapeHtml()`; issue key in the browse URL uses `encodeURIComponent`. Flag any new unescaped interpolation of external data as High.

**Timezone day-shift** — `getWorkingDays` now walks with `toUTC()`/`getUTCDay()`; `setInitialDates` uses `toLocalISODate()` instead of `toISOString()`. Verified with node in America/New_York, Asia/Ho_Chi_Minh and UTC.

## Open Issues (low priority; grep to confirm before citing)

- Hardcoded `8` in `displayDashboard` and `renderResults` instead of `DAILY_TARGET_HOURS`.
- Unused `credentials` in `displayDashboard`.
- A range with no working days makes utilization `Infinity%`/`NaN%`.
- Overlapping `fetchLogs()` calls can let a stale response overwrite a newer one.

**Why:** Recorded to avoid re-raising fixed or intentional items and to track what's still open.
**How to apply:** Check this before reviewing the service, CORS config, or frontend. Move items from Open to Fixed once they're resolved.
