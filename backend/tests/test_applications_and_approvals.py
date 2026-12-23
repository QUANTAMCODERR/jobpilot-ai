import asyncio
from datetime import date, datetime, timedelta, timezone
from uuid import UUID, uuid4
import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.v1.endpoints import applications as apps_endpoint
from app.api.v1.endpoints import approvals as approvals_endpoint
from app.core.config import Settings, get_settings
from app.database.pool import get_db_connection
from app.main import app
from app.repositories.application_repository import ApplicationRepository
from app.schemas.applications import (
    ApplicationEventItem,
    ApplicationItem,
    ApplicationStatsResponse,
    ApprovalDecision,
    SubmissionOutcome,
    TrackerDashboardResponse,
    TrackerUpdateRequest,
)
from app.schemas.jobs import JobDetailResponse, JobMatchItem

TEST_JWT_SECRET = "test-only-jwt-secret-minimum-32-bytes-long!"
TEST_SUPABASE_URL = "https://example.supabase.co"
USER_A_ID = "11111111-1111-1111-1111-111111111111"
USER_B_ID = "22222222-2222-2222-2222-222222222222"


class FakeJobRepo:
    def __init__(self, jobs: dict[tuple[UUID, UUID], JobDetailResponse]) -> None:
        self.jobs = jobs

    async def get_match_detail(
        self, conn, user_id: UUID, job_id: UUID
    ) -> JobDetailResponse | None:
        return self.jobs.get((user_id, job_id))

    async def list_matches(
        self,
        conn,
        user_id: UUID,
        recommended_only: bool = False,
        status_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 50,
    ) -> list[JobMatchItem]:
        items: list[JobMatchItem] = []
        for (uid, _), detail in self.jobs.items():
            if uid != user_id:
                continue
            if recommended_only and not detail.is_recommended:
                continue
            items.append(JobMatchItem(**detail.model_dump(exclude={"description"})))
        return items[:limit]


class FakeResumeRepo:
    async def get_career_profile(self, conn, user_id: UUID):
        return None


class FakeStudioRepo:
    async def get_tailored_resume(self, conn, user_id: UUID, job_id: UUID):
        return None

    async def get_cover_letter(self, conn, user_id: UUID, job_id: UUID):
        return None


