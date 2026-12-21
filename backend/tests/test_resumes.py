from datetime import datetime, timedelta, timezone
from io import BytesIO
from uuid import UUID, uuid4
from docx import Document
import jwt
import pymupdf
from fastapi.testclient import TestClient

from app.api.v1.endpoints import resumes as resumes_endpoint
from app.core.config import Settings, get_settings
from app.database.pool import get_db_connection
from app.main import app
from app.schemas.resume import (
    CareerProfileData,
    CareerProfileResponse,
    ResumeResponse,
)

TEST_JWT_SECRET = "test-only-jwt-secret-minimum-32-bytes-long!"
TEST_SUPABASE_URL = "https://example.supabase.co"
USER_A_ID = "11111111-1111-1111-1111-111111111111"
USER_B_ID = "22222222-2222-2222-2222-222222222222"


class FakeStorageService:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.deleted_paths: list[str] = []

    async def upload_private_file(
        self,
        settings: Settings,
        object_path: str,
        file_bytes: bytes,
        content_type: str,
    ) -> str:
        self.files[object_path] = file_bytes
        return object_path

    async def create_signed_download_url(
        self,
        settings: Settings,
        object_path: str,
        expires_in_seconds: int = 60,
    ) -> str:
        return f"https://example.supabase.co/storage/v1/object/sign/resumes/{object_path}?token=test"

    async def delete_private_file(
        self,
        settings: Settings,
        object_path: str,
    ) -> None:
        self.files.pop(object_path, None)
        self.deleted_paths.append(object_path)


