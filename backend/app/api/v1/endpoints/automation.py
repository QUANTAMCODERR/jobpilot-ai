import hmac
from uuid import UUID
import asyncpg
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Request,
    status,
)

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.agent_repository import AgentRepository
from app.repositories.profile_repository import ProfileRepository
from app.schemas.agents import AutomationStatusResponse
from app.schemas.profile import ProfileUpdateRequest
from app.workers.worker import enqueue_daily_pipeline

router = APIRouter(prefix="/automation", tags=["Automation"])
profile_repo = ProfileRepository()
agent_repo = AgentRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


@router.get("/status", response_model=AutomationStatusResponse)
async def get_automation_status(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> AutomationStatusResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    profile = await profile_repo.get_or_create_profile(
        conn=conn,
        user_id=user_uuid,
        email=current_user.email or "unknown@example.com",
        full_name=current_user.full_name,
    )
    return AutomationStatusResponse(
        automation_enabled=profile.automation_enabled,
        timezone=settings.JOB_SEARCH_TIMEZONE,
        preferred_time_ist="09:00",
        daily_max_jobs=settings.DAILY_MAX_JOBS,
        min_match_score=settings.MIN_MATCH_SCORE,
        target_roles=profile.target_roles,
        target_locations=profile.target_locations,
    )


@router.post("/pause", response_model=AutomationStatusResponse)
async def pause_automation(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> AutomationStatusResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    await profile_repo.get_or_create_profile(
        conn=conn,
        user_id=user_uuid,
        email=current_user.email or "unknown@example.com",
        full_name=current_user.full_name,
    )
    updated = await profile_repo.update_profile(
        conn, user_uuid, ProfileUpdateRequest(automation_enabled=False)
    )
    assert updated is not None
    return AutomationStatusResponse(
        automation_enabled=updated.automation_enabled,
        timezone=settings.JOB_SEARCH_TIMEZONE,
        preferred_time_ist="09:00",
        daily_max_jobs=settings.DAILY_MAX_JOBS,
        min_match_score=settings.MIN_MATCH_SCORE,
        target_roles=updated.target_roles,
        target_locations=updated.target_locations,
    )


@router.post("/resume", response_model=AutomationStatusResponse)
async def resume_automation(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> AutomationStatusResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    await profile_repo.get_or_create_profile(
        conn=conn,
        user_id=user_uuid,
        email=current_user.email or "unknown@example.com",
        full_name=current_user.full_name,
    )
    updated = await profile_repo.update_profile(
        conn, user_uuid, ProfileUpdateRequest(automation_enabled=True)
    )
    assert updated is not None
    return AutomationStatusResponse(
        automation_enabled=updated.automation_enabled,
        timezone=settings.JOB_SEARCH_TIMEZONE,
        preferred_time_ist="09:00",
        daily_max_jobs=settings.DAILY_MAX_JOBS,
        min_match_score=settings.MIN_MATCH_SCORE,
        target_roles=updated.target_roles,
        target_locations=updated.target_locations,
    )


@router.post("/daily-run", status_code=status.HTTP_202_ACCEPTED)
async def trigger_scheduled_daily_run(
    request: Request,
    background_tasks: BackgroundTasks,
    x_automation_secret: str | None = Header(default=None),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> dict:
    if not settings.AUTOMATION_CRON_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheduled automation secret is not configured.",
        )

    if not x_automation_secret or not hmac.compare_digest(
        x_automation_secret, settings.AUTOMATION_CRON_SECRET
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid automation trigger secret.",
        )

    pool: asyncpg.Pool | None = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database pool is unavailable.",
        )

    user_ids = await agent_repo.list_active_automation_user_ids(conn)
    queued_tasks: list[str] = []
    input_payload = {
        "force_when_paused": False,
        "max_jobs": settings.DAILY_MAX_JOBS,
        "max_prepare_top": 3,
    }

    for uid in user_ids:
        task = await agent_repo.create_task(
            conn=conn,
            user_id=uid,
            task_type="scheduled_daily_pipeline",
            input_payload=input_payload,
        )
        await enqueue_daily_pipeline(
            background_tasks=background_tasks,
            pool=pool,
            settings=settings,
            user_id=uid,
            task_id=UUID(task.id),
            input_payload=input_payload,
        )
        queued_tasks.append(task.id)

    return {"queued_count": len(queued_tasks), "task_ids": queued_tasks}