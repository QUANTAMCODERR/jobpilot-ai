from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.agent_repository import AgentRepository
from app.schemas.agents import DashboardSummaryResponse, NotificationResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
agent_repo = AgentRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> DashboardSummaryResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await agent_repo.get_dashboard_summary(
        conn=conn,
        user_id=user_uuid,
        timezone=settings.JOB_SEARCH_TIMEZONE,
        daily_max_jobs=settings.DAILY_MAX_JOBS,
        min_match_score=settings.MIN_MATCH_SCORE,
    )


@router.post(
    "/notifications/{notification_id}/read",
    response_model=NotificationResponse,
)
async def mark_notification_read(
    notification_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> NotificationResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    notif_uuid = _parse_uuid(notification_id, "notification ID")
    updated = await agent_repo.mark_notification_read(conn, user_uuid, notif_uuid)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    return updated