from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.profile_repository import ProfileRepository
from app.schemas.profile import ProfileResponse, ProfileUpdateRequest

router = APIRouter(prefix="/profile", tags=["Profile"])
profile_repo = ProfileRepository()


def _parse_user_uuid(user_id: str) -> UUID:
    try:
        return UUID(user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user identifier in token.",
        ) from exc


@router.get("", response_model=ProfileResponse)
async def get_my_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ProfileResponse:
    user_uuid = _parse_user_uuid(current_user.id)
    if not current_user.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Authenticated user email is required to initialize profile.",
        )

    return await profile_repo.get_or_create_profile(
        conn=conn,
        user_id=user_uuid,
        email=current_user.email,
        full_name=current_user.full_name,
    )


@router.put("", response_model=ProfileResponse)
async def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ProfileResponse:
    user_uuid = _parse_user_uuid(current_user.id)
    if not current_user.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Authenticated user email is required.",
        )

    await profile_repo.get_or_create_profile(
        conn=conn,
        user_id=user_uuid,
        email=current_user.email,
        full_name=current_user.full_name,
    )

    updated = await profile_repo.update_profile(
        conn=conn,
        user_id=user_uuid,
        payload=payload,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found.",
        )
    return updated