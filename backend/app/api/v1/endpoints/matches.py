from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.job_repository import JobRepository
from app.schemas.jobs import JobMatchItem, MatchStatusUpdateRequest

router = APIRouter(prefix="/matches", tags=["Matches"])
job_repo = JobRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


@router.get("", response_model=list[JobMatchItem])
async def list_recommended_matches(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[JobMatchItem]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await job_repo.list_matches(
        conn=conn,
        user_id=user_uuid,
        recommended_only=True,
    )


@router.patch("/{job_id}/status", response_model=JobMatchItem)
async def update_job_match_status(
    job_id: str,
    payload: MatchStatusUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> JobMatchItem:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(job_id, "job ID")
    updated = await job_repo.update_match_status(
        conn=conn,
        user_id=user_uuid,
        job_id=job_uuid,
        status=payload.status,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job match not found.",
        )
    return updated