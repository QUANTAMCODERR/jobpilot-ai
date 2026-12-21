from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator

from app.integrations.job_sources.normalizer import is_valid_http_url

MatchStatus = Literal["new", "saved", "dismissed", "applied"]
EditableMatchStatus = Literal["new", "saved", "dismissed"]


class JobDiscoveryRequest(BaseModel):
    roles: list[str] | None = None
    locations: list[str] | None = None
    max_jobs: int = Field(default=20, ge=1, le=20)


class ManualJobImportRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    company: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=20, max_length=15000)
    application_url: str = Field(min_length=8, max_length=500)
    location: str | None = Field(default="India", max_length=150)
    is_remote: bool = False
    salary_text: str | None = Field(default=None, max_length=120)
    employment_type: str | None = Field(default=None, max_length=80)

    @field_validator("application_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not is_valid_http_url(cleaned):
            raise ValueError("Application URL must be a valid http:// or https:// URL.")
        return cleaned


class JobMatchItem(BaseModel):
    match_id: str
    job_id: str
    source_name: str
    title: str
    company: str
    location: str | None = None
    is_remote: bool
    salary_text: str | None = None
    employment_type: str | None = None
    application_url: str
    published_at: datetime | None = None
    required_skills: list[str]
    min_experience: float | None = None
    max_experience: float | None = None
    skills_score: float
    experience_score: float
    role_score: float
    education_score: float
    location_score: float
    total_score: float
    weights_used: dict[str, float]
    matched_skills: list[str]
    missing_skills: list[str]
    unknown_factors: list[str]
    match_explanation: str | None = None
    is_recommended: bool
    status: MatchStatus
    created_at: datetime


class JobDetailResponse(JobMatchItem):
    description: str


class MatchStatusUpdateRequest(BaseModel):
    status: EditableMatchStatus


class SearchRunResponse(BaseModel):
    id: str
    trigger_type: str
    status: str
    target_roles: list[str]
    target_locations: list[str]
    sources_queried: list[str]
    source_results: dict
    total_fetched: int
    unique_processed: int
    recommended_count: int
    started_at: datetime
    completed_at: datetime | None = None


class DiscoveryRunResponse(BaseModel):
    search_run: SearchRunResponse
    matches: list[JobMatchItem]