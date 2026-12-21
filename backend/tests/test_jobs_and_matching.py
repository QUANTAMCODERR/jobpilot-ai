from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
import jwt
from fastapi.testclient import TestClient

from app.api.v1.endpoints import jobs as jobs_endpoint
from app.api.v1.endpoints import matches as matches_endpoint
from app.core.config import Settings, get_settings
from app.database.pool import get_db_connection
from app.integrations.job_sources.base import (
    BaseJobSourceAdapter,
    NormalizedJobRecord,
    SourceFetchResult,
)
from app.integrations.job_sources.normalizer import build_dedupe_key
from app.main import app
from app.schemas.jobs import (
    EditableMatchStatus,
    JobDetailResponse,
    JobMatchItem,
    SearchRunResponse,
)
from app.schemas.resume import CareerProfileResponse, EducationItem, SkillItem
from app.services.matching_service import MatchScoreBreakdown, calculate_job_match

TEST_JWT_SECRET = "test-only-jwt-secret-minimum-32-bytes-long!"
TEST_SUPABASE_URL = "https://example.supabase.co"
USER_A_ID = "11111111-1111-1111-1111-111111111111"
USER_B_ID = "22222222-2222-2222-2222-222222222222"


class FakeProfileRepo:
    async def get_by_user_id(self, conn, user_id: UUID):
        return None


class FakeResumeRepo:
    def __init__(self, profiles: dict[UUID, CareerProfileResponse]) -> None:
        self.profiles = profiles

    async def get_career_profile(self, conn, user_id: UUID):
        return self.profiles.get(user_id)


class FakeJobRepo:
    def __init__(self) -> None:
        self.jobs: dict[UUID, NormalizedJobRecord] = {}
        self.dedupe_to_id: dict[str, UUID] = {}
        self.matches: dict[tuple[UUID, UUID], JobDetailResponse] = {}
        self.runs: dict[UUID, SearchRunResponse] = {}

    async def create_search_run(
        self,
        conn,
        user_id: UUID,
        trigger_type: str,
        target_roles: list[str],
        target_locations: list[str],
        sources_queried: list[str],
    ) -> UUID:
        run_id = uuid4()
        self.runs[run_id] = SearchRunResponse(
            id=str(run_id),
            trigger_type=trigger_type,
            status="running",
            target_roles=target_roles,
            target_locations=target_locations,
            sources_queried=sources_queried,
            source_results={},
            total_fetched=0,
            unique_processed=0,
            recommended_count=0,
            started_at=datetime.now(timezone.utc),
            completed_at=None,
        )
        return run_id

    async def complete_search_run(
        self,
        conn,
        run_id: UUID,
        user_id: UUID,
        status: str,
        source_results: dict,
        total_fetched: int,
        unique_processed: int,
        recommended_count: int,
        error_message: str | None = None,
    ) -> SearchRunResponse:
        existing = self.runs[run_id]
        updated = existing.model_copy(
            update={
                "status": status,
                "source_results": source_results,
                "total_fetched": total_fetched,
                "unique_processed": unique_processed,
                "recommended_count": recommended_count,
                "completed_at": datetime.now(timezone.utc),
            }
        )
        self.runs[run_id] = updated
        return updated

    async def upsert_job(self, conn, job: NormalizedJobRecord) -> UUID:
        if job.dedupe_key in self.dedupe_to_id:
            job_id = self.dedupe_to_id[job.dedupe_key]
        else:
            job_id = uuid4()
            self.dedupe_to_id[job.dedupe_key] = job_id
        self.jobs[job_id] = job
        return job_id

    async def upsert_job_match(
        self,
        conn,
        user_id: UUID,
        job_id: UUID,
        search_run_id: UUID | None,
        breakdown: MatchScoreBreakdown,
    ) -> UUID:
        job = self.jobs[job_id]
        existing = self.matches.get((user_id, job_id))
        match_id = existing.match_id if existing else str(uuid4())
        detail = JobDetailResponse(
            match_id=match_id,
            job_id=str(job_id),
            source_name=job.source_name,
            title=job.title,
            company=job.company,
            description=job.description,
            location=job.location,
            is_remote=job.is_remote,
            salary_text=job.salary_text,
            employment_type=job.employment_type,
            application_url=job.application_url,
            published_at=job.published_at,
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
            status=existing.status if existing else "new",
            created_at=datetime.now(timezone.utc),
        )
        self.matches[(user_id, job_id)] = detail
        return UUID(match_id)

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
        for (uid, _), detail in self.matches.items():
            if uid != user_id:
                continue
            if recommended_only and (not detail.is_recommended or detail.status == "dismissed"):
                continue
            if status_filter and detail.status != status_filter:
                continue
            if search_query and search_query.lower() not in detail.title.lower():
                continue
            items.append(JobMatchItem(**detail.model_dump(exclude={"description"})))
        items.sort(key=lambda x: x.total_score, reverse=True)
        return items[:limit]

    async def get_match_detail(
        self, conn, user_id: UUID, job_id: UUID
    ) -> JobDetailResponse | None:
        return self.matches.get((user_id, job_id))

    async def update_match_status(
        self,
        conn,
        user_id: UUID,
        job_id: UUID,
        status: EditableMatchStatus,
    ) -> JobMatchItem | None:
        existing = self.matches.get((user_id, job_id))
        if existing is None:
            return None
        updated = existing.model_copy(update={"status": status})
        self.matches[(user_id, job_id)] = updated
        return JobMatchItem(**updated.model_dump(exclude={"description"}))

    async def list_recent_runs(self, conn, user_id: UUID, limit: int = 10):
        return list(self.runs.values())[:limit]


