from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

from app.core.config import Settings


class NormalizedJobRecord(BaseModel):
    source_name: str
    external_id: str | None = None
    dedupe_key: str
    title: str
    company: str
    description: str
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    min_experience: float | None = None
    max_experience: float | None = None
    location: str | None = None
    is_remote: bool = False
    salary_text: str | None = None
    employment_type: str | None = None
    application_url: str
    published_at: datetime | None = None
    expires_at: datetime | None = None
    is_expired: bool = False
    is_valid_url: bool = True
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class SourceFetchResult(BaseModel):
    source_name: str
    status: Literal["ok", "skipped", "error"]
    fetched_count: int = 0
    error_message: str | None = None
    jobs: list[NormalizedJobRecord] = Field(default_factory=list)


class BaseJobSourceAdapter(ABC):
    source_name: str

    @abstractmethod
    async def fetch_jobs(
        self,
        roles: list[str],
        locations: list[str],
        settings: Settings,
    ) -> SourceFetchResult:
        raise NotImplementedError