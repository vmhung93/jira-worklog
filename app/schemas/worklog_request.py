import re

from pydantic import AwareDatetime, field_validator

from app.schemas.log_request import JiraCredentials, normalize_issue_key

DURATION_TOKEN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([wdhm])")
UNIT_SECONDS = {
    "w": 5 * 8 * 3600,
    "d": 8 * 3600,
    "h": 3600,
    "m": 60,
}


def parse_duration_to_seconds(raw: str) -> int:
    """Parse Jira-style or decimal durations (e.g. '1h 30m', '45m', '1.5h') into seconds."""
    text = raw.strip().lower()
    if not text:
        raise ValueError("Duration is required (e.g. '1h 30m', '45m', '1.5h')")

    pos = 0
    total_seconds = 0.0
    seen_units: set[str] = set()

    while pos < len(text):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text):
            break

        match = DURATION_TOKEN_RE.match(text, pos)
        if not match:
            raise ValueError(
                "Invalid duration format. Use w, d, h, or m (e.g. '1h 30m', '45m', '1.5h')"
            )

        amount_str, unit = match.groups()
        if unit in seen_units:
            raise ValueError(f"Duplicate duration unit '{unit}'")
        seen_units.add(unit)

        total_seconds += float(amount_str) * UNIT_SECONDS[unit]
        pos = match.end()

    seconds = round(total_seconds)
    if seconds < 60:
        raise ValueError("Duration must be at least 1 minute (e.g. '1m', '0.5h')")
    return seconds


class CreateWorklogRequest(JiraCredentials):
    issue_key: str
    started: AwareDatetime
    duration: str
    comment: str | None = None

    @field_validator("issue_key", mode="after")
    @classmethod
    def validate_issue_key(cls, v: str) -> str:
        return normalize_issue_key(v)

    @field_validator("duration", mode="after")
    @classmethod
    def validate_duration(cls, v: str) -> str:
        parse_duration_to_seconds(v)
        return v.strip()

    @field_validator("comment", mode="after")
    @classmethod
    def normalize_comment(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None

    @property
    def time_spent_seconds(self) -> int:
        return parse_duration_to_seconds(self.duration)

    @property
    def jira_started(self) -> str:
        return self.started.strftime("%Y-%m-%dT%H:%M:%S.000%z")
