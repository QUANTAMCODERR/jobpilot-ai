from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator


EmploymentType = Literal["full_time", "internship", "contract", "freelance"]


class SkillItem(BaseModel):
    skill_name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="general", max_length=50)


class ExperienceItem(BaseModel):
    company: str = Field(min_length=1, max_length=150)
    role_title: str = Field(min_length=1, max_length=150)
    employment_type: EmploymentType = "full_time"
    location: str | None = Field(default=None, max_length=120)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    is_current: bool = False
    highlights: list[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    tech_stack: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)
    project_url: str | None = Field(default=None, max_length=300)


class EducationItem(BaseModel):
    institution: str = Field(min_length=1, max_length=200)
    degree: str | None = Field(default=None, max_length=150)
    field_of_study: str | None = Field(default=None, max_length=150)
    start_year: str | None = Field(default=None, max_length=20)
    end_year: str | None = Field(default=None, max_length=20)
    grade: str | None = Field(default=None, max_length=50)


class CareerProfileData(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=120)
    headline: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    years_of_experience: float | None = Field(default=None, ge=0, le=60)
    technologies: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    linkedin_url: str | None = Field(default=None, max_length=300)
    github_url: str | None = Field(default=None, max_length=300)
    portfolio_url: str | None = Field(default=None, max_length=300)
    skills: list[SkillItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)

    @field_validator("technologies", "certifications")
    @classmethod
    def clean_string_list(cls, items: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in items:
            cleaned = item.strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
        return result


class CareerProfileResponse(CareerProfileData):
    id: str
    user_id: str
    source_resume_id: str | None = None
    is_user_verified: bool
    created_at: datetime
    updated_at: datetime


class CareerProfileUpdateRequest(CareerProfileData):
    pass


class ResumeResponse(BaseModel):
    id: str
    file_name: str
    file_type: Literal["pdf", "docx"]
    file_size_bytes: int
    parse_status: Literal["pending", "parsed", "failed"]
    parse_error: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ResumeUploadResponse(BaseModel):
    resume: ResumeResponse
    career_profile: CareerProfileResponse
    extraction_method: str


class SignedUrlResponse(BaseModel):
    download_url: str
    expires_in_seconds: int