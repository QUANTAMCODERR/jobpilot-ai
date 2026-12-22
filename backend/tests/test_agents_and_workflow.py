import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4
import jwt
from fastapi.testclient import TestClient

from app.agents import job_search_agent as jsa_module
from app.agents.base import AgentRuntime
from app.api.v1.endpoints import agents as agents_endpoint
from app.api.v1.endpoints import automation as auto_endpoint
from app.api.v1.endpoints import dashboard as dash_endpoint
from app.core.config import Settings, get_settings
from app.database.pool import get_db_connection
from app.integrations.job_sources.base import (
    BaseJobSourceAdapter,
    NormalizedJobRecord,
    SourceFetchResult,
)
from app.integrations.job_sources.normalizer import build_dedupe_key
from app.main import app
from app.schemas.agents import (
    AgentExecutionLogResponse,
    AgentTaskResponse,
    DashboardSummaryResponse,
    NotificationResponse,
)
from app.schemas.applications import ApplicationItem
from app.schemas.jobs import JobDetailResponse
from app.schemas.profile import ProfileResponse
from app.schemas.resume import CareerProfileResponse, EducationItem, SkillItem
from app.schemas.studio import CoverLetterResponse, TailoredResumeResponse
from app.workflows.daily_pipeline import compiled_daily_pipeline

TEST_JWT_SECRET = "test-only-jwt-secret-minimum-32-bytes-long!"
TEST_SUPABASE_URL = "https://example.supabase.co"
USER_A_ID = "11111111-1111-1111-1111-111111111111"


class FakeAgentRepo:
    def __init__(self) -> None:
        self.tasks: dict[UUID, AgentTaskResponse] = {}
        self.logs: list[AgentExecutionLogResponse] = []
        self.checkpoints: list[tuple[str, dict]] = []
        self.notifications: list[NotificationResponse] = []

    async def create_task(
        self, conn, user_id: UUID, task_type: str, input_payload: dict
    ) -> AgentTaskResponse:
        tid = uuid4()
        now = datetime.now(timezone.utc)
        t = AgentTaskResponse(
            id=str(tid),
            user_id=str(user_id),
            task_type=task_type,
            status="queued",
            current_agent=None,
            input_payload=input_payload,
            result_summary={},
            error_message=None,
            started_at=None,
            completed_at=None,
            created_at=now,
            updated_at=now,
        )
        self.tasks[tid] = t
        return t

    async def update_task_state(
        self,
        conn,
        task_id: UUID,
        user_id: UUID,
        status,
        current_agent=None,
        result_summary=None,
        error_message=None,
        mark_started=False,
        mark_completed=False,
    ) -> AgentTaskResponse | None:
        existing = self.tasks.get(task_id)
        if existing is None:
            return None
        now = datetime.now(timezone.utc)
        updated = existing.model_copy(
            update={
                "status": status,
                "current_agent": current_agent or existing.current_agent,
                "result_summary": (
                    result_summary
                    if result_summary is not None
                    else existing.result_summary
                ),
                "error_message": error_message or existing.error_message,
                "started_at": now if mark_started and not existing.started_at else existing.started_at,
                "completed_at": now if mark_completed else existing.completed_at,
                "updated_at": now,
            }
        )
        self.tasks[task_id] = updated
        return updated

    async def log_step(
        self, conn, task_id: UUID, user_id: UUID, agent_name: str, step_status, message: str, metadata=None
    ) -> None:
        self.logs.append(
            AgentExecutionLogResponse(
                id=str(uuid4()),
                task_id=str(task_id),
                agent_name=agent_name,
                step_status=step_status,
                message=message,
                metadata=metadata or {},
                created_at=datetime.now(timezone.utc),
            )
        )

    async def save_checkpoint(
        self, conn, task_id: UUID, user_id: UUID, node_name: str, state_snapshot: dict
    ) -> None:
        self.checkpoints.append((node_name, state_snapshot))

    async def create_notification(
        self, conn, user_id: UUID, task_id: UUID | None, title: str, message: str
    ) -> NotificationResponse:
        n = NotificationResponse(
            id=str(uuid4()),
            task_id=str(task_id) if task_id else None,
            title=title,
            message=message,
            is_read=False,
            created_at=datetime.now(timezone.utc),
        )
        self.notifications.append(n)
        return n

    async def list_tasks(self, conn, user_id: UUID, limit: int = 15):
        return [t for t in self.tasks.values() if t.user_id == str(user_id)][:limit]

    async def get_task(self, conn, user_id: UUID, task_id: UUID):
        t = self.tasks.get(task_id)
        return t if t and t.user_id == str(user_id) else None

    async def list_logs_for_task(self, conn, user_id: UUID, task_id: UUID):
        return [l for l in self.logs if l.task_id == str(task_id)]

    async def list_recent_logs(self, conn, user_id: UUID, limit: int = 50):
        return self.logs[:limit]

    async def list_active_automation_user_ids(self, conn):
        return [UUID(USER_A_ID)]

    async def get_dashboard_summary(self, conn, user_id: UUID, timezone: str, daily_max_jobs: int, min_match_score: float):
        return DashboardSummaryResponse(
            automation_enabled=True,
            timezone=timezone,
            daily_max_jobs=daily_max_jobs,
            min_match_score=min_match_score,
            has_career_profile=True,
            discovered_jobs_count=0,
            recommended_jobs_count=0,
            pending_approvals_count=0,
            submitted_count=0,
            unverified_count=0,
            unread_notifications_count=len(self.notifications),
            latest_task=None,
            notifications=self.notifications,
        )