class FakeApplicationRepo:
    def __init__(self) -> None:
        self.apps: dict[UUID, ApplicationItem] = {}
        self.by_user_job: dict[tuple[UUID, UUID], UUID] = {}
        self.events: dict[UUID, list[ApplicationEventItem]] = {}

    def _add_event(self, app_id: UUID, event_type: str, details: dict) -> None:
        self.events.setdefault(app_id, []).insert(
            0,
            ApplicationEventItem(
                id=str(uuid4()),
                event_type=event_type,
                details=details,
                created_at=datetime.now(timezone.utc),
            ),
        )

    async def get_by_id(
        self, conn, user_id: UUID, application_id: UUID
    ) -> ApplicationItem | None:
        item = self.apps.get(application_id)
        if item and item.user_id == str(user_id):
            return item
        return None

    async def prepare_application(
        self,
        conn,
        user_id: UUID,
        job_id: UUID,
        tailored_resume_id: UUID | None,
        cover_letter_id: UUID | None,
        application_url: str,
        prepared_payload: dict,
        submission_notes: str | None,
    ) -> ApplicationItem:
        existing_id = self.by_user_job.get((user_id, job_id))
        if existing_id:
            existing = self.apps[existing_id]
            if existing.status in ("submitted", "interview"):
                raise HTTPException(
                    status_code=409,
                    detail="An application for this job has already been submitted.",
                )
            app_id = existing_id
        else:
            app_id = uuid4()
            self.by_user_job[(user_id, job_id)] = app_id

        now = datetime.now(timezone.utc)
        item = ApplicationItem(
            id=str(app_id),
            user_id=str(user_id),
            job_id=str(job_id),
            job_title="React Developer",
            company="Tech India",
            location="Remote",
            application_url=application_url,
            tailored_resume_id=str(tailored_resume_id) if tailored_resume_id else None,
            cover_letter_id=str(cover_letter_id) if cover_letter_id else None,
            status="pending_approval",
            approval_status="pending",
            approved_at=None,
            decision_note=None,
            prepared_payload=prepared_payload,
            submission_notes=submission_notes,
            applied_at=None,
            follow_up_date=None,
            created_at=now,
            updated_at=now,
        )
        self.apps[app_id] = item
        self._add_event(app_id, "prepared", {})
        return item

    async def list_pending_approvals(
        self, conn, user_id: UUID
    ) -> list[ApplicationItem]:
        return [
            item
            for item in self.apps.values()
            if item.user_id == str(user_id)
            and item.status in ("pending_approval", "approved")
        ]

    async def decide_approval(
        self,
        conn,
        user_id: UUID,
        application_id: UUID,
        decision: ApprovalDecision,
        note: str | None,
    ) -> ApplicationItem:
        item = await self.get_by_id(conn, user_id, application_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Application not found.")
        if item.status in ("submitted", "interview"):
            raise HTTPException(status_code=409, detail="Already submitted.")

        now = datetime.now(timezone.utc)
        updated = item.model_copy(
            update={
                "status": "approved" if decision == "approved" else "rejected",
                "approval_status": decision,
                "approved_at": now if decision == "approved" else None,
                "decision_note": note,
                "updated_at": now,
            }
        )
        self.apps[application_id] = updated
        self._add_event(application_id, decision, {"note": note} if note else {})
        return updated

    async def submit_approved_application(
        self,
        conn,
        user_id: UUID,
        application_id: UUID,
        submission_outcome: SubmissionOutcome,
        notes: str | None,
    ) -> ApplicationItem:
        item = await self.get_by_id(conn, user_id, application_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Application not found.")
        if item.status in ("submitted", "interview"):
            raise HTTPException(status_code=409, detail="Duplicate submission blocked.")
        if item.approval_status != "approved" or item.approved_at is None:
            raise HTTPException(
                status_code=403,
                detail="Explicit user approval is required before submitting.",
            )

        now = datetime.now(timezone.utc)
        final_status = "submitted" if submission_outcome == "submitted" else "unverified"
        updated = item.model_copy(
            update={
                "status": final_status,
                "applied_at": now if final_status == "submitted" else None,
                "submission_notes": notes or item.submission_notes,
                "updated_at": now,
            }
        )
        self.apps[application_id] = updated
        self._add_event(
            application_id,
            "submitted" if final_status == "submitted" else "marked_unverified",
            {},
        )
        return updated

    async def list_tracker(
        self, conn, user_id: UUID, status_filter: str | None = None
    ) -> TrackerDashboardResponse:
        all_items = [i for i in self.apps.values() if i.user_id == str(user_id)]
        stats = ApplicationStatsResponse(
            total=len(all_items),
            pending_approval=sum(1 for i in all_items if i.status == "pending_approval"),
            approved=sum(1 for i in all_items if i.status == "approved"),
            submitted=sum(1 for i in all_items if i.status == "submitted"),
            unverified=sum(1 for i in all_items if i.status == "unverified"),
            interview=sum(1 for i in all_items if i.status == "interview"),
            rejected=sum(1 for i in all_items if i.status == "rejected"),
        )
        filtered = (
            [i for i in all_items if i.status == status_filter]
            if status_filter
            else all_items
        )
        return TrackerDashboardResponse(stats=stats, applications=filtered)

    async def update_tracker_item(
        self,
        conn,
        user_id: UUID,
        application_id: UUID,
        payload: TrackerUpdateRequest,
    ) -> ApplicationItem:
        item = await self.get_by_id(conn, user_id, application_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Application not found.")
        if payload.status in ("submitted", "interview") and item.approval_status != "approved":
            raise HTTPException(
                status_code=403,
                detail="Cannot mark unapproved application as submitted or interview.",
            )
        updated = item.model_copy(
            update={
                "status": payload.status,
                "follow_up_date": payload.follow_up_date or item.follow_up_date,
                "submission_notes": payload.submission_notes or item.submission_notes,
            }
        )
        self.apps[application_id] = updated
        self._add_event(application_id, "status_updated", {"status": payload.status})
        return updated

    async def list_events(
        self, conn, user_id: UUID, application_id: UUID
    ) -> list[ApplicationEventItem]:
        return self.events.get(application_id, [])


def get_test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL=TEST_SUPABASE_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        ENABLE_PLAYWRIGHT_PREP=False,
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


def make_job(job_id: UUID) -> JobDetailResponse:
    now = datetime.now(timezone.utc)
    return JobDetailResponse(
        match_id=str(uuid4()),
        job_id=str(job_id),
        source_name="manual",
        title="React Developer",
        company="Tech India",
        description="React and TypeScript role.",
        location="Remote",
        is_remote=True,
        salary_text=None,
        employment_type="Full-time",
        application_url="https://example.com/apply",
        published_at=now,
        required_skills=["React", "TypeScript"],
        min_experience=1.0,
        max_experience=3.0,
        skills_score=100.0,
        experience_score=100.0,
        role_score=100.0,
        education_score=100.0,
        location_score=100.0,
        total_score=100.0,
        weights_used={"skills": 0.35, "experience": 0.25, "role": 0.2, "education": 0.1, "location": 0.1},
        matched_skills=["React", "TypeScript"],
        missing_skills=[],
        unknown_factors=[],
        match_explanation="Strong match",
        is_recommended=True,
        status="saved",
        created_at=now,
    )


def test_real_repository_enforces_approval_and_duplicate_guardrail() -> None:
    repo = ApplicationRepository()
    user_uuid = UUID(USER_A_ID)
    app_uuid = uuid4()

    class MockConn:
        def __init__(self, row: dict) -> None:
            self._row = row

        async def fetchrow(self, query: str, *args):
            return self._row

    unapproved_conn = MockConn(
        {
            "id": app_uuid,
            "job_id": uuid4(),
            "status": "pending_approval",
            "approval_status": "pending",
            "approved_by_user_id": None,
            "approved_at": None,
        }
    )
    with pytest.raises(HTTPException) as exc_403:
        asyncio.run(
            repo.submit_approved_application(
                unapproved_conn, user_uuid, app_uuid, "submitted", None  # type: ignore[arg-type]
            )
        )
    assert exc_403.value.status_code == 403

    duplicate_conn = MockConn(
        {
            "id": app_uuid,
            "job_id": uuid4(),
            "status": "submitted",
            "approval_status": "approved",
            "approved_by_user_id": user_uuid,
            "approved_at": datetime.now(timezone.utc),
        }
    )
    with pytest.raises(HTTPException) as exc_409:
        asyncio.run(
            repo.submit_approved_application(
                duplicate_conn, user_uuid, app_uuid, "submitted", None  # type: ignore[arg-type]
            )
        )
    assert exc_409.value.status_code == 409


def test_applications_and_approvals_require_auth() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/applications").status_code == 401
    assert client.get("/api/v1/approvals").status_code == 401
    assert client.post("/api/v1/applications/prepare", json={"job_id": str(uuid4())}).status_code == 401
    assert client.post("/api/v1/applications/prepare-batch").status_code == 401


def test_full_approval_workflow_uncertain_status_and_ownership(monkeypatch) -> None:
    job1_id = uuid4()
    job2_id = uuid4()
    fake_job_repo = FakeJobRepo(
        {
            (UUID(USER_A_ID), job1_id): make_job(job1_id),
            (UUID(USER_A_ID), job2_id): make_job(job2_id),
        }
    )
    fake_app_repo = FakeApplicationRepo()

    monkeypatch.setattr(apps_endpoint, "app_repo", fake_app_repo)
    monkeypatch.setattr(apps_endpoint, "job_repo", fake_job_repo)
    monkeypatch.setattr(apps_endpoint, "resume_repo", FakeResumeRepo())
    monkeypatch.setattr(apps_endpoint, "studio_repo", FakeStudioRepo())
    monkeypatch.setattr(approvals_endpoint, "app_repo", fake_app_repo)
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        token_b = make_token(USER_B_ID, "b@example.com")
        client = TestClient(app)

        prep1 = client.post(
            "/api/v1/applications/prepare",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"job_id": str(job1_id)},
        )
        assert prep1.status_code == 201
        app1_id = prep1.json()["id"]
        assert prep1.json()["status"] == "pending_approval"

        assert (
            client.post(
                f"/api/v1/applications/{app1_id}/submit",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"submission_outcome": "submitted"},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/applications/{app1_id}",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"status": "submitted"},
            ).status_code
            == 403
        )

        assert (
            client.post(
                f"/api/v1/approvals/{app1_id}/decide",
                headers={"Authorization": f"Bearer {token_b}"},
                json={"decision": "approved"},
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/applications/{app1_id}/events",
                headers={"Authorization": f"Bearer {token_b}"},
            ).status_code
            == 404
        )

        approve1 = client.post(
            f"/api/v1/approvals/{app1_id}/decide",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"decision": "approved", "note": "Looks accurate"},
        )
        assert approve1.status_code == 200
        assert approve1.json()["status"] == "approved"

        submit1 = client.post(
            f"/api/v1/applications/{app1_id}/submit",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"submission_outcome": "submitted"},
        )
        assert submit1.status_code == 200
        assert submit1.json()["status"] == "submitted"

        dup_prepare = client.post(
            "/api/v1/applications/prepare",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"job_id": str(job1_id)},
        )
        assert dup_prepare.status_code == 409

        track1 = client.patch(
            f"/api/v1/applications/{app1_id}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "status": "interview",
                "follow_up_date": date(2026, 12, 28).isoformat(),
            },
        )
        assert track1.status_code == 200
        assert track1.json()["status"] == "interview"

        prep2 = client.post(
            "/api/v1/applications/prepare",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"job_id": str(job2_id)},
        )
        app2_id = prep2.json()["id"]
        client.post(
            f"/api/v1/approvals/{app2_id}/decide",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"decision": "approved"},
        )
        submit2 = client.post(
            f"/api/v1/applications/{app2_id}/submit",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"submission_outcome": "uncertain", "notes": "Page timed out after click"},
        )
        assert submit2.status_code == 200
        assert submit2.json()["status"] == "unverified"

        tracker = client.get(
            "/api/v1/applications",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert tracker.status_code == 200
        stats = tracker.json()["stats"]
        assert stats["total"] == 2
        assert stats["interview"] == 1
        assert stats["unverified"] == 1
    finally:
        app.dependency_overrides.clear()


def test_batch_prepare_stages_pending_and_skips_duplicates(monkeypatch) -> None:
    job1_id = uuid4()
    job2_id = uuid4()
    fake_job_repo = FakeJobRepo(
        {
            (UUID(USER_A_ID), job1_id): make_job(job1_id),
            (UUID(USER_A_ID), job2_id): make_job(job2_id),
        }
    )
    fake_app_repo = FakeApplicationRepo()

    monkeypatch.setattr(apps_endpoint, "app_repo", fake_app_repo)
    monkeypatch.setattr(apps_endpoint, "job_repo", fake_job_repo)
    monkeypatch.setattr(apps_endpoint, "resume_repo", FakeResumeRepo())
    monkeypatch.setattr(apps_endpoint, "studio_repo", FakeStudioRepo())
    monkeypatch.setattr(approvals_endpoint, "app_repo", fake_app_repo)
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        client = TestClient(app)

        # Submit job 1 first so batch prepare skips it as a duplicate
        p1 = client.post(
            "/api/v1/applications/prepare",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"job_id": str(job1_id)},
        )
        app1_id = p1.json()["id"]
        client.post(
            f"/api/v1/approvals/{app1_id}/decide",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"decision": "approved"},
        )
        client.post(
            f"/api/v1/applications/{app1_id}/submit",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"submission_outcome": "submitted"},
        )

        batch_res = client.post(
            "/api/v1/applications/prepare-batch",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"max_prepare": 10},
        )
        assert batch_res.status_code == 200
        body = batch_res.json()
        assert body["prepared_count"] == 1
        assert body["skipped_duplicates"] == 1
        # Batch prepare NEVER auto-approves or auto-submits!
        assert body["applications"][0]["status"] == "pending_approval"
        assert body["applications"][0]["approval_status"] == "pending"
    finally:
        app.dependency_overrides.clear()