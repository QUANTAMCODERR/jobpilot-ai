from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
import jwt
import pymupdf
from fastapi.testclient import TestClient

from app.api.v1.endpoints import studio as studio_endpoint
from app.core.config import Settings, get_settings
from app.database.pool import get_db_connection
from app.main import app
from app.schemas.jobs import JobDetailResponse
from app.schemas.resume import (
    CareerProfileResponse,
    EducationItem,
    ProjectItem,
    SkillItem,
)
from app.schemas.studio import (
    CoverLetterResponse,
    CoverLetterUpdateRequest,
    TailoredResumeResponse,
    TailoredResumeUpdateRequest,
)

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


class FakeResumeRepo:
    def __init__(self, profiles: dict[UUID, CareerProfileResponse]) -> None:
        self.profiles = profiles

    async def get_career_profile(
        self, conn, user_id: UUID
    ) -> CareerProfileResponse | None:
        return self.profiles.get(user_id)


class FakeStudioRepo:
    def __init__(self) -> None:
        self.resumes: dict[tuple[UUID, UUID], TailoredResumeResponse] = {}
        self.letters: dict[tuple[UUID, UUID], CoverLetterResponse] = {}

    async def upsert_tailored_resume(
        self,
        conn,
        user_id: UUID,
        job_id: UUID,
        career_profile_id: UUID | None,
        headline: str | None,
        tailored_summary: str | None,
        highlighted_skills: list[str],
        tailored_experience,
        tailored_projects,
        ats_keywords_matched: list[str],
        generation_method: str,
        is_user_approved: bool,
    ) -> TailoredResumeResponse:
        now = datetime.now(timezone.utc)
        existing = self.resumes.get((user_id, job_id))
        item = TailoredResumeResponse(
            id=existing.id if existing else str(uuid4()),
            user_id=str(user_id),
            job_id=str(job_id),
            career_profile_id=str(career_profile_id) if career_profile_id else None,
            headline=headline,
            tailored_summary=tailored_summary,
            highlighted_skills=highlighted_skills,
            tailored_experience=tailored_experience,
            tailored_projects=tailored_projects,
            ats_keywords_matched=ats_keywords_matched,
            generation_method=generation_method,
            is_user_approved=is_user_approved,
            created_at=existing.created_at if existing else now,
            updated_at=now,
        )
        self.resumes[(user_id, job_id)] = item
        return item

    async def upsert_cover_letter(
        self,
        conn,
        user_id: UUID,
        job_id: UUID,
        tailored_resume_id: UUID | None,
        subject_line: str | None,
        content: str,
        generation_method: str,
        is_user_approved: bool,
    ) -> CoverLetterResponse:
        now = datetime.now(timezone.utc)
        existing = self.letters.get((user_id, job_id))
        item = CoverLetterResponse(
            id=existing.id if existing else str(uuid4()),
            user_id=str(user_id),
            job_id=str(job_id),
            tailored_resume_id=str(tailored_resume_id) if tailored_resume_id else None,
            subject_line=subject_line,
            content=content,
            generation_method=generation_method,
            is_user_approved=is_user_approved,
            created_at=existing.created_at if existing else now,
            updated_at=now,
        )
        self.letters[(user_id, job_id)] = item
        return item

    async def get_tailored_resume(
        self, conn, user_id: UUID, job_id: UUID
    ) -> TailoredResumeResponse | None:
        return self.resumes.get((user_id, job_id))

    async def get_cover_letter(
        self, conn, user_id: UUID, job_id: UUID
    ) -> CoverLetterResponse | None:
        return self.letters.get((user_id, job_id))

    async def update_tailored_resume(
        self,
        conn,
        user_id: UUID,
        job_id: UUID,
        payload: TailoredResumeUpdateRequest,
    ) -> TailoredResumeResponse | None:
        existing = self.resumes.get((user_id, job_id))
        if existing is None:
            return None
        updated = existing.model_copy(
            update={
                "headline": payload.headline,
                "tailored_summary": payload.tailored_summary,
                "highlighted_skills": payload.highlighted_skills,
                "tailored_experience": payload.tailored_experience,
                "tailored_projects": payload.tailored_projects,
                "is_user_approved": payload.is_user_approved,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self.resumes[(user_id, job_id)] = updated
        return updated

    async def update_cover_letter(
        self,
        conn,
        user_id: UUID,
        job_id: UUID,
        payload: CoverLetterUpdateRequest,
    ) -> CoverLetterResponse | None:
        existing = self.letters.get((user_id, job_id))
        if existing is None:
            return None
        updated = existing.model_copy(
            update={
                "subject_line": payload.subject_line,
                "content": payload.content,
                "is_user_approved": payload.is_user_approved,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self.letters[(user_id, job_id)] = updated
        return updated


def get_test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL=TEST_SUPABASE_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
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


def test_studio_requires_auth() -> None:
    client = TestClient(app)
    job_id = str(uuid4())
    assert client.post(f"/api/v1/studio/jobs/{job_id}/generate").status_code == 401
    assert client.get(f"/api/v1/studio/jobs/{job_id}").status_code == 401
    assert client.get(f"/api/v1/studio/jobs/{job_id}/resume/pdf").status_code == 401


def test_studio_generation_factual_guardrail_edit_pdf_and_ownership(monkeypatch) -> None:
    now = datetime.now(timezone.utc)
    job_id = uuid4()

    job_a = JobDetailResponse(
        match_id=str(uuid4()),
        job_id=str(job_id),
        source_name="manual",
        title="React & Next.js Developer",
        company="InnoTech India",
        description="We need React, Next.js, Kubernetes, and Golang experience.",
        location="Pune, India",
        is_remote=False,
        salary_text=None,
        employment_type="Full-time",
        application_url="https://example.com/jobs/innotech",
        published_at=now,
        required_skills=["React", "Next.js", "Kubernetes", "Golang"],
        min_experience=1.0,
        max_experience=3.0,
        skills_score=50.0,
        experience_score=100.0,
        role_score=100.0,
        education_score=100.0,
        location_score=100.0,
        total_score=82.5,
        weights_used={"skills": 0.35, "experience": 0.25, "role": 0.2, "education": 0.1, "location": 0.1},
        matched_skills=["React", "Next.js"],
        missing_skills=["Kubernetes", "Golang"],
        unknown_factors=[],
        match_explanation="Matches React & Next.js",
        is_recommended=True,
        status="saved",
        created_at=now,
    )

    profile_a = CareerProfileResponse(
        id=str(uuid4()),
        user_id=USER_A_ID,
        source_resume_id=None,
        full_name="Tushar Gujjanwar",
        email="tushar@example.com",
        location="Pune, India",
        headline="Frontend & MERN Stack Developer",
        years_of_experience=1.0,
        technologies=["Python", "React", "Next.js"],
        skills=[SkillItem(skill_name="React", category="frontend")],
        projects=[
            ProjectItem(
                title="JobPilot AI",
                description="Autonomous job-hunting assistant",
                tech_stack=["Next.js", "FastAPI"],
            )
        ],
        education=[EducationItem(institution="Pune University", degree="MCA")],
        is_user_verified=True,
        created_at=now,
        updated_at=now,
    )

    fake_job_repo = FakeJobRepo({(UUID(USER_A_ID), job_id): job_a})
    fake_resume_repo = FakeResumeRepo({UUID(USER_A_ID): profile_a})
    fake_studio_repo = FakeStudioRepo()

    monkeypatch.setattr(studio_endpoint, "job_repo", fake_job_repo)
    monkeypatch.setattr(studio_endpoint, "resume_repo", fake_resume_repo)
    monkeypatch.setattr(studio_endpoint, "studio_repo", fake_studio_repo)
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        token_b = make_token(USER_B_ID, "b@example.com")
        client = TestClient(app)

        gen_res = client.post(
            f"/api/v1/studio/jobs/{job_id}/generate",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert gen_res.status_code == 200
        bundle = gen_res.json()

        tr = bundle["tailored_resume"]
        cl = bundle["cover_letter"]
        assert tr["generation_method"] == "deterministic"
        assert tr["ats_keywords_matched"] == ["React", "Next.js"]
        # Factual accuracy: unverified JD skills must NEVER be fabricated!
        assert "Kubernetes" not in tr["highlighted_skills"]
        assert "Golang" not in tr["highlighted_skills"]
        assert tr["highlighted_skills"][:2] == ["React", "Next.js"]
        assert tr["is_user_approved"] is False
        assert "InnoTech India" in cl["content"]
        assert "Tushar Gujjanwar" in cl["content"]

        # Edit and approve tailored resume & cover letter
        edit_res = client.put(
            f"/api/v1/studio/jobs/{job_id}/resume",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "headline": "React & Next.js Engineer",
                "tailored_summary": "Verified React and Next.js builder.",
                "highlighted_skills": ["React", "Next.js", "FastAPI"],
                "tailored_experience": [],
                "tailored_projects": [],
                "is_user_approved": True,
            },
        )
        assert edit_res.status_code == 200
        assert edit_res.json()["is_user_approved"] is True

        edit_cl = client.put(
            f"/api/v1/studio/jobs/{job_id}/cover-letter",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "subject_line": "React Developer Application",
                "content": "Dear Hiring Team at InnoTech India, I am excited to apply for this React & Next.js role.",
                "is_user_approved": True,
            },
        )
        assert edit_cl.status_code == 200
        assert edit_cl.json()["is_user_approved"] is True

        # ATS PDF download works and contains selectable text
        pdf_res = client.get(
            f"/api/v1/studio/jobs/{job_id}/resume/pdf",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-")
        with pymupdf.open(stream=pdf_res.content, filetype="pdf") as doc:
            pdf_text = "\n".join(page.get_text("text") for page in doc)
        assert "Tushar Gujjanwar" in pdf_text
        assert "Verified React and Next.js builder." in pdf_text

        # User B cannot access User A's studio materials or PDF
        assert (
            client.get(
                f"/api/v1/studio/jobs/{job_id}",
                headers={"Authorization": f"Bearer {token_b}"},
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/studio/jobs/{job_id}/resume/pdf",
                headers={"Authorization": f"Bearer {token_b}"},
            ).status_code
            == 404
        )
    finally:
        app.dependency_overrides.clear()