class FakeProfileRepo:
    def __init__(self, automation_enabled: bool = True) -> None:
        now = datetime.now(timezone.utc)
        self.profile = ProfileResponse(
            id=USER_A_ID,
            email="a@example.com",
            full_name="Tushar",
            headline="React Developer",
            target_roles=["React Developer", "Frontend Developer"],
            target_locations=["India", "Remote"],
            years_of_experience=1.0,
            automation_enabled=automation_enabled,
            created_at=now,
            updated_at=now,
        )

    async def get_by_user_id(self, conn, user_id: UUID):
        return self.profile

    async def get_or_create_profile(self, conn, user_id: UUID, email: str, full_name=None):
        return self.profile

    async def update_profile(self, conn, user_id: UUID, payload):
        data = payload.model_dump(exclude_unset=True)
        self.profile = self.profile.model_copy(update=data)
        return self.profile


class FakeResumeRepo:
    def __init__(self, profile: CareerProfileResponse | None) -> None:
        self.profile = profile

    async def get_career_profile(self, conn, user_id: UUID):
        return self.profile


class FakeJobRepo:
    def __init__(self) -> None:
        self.jobs: dict[UUID, NormalizedJobRecord] = {}
        self.details: dict[UUID, JobDetailResponse] = {}

    async def upsert_job(self, conn, job: NormalizedJobRecord) -> UUID:
        jid = uuid4()
        self.jobs[jid] = job
        return jid

    async def upsert_job_match(self, conn, user_id: UUID, job_id: UUID, search_run_id, breakdown) -> UUID:
        job = self.jobs[job_id]
        self.details[job_id] = JobDetailResponse(
            match_id=str(uuid4()),
            job_id=str(job_id),
            source_name=job.source_name,
            title=job.title,
            company=job.company,
            description=job.description,
            location=job.location,
            is_remote=job.is_remote,
            salary_text=None,
            employment_type="Full-time",
            application_url=job.application_url,
            published_at=None,
            required_skills=job.required_skills,
            min_experience=job.min_experience,
            max_experience=job.max_experience,
            skills_score=breakdown.skills_score,
            experience_score=breakdown.experience_score,
            role_score=breakdown.role_score,
            education_score=breakdown.education_score,
            location_score=breakdown.location_score,
            total_score=breakdown.total_score,
            weights_used=breakdown.weights_used,
            matched_skills=breakdown.matched_skills,
            missing_skills=breakdown.missing_skills,
            unknown_factors=breakdown.unknown_factors,
            match_explanation=breakdown.match_explanation,
            is_recommended=breakdown.is_recommended,
            status="new",
            created_at=datetime.now(timezone.utc),
        )
        return uuid4()

    async def get_match_detail(self, conn, user_id: UUID, job_id: UUID):
        return self.details.get(job_id)


class FakeStudioRepo:
    def __init__(self) -> None:
        self.resumes: dict[UUID, TailoredResumeResponse] = {}
        self.letters: dict[UUID, CoverLetterResponse] = {}

    async def upsert_tailored_resume(self, conn, user_id: UUID, job_id: UUID, **kwargs) -> TailoredResumeResponse:
        now = datetime.now(timezone.utc)
        item = TailoredResumeResponse(
            id=str(uuid4()),
            user_id=str(user_id),
            job_id=str(job_id),
            career_profile_id=str(kwargs["career_profile_id"]),
            headline=kwargs["headline"],
            tailored_summary=kwargs["tailored_summary"],
            highlighted_skills=kwargs["highlighted_skills"],
            tailored_experience=kwargs["tailored_experience"],
            tailored_projects=kwargs["tailored_projects"],
            ats_keywords_matched=kwargs["ats_keywords_matched"],
            generation_method=kwargs["generation_method"],
            is_user_approved=kwargs["is_user_approved"],
            created_at=now,
            updated_at=now,
        )
        self.resumes[job_id] = item
        return item

    async def upsert_cover_letter(self, conn, user_id: UUID, job_id: UUID, **kwargs) -> CoverLetterResponse:
        now = datetime.now(timezone.utc)
        item = CoverLetterResponse(
            id=str(uuid4()),
            user_id=str(user_id),
            job_id=str(job_id),
            tailored_resume_id=str(kwargs["tailored_resume_id"]),
            subject_line=kwargs["subject_line"],
            content=kwargs["content"],
            generation_method=kwargs["generation_method"],
            is_user_approved=kwargs["is_user_approved"],
            created_at=now,
            updated_at=now,
        )
        self.letters[job_id] = item
        return item

    async def get_tailored_resume(self, conn, user_id: UUID, job_id: UUID):
        return self.resumes.get(job_id)

    async def get_cover_letter(self, conn, user_id: UUID, job_id: UUID):
        return self.letters.get(job_id)


