from dataclasses import dataclass
from typing import Any, TypedDict
from uuid import UUID
import asyncpg

from app.core.config import Settings
from app.repositories.agent_repository import AgentRepository
from app.repositories.application_repository import ApplicationRepository
from app.repositories.job_repository import JobRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.resume_repository import ResumeRepository
from app.repositories.studio_repository import StudioRepository


class PipelineState(TypedDict, total=False):
    user_id: str
    task_id: str
    force_when_paused: bool
    max_jobs: int
    max_prepare_top: int
    automation_paused: bool
    has_career_profile: bool
    target_roles: list[str]
    target_locations: list[str]
    candidate_yoe_fallback: float | None
    candidate_headline_fallback: str | None
    source_results: dict[str, Any]
    discovered_jobs: list[dict[str, Any]]
    recommended_job_ids: list[str]
    tailored_job_ids: list[str]
    prepared_application_ids: list[str]
    summary_message: str
    errors: list[str]


@dataclass
class AgentRuntime:
    conn: asyncpg.Connection
    settings: Settings
    user_id: UUID
    task_id: UUID
    agent_repo: AgentRepository
    profile_repo: ProfileRepository
    resume_repo: ResumeRepository
    job_repo: JobRepository
    studio_repo: StudioRepository
    app_repo: ApplicationRepository