from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class ProfileResponse(BaseModel):
    id: str
    email: str
    full_name: str | None = None
    headline: str | None = None
    target_roles: list[str]
    target_locations: list[str]
    years_of_experience: float | None = None
    phone: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    automation_enabled: bool
    created_at: datetime
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    headline: str | None = Field(default=None, max_length=200)
    target_roles: list[str] | None = None
    target_locations: list[str] | None = None
    years_of_experience: float | None = Field(default=None, ge=0, le=60)
    phone: str | None = Field(default=None, max_length=30)
    location: str | None = Field(default=None, max_length=120)
    linkedin_url: str | None = Field(default=None, max_length=300)
    github_url: str | None = Field(default=None, max_length=300)
    portfolio_url: str | None = Field(default=None, max_length=300)
    automation_enabled: bool | None = None

    @field_validator("target_roles", "target_locations")
    @classmethod
    def validate_non_empty_list(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("List must contain at least one non-empty item.")
        return cleaned