class FakeAppRepo:
    def __init__(self) -> None:
        self.staged: list[ApplicationItem] = []

    async def prepare_application(self, conn, user_id: UUID, job_id: UUID, **kwargs) -> ApplicationItem:
        now = datetime.now(timezone.utc)
        item = ApplicationItem(
            id=str(uuid4()),
            user_id=str(user_id),
            job_id=str(job_id),
            job_title="React Developer",
            company="Tech India",
            location="Remote",
            application_url=kwargs["application_url"],
            tailored_resume_id=str(kwargs["tailored_resume_id"]),
            cover_letter_id=str(kwargs["cover_letter_id"]),
            status="pending_approval",
            approval_status="pending",
            approved_at=None,
            decision_note=None,
            prepared_payload=kwargs["prepared_payload"],
            submission_notes=kwargs["submission_notes"],
            applied_at=None,
            follow_up_date=None,
            created_at=now,
            updated_at=now,
        )
        self.staged.append(item)
        return item


class MockReactAdapter(BaseJobSourceAdapter):
    source_name = "remotive"

    async def fetch_jobs(self, roles, locations, settings) -> SourceFetchResult:
        url = "https://example.com/jobs/react-1"
        job = NormalizedJobRecord(
            source_name="remotive",
            external_id="r1",
            dedupe_key=build_dedupe_key("React Developer", "Tech India", url),
            title="React Developer",
            company="Tech India",
            description="React, TypeScript, Next.js remote role. 1+ years experience. MCA/B.Tech.",
            required_skills=["React", "TypeScript", "Next.js"],
            min_experience=1.0,
            location="Worldwide",
            is_remote=True,
            application_url=url,
        )
        return SourceFetchResult(
            source_name="remotive",
            status="ok",
            fetched_count=1,
            jobs=[job],
        )


def get_test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL=TEST_SUPABASE_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        AUTOMATION_CRON_SECRET="cron-secret-test-value",
        REDIS_URL="",
        GEMINI_API_KEY="",
        GROQ_API_KEY="",
    )


def make_token(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": "authenticated",
        "aud": "authenticated",
        "iss": f"{TEST_SUPABASE_URL}/auth/v1",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=30)).timestamp()),
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


def test_agent_endpoints_require_auth_and_cron_secret() -> None:
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()
    try:
        client = TestClient(app)
        assert client.post("/api/v1/agents/run").status_code == 401
        assert client.get("/api/v1/agents/tasks").status_code == 401
        assert client.get("/api/v1/dashboard/summary").status_code == 401
        assert client.get("/api/v1/automation/status").status_code == 401
        assert client.post("/api/v1/automation/daily-run").status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_langgraph_6_agent_pipeline_executes_and_never_auto_submits(monkeypatch) -> None:
    monkeypatch.setattr(jsa_module, "get_pipeline_adapters", lambda: [MockReactAdapter()])

    now = datetime.now(timezone.utc)
    career_profile = CareerProfileResponse(
        id=str(uuid4()),
        user_id=USER_A_ID,
        source_resume_id=None,
        full_name="Tushar Gujjanwar",
        headline="React Developer",
        years_of_experience=1.0,
        technologies=["React", "TypeScript", "Next.js"],
        skills=[SkillItem(skill_name="React", category="frontend")],
        education=[EducationItem(institution="Pune University", degree="MCA")],
        is_user_verified=True,
        created_at=now,
        updated_at=now,
    )

    agent_repo = FakeAgentRepo()
    app_repo = FakeAppRepo()

    async def run() -> None:
        task = await agent_repo.create_task(None, UUID(USER_A_ID), "daily_pipeline", {})
        runtime = AgentRuntime(
            conn=None,  # type: ignore[arg-type]
            settings=get_test_settings(),
            user_id=UUID(USER_A_ID),
            task_id=UUID(task.id),
            agent_repo=agent_repo,  # type: ignore[arg-type]
            profile_repo=FakeProfileRepo(automation_enabled=True),  # type: ignore[arg-type]
            resume_repo=FakeResumeRepo(career_profile),  # type: ignore[arg-type]
            job_repo=FakeJobRepo(),  # type: ignore[arg-type]
            studio_repo=FakeStudioRepo(),  # type: ignore[arg-type]
            app_repo=app_repo,  # type: ignore[arg-type]
        )
        final_state = await compiled_daily_pipeline.ainvoke(
            {"user_id": USER_A_ID, "task_id": task.id, "max_jobs": 20, "max_prepare_top": 3},
            config={"configurable": {"runtime": runtime}},
        )

        assert len(final_state["recommended_job_ids"]) == 1
        assert len(app_repo.staged) == 1
        # Must NEVER auto-submit!
        assert app_repo.staged[0].status == "pending_approval"
        assert app_repo.staged[0].approval_status == "pending"

        executed_agents = [cp[0] for cp in agent_repo.checkpoints]
        assert executed_agents == [
            "resume_agent",
            "job_search_agent",
            "matching_agent",
            "resume_studio_agent",
            "application_agent",
        ]
        saved_task = agent_repo.tasks[UUID(task.id)]
        assert saved_task.status == "completed"
        assert len(agent_repo.notifications) == 1

    asyncio.run(run())


