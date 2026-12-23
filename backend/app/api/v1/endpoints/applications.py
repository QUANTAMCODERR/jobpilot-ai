from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.application_repository import ApplicationRepository
from app.repositories.job_repository import JobRepository
from app.repositories.resume_repository import ResumeRepository
from app.repositories.studio_repository import StudioRepository
from app.schemas.applications import (
    ApplicationEventItem,
    ApplicationItem,
    BatchPrepareRequest,
    BatchPrepareResponse,
    PrepareApplicationRequest,
    SubmitApplicationRequest,
    TrackerDashboardResponse,
    TrackerUpdateRequest,
)
from app.services.playwright_prep_service import inspect_application_page
from app.services.resume_studio_service import generate_tailored_materials

router = APIRouter(prefix="/applications", tags=["Applications"])
app_repo = ApplicationRepository()
job_repo = JobRepository()
resume_repo = ResumeRepository()
studio_repo = StudioRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


def _build_prepared_payload(
    current_user: AuthenticatedUser,
    career_profile,
    tailored_resume,
    cover_letter,
    inspection: dict,
) -> dict:
    return {
        "candidate": {
            "full_name": (
                career_profile.full_name if career_profile else current_user.full_name
            ),
            "email": (
                (career_profile.email if career_profile else None)
                or current_user.email
            ),
            "phone": career_profile.phone if career_profile else None,
            "location": career_profile.location if career_profile else None,
            "linkedin_url": career_profile.linkedin_url if career_profile else None,
            "github_url": career_profile.github_url if career_profile else None,
            "portfolio_url": career_profile.portfolio_url if career_profile else None,
        },
        "materials": {
            "has_tailored_resume": tailored_resume is not None,
            "tailored_resume_approved": (
                tailored_resume.is_user_approved if tailored_resume else False
            ),
            "has_cover_letter": cover_letter is not None,
            "cover_letter_approved": (
                cover_letter.is_user_approved if cover_letter else False
            ),
            "cover_letter_excerpt": (
                cover_letter.content[:280] if cover_letter else None
            ),
            "cover_letter_text": cover_letter.content if cover_letter else None,
        },
        **inspection,
    }


@router.post(
    "/prepare",
    response_model=ApplicationItem,
    status_code=status.HTTP_201_CREATED,
)
async def prepare_application(
    payload: PrepareApplicationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> ApplicationItem:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(payload.job_id, "job ID")

    job_detail = await job_repo.get_match_detail(conn, user_uuid, job_uuid)
    if job_detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found for your account.",
        )

    career_profile = await resume_repo.get_career_profile(conn, user_uuid)
    tailored_resume = await studio_repo.get_tailored_resume(conn, user_uuid, job_uuid)
    cover_letter = await studio_repo.get_cover_letter(conn, user_uuid, job_uuid)

    inspection = await inspect_application_page(
        application_url=job_detail.application_url,
        enabled=settings.ENABLE_PLAYWRIGHT_PREP,
    )

    prepared_payload = _build_prepared_payload(
        current_user=current_user,
        career_profile=career_profile,
        tailored_resume=tailored_resume,
        cover_letter=cover_letter,
        inspection=inspection,
    )

    return await app_repo.prepare_application(
        conn=conn,
        user_id=user_uuid,
        job_id=job_uuid,
        tailored_resume_id=UUID(tailored_resume.id) if tailored_resume else None,
        cover_letter_id=UUID(cover_letter.id) if cover_letter else None,
        application_url=job_detail.application_url,
        prepared_payload=prepared_payload,
        submission_notes=payload.submission_notes,
    )


@router.post("/prepare-batch", response_model=BatchPrepareResponse)
async def prepare_batch_applications(
    payload: BatchPrepareRequest | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> BatchPrepareResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    req = payload or BatchPrepareRequest()

    career_profile = await resume_repo.get_career_profile(conn, user_uuid)

    target_job_uuids: list[UUID] = []
    if req.job_ids:
        for raw_id in req.job_ids[: req.max_prepare]:
            target_job_uuids.append(_parse_uuid(raw_id, "job ID"))
    else:
        recommended = await job_repo.list_matches(
            conn=conn,
            user_id=user_uuid,
            recommended_only=True,
            limit=req.max_prepare,
        )
        target_job_uuids = [UUID(m.job_id) for m in recommended]

    prepared_items: list[ApplicationItem] = []
    skipped_duplicates = 0
    failed_count = 0

    for job_uuid in target_job_uuids:
        job_detail = await job_repo.get_match_detail(conn, user_uuid, job_uuid)
        if job_detail is None:
            failed_count += 1
            continue

        tailored_resume = await studio_repo.get_tailored_resume(
            conn, user_uuid, job_uuid
        )
        cover_letter = await studio_repo.get_cover_letter(conn, user_uuid, job_uuid)

        if career_profile is not None and (
            tailored_resume is None or cover_letter is None
        ):
            generated = await generate_tailored_materials(
                career_profile, job_detail, settings
            )
            if tailored_resume is None:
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
            if cover_letter is None:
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

        inspection = await inspect_application_page(
            application_url=job_detail.application_url,
            enabled=False,
        )
        prepared_payload = _build_prepared_payload(
            current_user=current_user,
            career_profile=career_profile,
            tailored_resume=tailored_resume,
            cover_letter=cover_letter,
            inspection=inspection,
        )

        try:
            item = await app_repo.prepare_application(
                conn=conn,
                user_id=user_uuid,
                job_id=job_uuid,
                tailored_resume_id=(
                    UUID(tailored_resume.id) if tailored_resume else None
                ),
                cover_letter_id=UUID(cover_letter.id) if cover_letter else None,
                application_url=job_detail.application_url,
                prepared_payload=prepared_payload,
                submission_notes="Batch-prepared for guided user approval.",
            )
            prepared_items.append(item)
        except HTTPException as exc:
            if exc.status_code == status.HTTP_409_CONFLICT:
                skipped_duplicates += 1
            else:
                failed_count += 1

    return BatchPrepareResponse(
        prepared_count=len(prepared_items),
        skipped_duplicates=skipped_duplicates,
        failed_count=failed_count,
        applications=prepared_items,
    )


@router.get("", response_model=TrackerDashboardResponse)
async def list_applications(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> TrackerDashboardResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await app_repo.list_tracker(conn, user_uuid, status_filter=status_filter)


@router.post("/{application_id}/submit", response_model=ApplicationItem)
async def submit_application(
    application_id: str,
    payload: SubmitApplicationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ApplicationItem:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    app_uuid = _parse_uuid(application_id, "application ID")
    return await app_repo.submit_approved_application(
        conn=conn,
        user_id=user_uuid,
        application_id=app_uuid,
        submission_outcome=payload.submission_outcome,
        notes=payload.notes,
    )


@router.patch("/{application_id}", response_model=ApplicationItem)
async def update_application_tracker(
    application_id: str,
    payload: TrackerUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ApplicationItem:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    app_uuid = _parse_uuid(application_id, "application ID")
    return await app_repo.update_tracker_item(conn, user_uuid, app_uuid, payload)


@router.get("/{application_id}/events", response_model=list[ApplicationEventItem])
async def list_application_events(
    application_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[ApplicationEventItem]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    app_uuid = _parse_uuid(application_id, "application ID")
    existing = await app_repo.get_by_id(conn, user_uuid, app_uuid)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )
    return await app_repo.list_events(conn, user_uuid, app_uuid)