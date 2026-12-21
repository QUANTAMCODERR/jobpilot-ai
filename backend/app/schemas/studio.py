from datetime import datetime
from pydantic import BaseModel, Field


class TailoredExperienceItem(BaseModel):
    company: str = Field(min_length=1, max_length=150)
    role_title: str = Field(min_length=1, max_length=150)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    highlights: list[str] = Field(default_factory=list)


class TailoredProjectItem(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    tech_stack: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)


class TailoredResumeResponse(BaseModel):
    id: str
    user_id: str
    job_id: str
    career_profile_id: str | None = None
    headline: str | None = None
    tailored_summary: str | None = None
    highlighted_skills: list[str] = Field(default_factory=list)
    tailored_experience: list[TailoredExperienceItem] = Field(default_factory=list)
    tailored_projects: list[TailoredProjectItem] = Field(default_factory=list)
    ats_keywords_matched: list[str] = Field(default_factory=list)
    generation_method: str
    is_user_approved: bool
    created_at: datetime
    updated_at: datetime


class CoverLetterResponse(BaseModel):
    id: str
    user_id: str
    job_id: str
    tailored_resume_id: str | None = None
    subject_line: str | None = None
    content: str
    generation_method: str
    is_user_approved: bool
    created_at: datetime
    updated_at: datetime


class StudioBundleResponse(BaseModel):
    job_id: str
    job_title: str
    company: str
    tailored_resume: TailoredResumeResponse | None = None
    cover_letter: CoverLetterResponse | None = None


class TailoredResumeUpdateRequest(BaseModel):
    headline: str | None = Field(default=None, max_length=200)
    tailored_summary: str | None = Field(default=None, max_length=2500)
    highlighted_skills: list[str] = Field(default_factory=list)
    tailored_experience: list[TailoredExperienceItem] = Field(default_factory=list)
    tailored_projects: list[TailoredProjectItem] = Field(default_factory=list)
    is_user_approved: bool = True


class CoverLetterUpdateRequest(BaseModel):
    subject_line: str | None = Field(default=None, max_length=250)
    content: str = Field(min_length=20, max_length=8000)
    is_user_approved: bool = True