def test_langgraph_pipeline_respects_paused_automation() -> None:
    agent_repo = FakeAgentRepo()
    app_repo = FakeAppRepo()

    async def run() -> None:
        task = await agent_repo.create_task(None, UUID(USER_A_ID), "daily_pipeline", {})
        runtime = AgentRuntime(
            conn=None,  # type: ignore[arg-type]
            settings=get_test_settings(),
            user_id=UUID(USER_A_ID),
            task_id=UUID(task.id),
            agent_repo=agent_repo,  # type: ignore[arg-type]
            profile_repo=FakeProfileRepo(automation_enabled=False),  # type: ignore[arg-type]
            resume_repo=FakeResumeRepo(None),  # type: ignore[arg-type]
            job_repo=FakeJobRepo(),  # type: ignore[arg-type]
            studio_repo=FakeStudioRepo(),  # type: ignore[arg-type]
            app_repo=app_repo,  # type: ignore[arg-type]
        )
        await compiled_daily_pipeline.ainvoke(
            {"user_id": USER_A_ID, "task_id": task.id, "force_when_paused": False},
            config={"configurable": {"runtime": runtime}},
        )

        saved_task = agent_repo.tasks[UUID(task.id)]
        assert saved_task.status == "paused"
        assert len(app_repo.staged) == 0
        assert agent_repo.checkpoints == []

    asyncio.run(run())


def test_nonblocking_agent_run_and_pause_resume_endpoints(monkeypatch) -> None:
    fake_agent_repo = FakeAgentRepo()
    fake_profile_repo = FakeProfileRepo(automation_enabled=True)
    dispatched: list[str] = []

    async def fake_enqueue(**kwargs) -> str:
        dispatched.append(str(kwargs["task_id"]))
        return "background_tasks"

    monkeypatch.setattr(agents_endpoint, "agent_repo", fake_agent_repo)
    monkeypatch.setattr(agents_endpoint, "enqueue_daily_pipeline", fake_enqueue)
    monkeypatch.setattr(auto_endpoint, "profile_repo", fake_profile_repo)
    monkeypatch.setattr(auto_endpoint, "agent_repo", fake_agent_repo)
    monkeypatch.setattr(auto_endpoint, "enqueue_daily_pipeline", fake_enqueue)
    monkeypatch.setattr(dash_endpoint, "agent_repo", fake_agent_repo)

    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()
    app.state.db_pool = object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        client = TestClient(app)

        run_res = client.post(
            "/api/v1/agents/run",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert run_res.status_code == 202
        task_id = run_res.json()["id"]
        assert task_id in dispatched

        pause_res = client.post(
            "/api/v1/automation/pause",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert pause_res.status_code == 200
        assert pause_res.json()["automation_enabled"] is False

        resume_res = client.post(
            "/api/v1/automation/resume",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert resume_res.status_code == 200
        assert resume_res.json()["automation_enabled"] is True

        cron_res = client.post(
            "/api/v1/automation/daily-run",
            headers={"X-Automation-Secret": "cron-secret-test-value"},
        )
        assert cron_res.status_code == 202
        assert cron_res.json()["queued_count"] == 1
    finally:
        app.dependency_overrides.clear()
        app.state.db_pool = None