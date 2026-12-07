# Define the data structure for the incoming request
import re
from datetime import date, timedelta

from pydantic import BaseModel, EmailStr, Field, HttpUrl, field_validator
from pydantic_core.core_schema import ValidationInfo

ISSUE_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*-\d+$")


def normalize_issue_key(raw: str) -> str:
    normalized = raw.strip().upper()
    if not ISSUE_KEY_RE.match(normalized):
        raise ValueError("Invalid ticket ID format (expected e.g. PROJ-123)")
    return normalized


class JiraCredentials(BaseModel):
    jira_domain: HttpUrl
    email: EmailStr
    api_token: str

    @field_validator("jira_domain", mode="after")
    @classmethod
    def normalize_jira_domain(cls, v: HttpUrl) -> str:
        return str(v).rstrip("/")


class LogRequest(JiraCredentials):
    start_date: date
    end_date: date
    include_issues: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("include_issues", mode="after")
    @classmethod
    def normalize_include_issues(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(normalize_issue_key(v) for v in values))

    @field_validator("end_date", mode="after")
    def validate_date_range(cls, value: date, info: ValidationInfo):
        start_date = info.data.get("start_date")

        if start_date:
            if value < start_date:
                raise ValueError("End date must be after or the same as Start date")

            date_diff = value - start_date
            if date_diff > timedelta(days=45):
                raise ValueError(
                    "End date must be no more than 45 days after Start date"
                )
        return value