class FailingAdapter(BaseJobSourceAdapter):
    source_name = "failing_source"

    async def fetch_jobs(self, roles, locations, settings) -> SourceFetchResult:
        raise RuntimeError("Simulated source timeout")


class ManyJobsAdapter(BaseJobSourceAdapter):
    source_name = "remotive"

    async def fetch_jobs(self, roles, locations, settings) -> SourceFetchResult:
        jobs: list[NormalizedJobRecord] = []
        for idx in range(25):
            url = f"https://example.com/jobs/{idx}"
            jobs.append(
                NormalizedJobRecord(
                    source_name="remotive",
                    external_id=str(idx),
                    dedupe_key=build_dedupe_key("React Developer", f"Corp {idx}", url),
                    title="React Developer",
                    company=f"Corp {idx}",
                    description="React, TypeScript, Next.js remote role. 1+ years experience. MCA/B.Tech.",
                    required_skills=["React", "TypeScript", "Next.js"],
                    min_experience=1.0,
                    location="Worldwide",
                    is_remote=True,
                    application_url=url,
                )
            )
        # Add 2 duplicates with same dedupe_key
        jobs.append(jobs[0].model_copy())
        jobs.append(jobs[1].model_copy())
        return SourceFetchResult(
            source_name="remotive",
            status="ok",
            fetched_count=len(jobs),
            jobs=jobs,
        )


def get_test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL=TEST_SUPABASE_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        DAILY_MAX_JOBS=20,
        MIN_MATCH_SCORE=70.0,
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


def test_jobs_and_matches_require_auth() -> None:
    client = TestClient(app)
    assert client.post("/api/v1/jobs/discover").status_code == 401
    assert client.get("/api/v1/jobs").status_code == 401
    assert client.get("/api/v1/matches").status_code == 401