class FakeResumeRepository:
    def __init__(self) -> None:
        self.resumes: dict[UUID, dict] = {}
        self.profiles: dict[UUID, CareerProfileResponse] = {}

    async def create_resume(
        self,
        conn,
        resume_id: UUID,
        user_id: UUID,
        file_name: str,
        file_type: str,
        mime_type: str,
        file_size_bytes: int,
        storage_bucket: str,
        storage_path: str,
        raw_text: str,
    ) -> ResumeResponse:
        for item in self.resumes.values():
            if item["user_id"] == user_id:
                item["response"] = item["response"].model_copy(
                    update={"is_active": False}
                )

        now = datetime.now(timezone.utc)
        response = ResumeResponse(
            id=str(resume_id),
            file_name=file_name,
            file_type=file_type,  # type: ignore[arg-type]
            file_size_bytes=file_size_bytes,
            parse_status="parsed",
            parse_error=None,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self.resumes[resume_id] = {
            "user_id": user_id,
            "storage_path": storage_path,
            "response": response,
        }
        return response

    async def list_resumes(self, conn, user_id: UUID) -> list[ResumeResponse]:
        return [
            item["response"]
            for item in self.resumes.values()
            if item["user_id"] == user_id
        ]

    async def get_resume_storage_path(
        self,
        conn,
        resume_id: UUID,
        user_id: UUID,
    ) -> str | None:
        item = self.resumes.get(resume_id)
        if item and item["user_id"] == user_id:
            return item["storage_path"]
        return None

    async def delete_resume(
        self,
        conn,
        resume_id: UUID,
        user_id: UUID,
    ) -> str | None:
        item = self.resumes.get(resume_id)
        if item and item["user_id"] == user_id:
            del self.resumes[resume_id]
            return item["storage_path"]
        return None

    async def upsert_career_profile(
        self,
        conn,
        user_id: UUID,
        data: CareerProfileData,
        source_resume_id: UUID | None,
        is_user_verified: bool,
    ) -> CareerProfileResponse:
        now = datetime.now(timezone.utc)
        existing = self.profiles.get(user_id)
        profile_id = existing.id if existing else str(uuid4())
        resolved_source = (
            str(source_resume_id)
            if source_resume_id is not None
            else (existing.source_resume_id if existing else None)
        )
        profile = CareerProfileResponse(
            id=profile_id,
            user_id=str(user_id),
            source_resume_id=resolved_source,
            is_user_verified=is_user_verified,
            created_at=existing.created_at if existing else now,
            updated_at=now,
            **data.model_dump(),
        )
        self.profiles[user_id] = profile
        return profile

    async def get_career_profile(
        self,
        conn,
        user_id: UUID,
    ) -> CareerProfileResponse | None:
        return self.profiles.get(user_id)


def get_test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL=TEST_SUPABASE_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        SUPABASE_SERVICE_ROLE_KEY="test-service-role-key",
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


def build_sample_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def build_sample_docx_bytes(text: str) -> bytes:
    buf = BytesIO()
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    doc.save(buf)
    return buf.getvalue()


def test_resumes_require_auth() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/resumes").status_code == 401
    assert client.get("/api/v1/resumes/career-profile").status_code == 401
    assert client.post("/api/v1/resumes/upload").status_code == 401


def test_upload_rejects_invalid_type_and_fake_pdf_signature(monkeypatch) -> None:
    fake_storage = FakeStorageService()
    fake_repo = FakeResumeRepository()
    monkeypatch.setattr(resumes_endpoint, "storage_service", fake_storage)
    monkeypatch.setattr(resumes_endpoint, "resume_repo", fake_repo)
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        client = TestClient(app)

        bad_ext = client.post(
            "/api/v1/resumes/upload",
            headers={"Authorization": f"Bearer {token_a}"},
            files={"file": ("script.exe", b"MZ...", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400

        fake_pdf = client.post(
            "/api/v1/resumes/upload",
            headers={"Authorization": f"Bearer {token_a}"},
            files={"file": ("fake.pdf", b"NOT-A-PDF-HEADER", "application/pdf")},
        )
        assert fake_pdf.status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_upload_pdf_and_docx_and_ownership_isolation(monkeypatch) -> None:
    fake_storage = FakeStorageService()
    fake_repo = FakeResumeRepository()
    monkeypatch.setattr(resumes_endpoint, "storage_service", fake_storage)
    monkeypatch.setattr(resumes_endpoint, "resume_repo", fake_repo)
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: object()

    try:
        token_a = make_token(USER_A_ID, "a@example.com")
        token_b = make_token(USER_B_ID, "b@example.com")
        client = TestClient(app)

        pdf_bytes = build_sample_pdf_bytes(
            "Tushar Gujjanwar\ntushar@example.com\n"
            "2 years of experience\n"
            "Skills: React, Next.js, TypeScript, FastAPI, PostgreSQL"
        )
        pdf_res = client.post(
            "/api/v1/resumes/upload",
            headers={"Authorization": f"Bearer {token_a}"},
            files={"file": ("tushar_cv.pdf", pdf_bytes, "application/pdf")},
        )
        assert pdf_res.status_code == 201
        pdf_body = pdf_res.json()
        assert pdf_body["extraction_method"] == "heuristic"
        assert pdf_body["resume"]["file_type"] == "pdf"
        assert "React" in pdf_body["career_profile"]["technologies"]
        assert pdf_body["career_profile"]["years_of_experience"] == 2.0
        assert pdf_body["career_profile"]["is_user_verified"] is False
        resume_id = pdf_body["resume"]["id"]

        # User B cannot access User A's signed download URL or delete User A's resume
        other_download = client.get(
            f"/api/v1/resumes/{resume_id}/download-url",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert other_download.status_code == 404

        other_delete = client.delete(
            f"/api/v1/resumes/{resume_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert other_delete.status_code == 404

        # User A edits extracted career profile and marks verified
        edit_res = client.put(
            "/api/v1/resumes/career-profile",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "full_name": "Tushar Gujjanwar",
                "headline": "MERN Stack & AI Engineer",
                "years_of_experience": 1.0,
                "technologies": ["React", "Next.js", "Node.js", "FastAPI"],
                "skills": [{"skill_name": "React", "category": "frontend"}],
            },
        )
        assert edit_res.status_code == 200
        assert edit_res.json()["is_user_verified"] is True
        assert edit_res.json()["headline"] == "MERN Stack & AI Engineer"

        # Upload DOCX also works cleanly
        docx_bytes = build_sample_docx_bytes(
            "Tushar Gujjanwar\nPython, MongoDB, Docker, Express.js"
        )
        docx_res = client.post(
            "/api/v1/resumes/upload",
            headers={"Authorization": f"Bearer {token_a}"},
            files={
                "file": (
                    "resume.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert docx_res.status_code == 201
        assert docx_res.json()["resume"]["file_type"] == "docx"
        assert "MongoDB" in docx_res.json()["career_profile"]["technologies"]

        # Owner can generate private signed URL and delete resume
        signed_res = client.get(
            f"/api/v1/resumes/{resume_id}/download-url",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert signed_res.status_code == 200
        assert "token=test" in signed_res.json()["download_url"]

        del_res = client.delete(
            f"/api/v1/resumes/{resume_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert del_res.status_code == 200
        assert len(fake_storage.deleted_paths) == 1
    finally:
        app.dependency_overrides.clear()