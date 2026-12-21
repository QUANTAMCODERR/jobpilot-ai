from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.job_repository import JobRepository
from app.repositories.resume_repository import ResumeRepository
from app.repositories.studio_repository import StudioRepository
from app.schemas.studio import (
    CoverLetterResponse,
    CoverLetterUpdateRequest,
    StudioBundleResponse,
    TailoredResumeResponse,
    TailoredResumeUpdateRequest,
)
from app.services.resume_studio_service import (
    build_ats_resume_pdf,
    generate_tailored_materials,
)

router = APIRouter(prefix="/studio", tags=["Resume Studio"])
studio_repo = StudioRepository()
job_repo = JobRepository()
resume_repo = ResumeRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


@router.post("/jobs/{job_id}/generate", response_model=StudioBundleResponse)
async def generate_studio_materials(
    job_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> StudioBundleResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(job_id, "job ID")

    job_detail = await job_repo.get_match_detail(conn, user_uuid, job_uuid)
    if job_detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found for your account.",
        )

    career_profile = await resume_repo.get_career_profile(conn, user_uuid)
    if career_profile is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload and save your Career Profile on the Resume page first.",
        )

    generated = await generate_tailored_materials(career_profile, job_detail, settings)
    tailored_resume = await studio_repo.upsert_tailored_resume(
        conn=conn,
        user_id=user_uuid,
        job_id=job_uuid,
        career_profile_id=UUID(career_profile.id),
        headline=generated["headline"],
        tailored_summary=generated["tailored_summary"],
        highlighted_skills=generated["highlighted_skills"],
        tailored_experience=generated["experience"],
        tailored_projects=generated["projects"],
        ats_keywords_matched=generated["ats_keywords_matched"],
        generation_method=generated["method"],
        is_user_approved=False,
    )
    cover_letter = await studio_repo.upsert_cover_letter(
        conn=conn,
        user_id=user_uuid,
        job_id=job_uuid,
        tailored_resume_id=UUID(tailored_resume.id),
        subject_line=generated["cover_letter_subject"],
        content=generated["cover_letter_content"],
        generation_method=generated["method"],
        is_user_approved=False,
    )

    return StudioBundleResponse(
        job_id=job_detail.job_id,
        job_title=job_detail.title,
        company=job_detail.company,
        tailored_resume=tailored_resume,
        cover_letter=cover_letter,
    )


@router.get("/jobs/{job_id}", response_model=StudioBundleResponse)
async def get_studio_materials(
    job_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> StudioBundleResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(job_id, "job ID")

    job_detail = await job_repo.get_match_detail(conn, user_uuid, job_uuid)
    if job_detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found for your account.",
        )

    tailored_resume = await studio_repo.get_tailored_resume(conn, user_uuid, job_uuid)
    cover_letter = await studio_repo.get_cover_letter(conn, user_uuid, job_uuid)

    return StudioBundleResponse(
        job_id=job_detail.job_id,
        job_title=job_detail.title,
        company=job_detail.company,
        tailored_resume=tailored_resume,
        cover_letter=cover_letter,
    )


@router.put("/jobs/{job_id}/resume", response_model=TailoredResumeResponse)
async def update_studio_resume(
    job_id: str,
    payload: TailoredResumeUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> TailoredResumeResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(job_id, "job ID")

    updated = await studio_repo.update_tailored_resume(
        conn, user_uuid, job_uuid, payload
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tailored resume not found. Generate it first.",
        )
    return updated


@router.put("/jobs/{job_id}/cover-letter", response_model=CoverLetterResponse)
async def update_studio_cover_letter(
    job_id: str,
    payload: CoverLetterUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> CoverLetterResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(job_id, "job ID")

    updated = await studio_repo.update_cover_letter(
        conn, user_uuid, job_uuid, payload
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cover letter not found. Generate it first.",
        )
    return updated


@router.get("/jobs/{job_id}/resume/pdf")
async def download_ats_resume_pdf(
    job_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> Response:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(job_id, "job ID")

    tailored = await studio_repo.get_tailored_resume(conn, user_uuid, job_uuid)
    if tailored is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tailored resume not found. Generate it first.",
        )

    profile = await resume_repo.get_career_profile(conn, user_uuid)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Career profile not found.",
        )

    pdf_bytes = build_ats_resume_pdf(profile, tailored)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="JobPilot_ATS_Resume.pdf"'
        },
    )