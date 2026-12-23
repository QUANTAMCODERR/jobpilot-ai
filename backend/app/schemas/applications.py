from datetime import date, datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

ApplicationStatus = Literal[
    "prepared",
    "pending_approval",
    "approved",
    "submitted",
    "unverified",
    "interview",
    "rejected",
    "withdrawn",
]

ApprovalStatus = Literal["pending", "approved", "rejected"]
ApprovalDecision = Literal["approved", "rejected"]
SubmissionOutcome = Literal["submitted", "uncertain"]
TrackerEditableStatus = Literal[
    "submitted",
    "unverified",
    "interview",
    "rejected",
    "withdrawn",
]


class PrepareApplicationRequest(BaseModel):
    job_id: str = Field(min_length=1)
    submission_notes: str | None = Field(default=None, max_length=1000)


class BatchPrepareRequest(BaseModel):
    job_ids: list[str] | None = None
    max_prepare: int = Field(default=10, ge=1, le=20)


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalDecision
    note: str | None = Field(default=None, max_length=500)


class SubmitApplicationRequest(BaseModel):
    submission_outcome: SubmissionOutcome = "submitted"
    notes: str | None = Field(default=None, max_length=1000)


class TrackerUpdateRequest(BaseModel):
    status: TrackerEditableStatus
    follow_up_date: date | None = None
    submission_notes: str | None = Field(default=None, max_length=1000)


class ApplicationItem(BaseModel):
    id: str
    user_id: str
    job_id: str
    job_title: str
    company: str
    location: str | None = None
    application_url: str
    tailored_resume_id: str | None = None
    cover_letter_id: str | None = None
    status: ApplicationStatus
    approval_status: ApprovalStatus
    approved_at: datetime | None = None
    decision_note: str | None = None
    prepared_payload: dict[str, Any]
    submission_notes: str | None = None
    applied_at: datetime | None = None
    follow_up_date: date | None = None
    created_at: datetime
    updated_at: datetime


class BatchPrepareResponse(BaseModel):
    prepared_count: int
    skipped_duplicates: int
    failed_count: int
    applications: list[ApplicationItem]


class ApplicationEventItem(BaseModel):
    id: str
    event_type: str
    details: dict[str, Any]
    created_at: datetime


class ApplicationStatsResponse(BaseModel):
    total: int
    pending_approval: int
    approved: int
    submitted: int
    unverified: int
    interview: int
    rejected: int


class TrackerDashboardResponse(BaseModel):
    stats: ApplicationStatsResponse
    applications: list[ApplicationItem]