def test_weighted_matching_treats_missing_info_as_unknown() -> None:
    job = NormalizedJobRecord(
        source_name="manual",
        dedupe_key="abc123",
        title="React Developer",
        company="Acme",
        description="React and TypeScript developer role.",
        required_skills=["React", "TypeScript"],
        min_experience=None,
        location="Remote",
        is_remote=True,
        application_url="https://example.com/react",
    )
    now = datetime.now(timezone.utc)
    profile = CareerProfileResponse(
        id=str(uuid4()),
        user_id=USER_A_ID,
        source_resume_id=None,
        full_name="Tushar",
        years_of_experience=None,
        technologies=["React", "TypeScript"],
        skills=[SkillItem(skill_name="React", category="frontend")],
        education=[],
        is_user_verified=True,
        created_at=now,
        updated_at=now,
    )

    breakdown = calculate_job_match(
        job=job,
        career_profile=profile,
        candidate_yoe_fallback=None,
        candidate_headline_fallback="React Developer",
        target_roles=["React Developer"],
        target_locations=["India", "Remote"],
    )

    assert breakdown.skills_score == 100.0
    assert breakdown.experience_score == 50.0
    assert breakdown.education_score == 50.0
    assert "candidate_and_job_experience_unknown" in breakdown.unknown_factors
    assert "education_unspecified" in breakdown.unknown_factors
    # 0.35*100 + 0.25*50 + 0.20*100 + 0.10*50 + 0.10*100 = 82.5
    assert breakdown.total_score == 82.5
    assert breakdown.is_recommended is True


def test_discover_isolates_source_failures_deduplicates_and_caps_at_20(monkeypatch) -> None:
    now = datetime.now(timezone.utc)
    profile_a = CareerProfileResponse(
        id=str(uuid4()),
        user_id=USER_A_ID,
        source_resume_id=None,
        full_name="Tushar",
        headline="React Developer",
        years_of_experience=1.0,
        technologies=["React", "TypeScript", "Next.js"],
        education=[EducationItem(institution="Pune University", degree="MCA")],
        is_user_verified=True,
        created_at=now,
        updated_at=now,
    )
    fake_job_repo = FakeJobRepo()
    fake_resume_repo = FakeResumeRepo({UUID(USER_A_ID): profile_a})

    monkeypatch.setattr(jobs_endpoint, "job_repo", fake_job_repo)
    monkeypatch.setattr(jobs_endpoint, "profile_repo", FakeProfileRepo())
    monkeypatch.setattr(jobs_endpoint, "resume_repo", fake_resume_repo)
    monkeypatch.setattr(matches_endpoint, "job_repo", fake_job_repo)
    monkeypatch.setattr(
        jobs_endpoint,
        "get_active_adapters",
        lambda: [FailingAdapter(), ManyJobsAdapter()],
    )
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        client = TestClient(app)

        res = client.post(
            "/api/v1/jobs/discover",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["search_run"]["status"] == "partial"
        assert body["search_run"]["unique_processed"] == 20
        assert body["search_run"]["recommended_count"] == 20
        assert len(body["matches"]) == 20
    finally:
        app.dependency_overrides.clear()


def test_manual_job_import_and_ownership_isolation(monkeypatch) -> None:
    fake_job_repo = FakeJobRepo()
    monkeypatch.setattr(jobs_endpoint, "job_repo", fake_job_repo)
    monkeypatch.setattr(jobs_endpoint, "profile_repo", FakeProfileRepo())
    monkeypatch.setattr(jobs_endpoint, "resume_repo", FakeResumeRepo({}))
    monkeypatch.setattr(matches_endpoint, "job_repo", fake_job_repo)
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        token_b = make_token(USER_B_ID, "b@example.com")
        client = TestClient(app)

        create_res = client.post(
            "/api/v1/jobs/manual",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "title": "MERN Stack Developer",
                "company": "Startup India",
                "description": "Looking for React, Node.js, MongoDB, Express developer in Pune.",
                "application_url": "https://example.com/apply/mern",
                "location": "Pune, India",
                "is_remote": False,
            },
        )
        assert create_res.status_code == 201
        job_id = create_res.json()["job_id"]

        # User B cannot view or update User A's job match
        assert (
            client.get(
                f"/api/v1/jobs/{job_id}",
                headers={"Authorization": f"Bearer {token_b}"},
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/v1/matches/{job_id}/status",
                headers={"Authorization": f"Bearer {token_b}"},
                json={"status": "saved"},
            ).status_code
            == 404
        )

        # User A can save match
        patch_res = client.patch(
            f"/api/v1/matches/{job_id}/status",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"status": "saved"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["status"] == "saved"
    finally:
        app.dependency_overrides.clear()