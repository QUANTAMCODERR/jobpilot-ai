from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

TaskStatus = Literal["queued", "running", "completed", "failed", "paused"]
StepStatus = Literal["started", "completed", "skipped", "failed"]


class TriggerAgentPipelineRequest(BaseModel):
    force_when_paused: bool = False
    max_jobs: int = Field(default=20, ge=1, le=20)
    max_prepare_top: int = Field(default=3, ge=1, le=10)


class AgentTaskResponse(BaseModel):
    id: str
    user_id: str
    task_type: str
    status: TaskStatus
    current_agent: str | None = None
    input_payload: dict[str, Any]
    result_summary: dict[str, Any]
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AgentExecutionLogResponse(BaseModel):
    id: str
    task_id: str
    agent_name: str
    step_status: StepStatus
    message: str
    metadata: dict[str, Any]
    created_at: datetime


class NotificationResponse(BaseModel):
    id: str
    task_id: str | None = None
    title: str
    message: str
    is_read: bool
    created_at: datetime


class AgentTaskDetailResponse(BaseModel):
    task: AgentTaskResponse
    logs: list[AgentExecutionLogResponse]


class DashboardSummaryResponse(BaseModel):
    automation_enabled: bool
    timezone: str
    daily_max_jobs: int
    min_match_score: float
    has_career_profile: bool
    discovered_jobs_count: int
    recommended_jobs_count: int
    pending_approvals_count: int
    submitted_count: int
    unverified_count: int
    unread_notifications_count: int
    latest_task: AgentTaskResponse | None = None
    notifications: list[NotificationResponse] = Field(default_factory=list)


class AutomationStatusResponse(BaseModel):
    automation_enabled: bool
    timezone: str
    preferred_time_ist: str = "09:00"
    daily_max_jobs: int
    min_match_score: float
    target_roles: list[str]
    target_locations: list[str]