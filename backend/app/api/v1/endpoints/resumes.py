from uuid import UUID, uuid4
import asyncpg
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.resume_repository import ResumeRepository
from app.schemas.resume import (
    CareerProfileResponse,
    CareerProfileUpdateRequest,
    ResumeResponse,
    ResumeUploadResponse,
    SignedUrlResponse,
)
from app.services.resume_extractor import extract_career_profile
from app.services.resume_parser import (
    detect_and_validate_resume_file,
    extract_resume_text,
)
from app.services.storage_service import SupabaseStorageService, sanitize_filename

router = APIRouter(prefix="/resumes", tags=["Resumes"])
resume_repo = ResumeRepository()
storage_service = SupabaseStorageService()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


@router.post(
    "/upload",
    response_model=ResumeUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_and_parse_resume(
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> ResumeUploadResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    raw_bytes = await file.read()
    original_filename = file.filename or "resume"

    file_type, mime_type = detect_and_validate_resume_file(
        filename=original_filename,
        content_type=file.content_type,
        file_bytes=raw_bytes,
        max_size_bytes=settings.MAX_RESUME_SIZE_BYTES,
    )
    extracted_text = extract_resume_text(file_type=file_type, file_bytes=raw_bytes)

    resume_id = uuid4()
    safe_name = sanitize_filename(original_filename)
    storage_path = f"{user_uuid}/{resume_id}/{safe_name}"

    await storage_service.upload_private_file(
        settings=settings,
        object_path=storage_path,
        file_bytes=raw_bytes,
        content_type=mime_type,
    )

    try:
        extracted_data, extraction_method = await extract_career_profile(
            extracted_text, settings
        )
        resume_record = await resume_repo.create_resume(
            conn=conn,
            resume_id=resume_id,
            user_id=user_uuid,
            file_name=safe_name,
            file_type=file_type,
            mime_type=mime_type,
            file_size_bytes=len(raw_bytes),
            storage_bucket=settings.SUPABASE_STORAGE_BUCKET,
            storage_path=storage_path,
            raw_text=extracted_text,
        )
        career_profile = await resume_repo.upsert_career_profile(
            conn=conn,
            user_id=user_uuid,
            data=extracted_data,
            source_resume_id=resume_id,
            is_user_verified=False,
        )
    except Exception:
        await storage_service.delete_private_file(settings, storage_path)
        raise

    return ResumeUploadResponse(
        resume=resume_record,
        career_profile=career_profile,
        extraction_method=extraction_method,
    )


@router.get("", response_model=list[ResumeResponse])
async def list_my_resumes(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[ResumeResponse]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await resume_repo.list_resumes(conn, user_uuid)


@router.get("/career-profile", response_model=CareerProfileResponse)
async def get_my_career_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> CareerProfileResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    profile = await resume_repo.get_career_profile(conn, user_uuid)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No career profile found yet. Please upload a resume first.",
        )
    return profile


@router.put("/career-profile", response_model=CareerProfileResponse)
async def update_my_career_profile(
    payload: CareerProfileUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> CareerProfileResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await resume_repo.upsert_career_profile(
        conn=conn,
        user_id=user_uuid,
        data=payload,
        source_resume_id=None,
        is_user_verified=True,
    )


@router.get("/{resume_id}/download-url", response_model=SignedUrlResponse)
async def get_resume_signed_download_url(
    resume_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> SignedUrlResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    resume_uuid = _parse_uuid(resume_id, "resume ID")

    storage_path = await resume_repo.get_resume_storage_path(
        conn, resume_uuid, user_uuid
    )
    if storage_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )

    expires_in = 60
    signed_url = await storage_service.create_signed_download_url(
        settings=settings,
        object_path=storage_path,
        expires_in_seconds=expires_in,
    )
    return SignedUrlResponse(download_url=signed_url, expires_in_seconds=expires_in)


@router.delete("/{resume_id}", status_code=status.HTTP_200_OK)
async def delete_my_resume(
    resume_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    resume_uuid = _parse_uuid(resume_id, "resume ID")

    deleted_path = await resume_repo.delete_resume(conn, resume_uuid, user_uuid)
    if deleted_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )

    await storage_service.delete_private_file(settings, deleted_path)
    return {"status": "deleted", "id": resume_id}