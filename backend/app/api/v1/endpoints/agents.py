from uuid import UUID
import asyncpg
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    status,
)

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.agent_repository import AgentRepository
from app.schemas.agents import (
    AgentExecutionLogResponse,
    AgentTaskDetailResponse,
    AgentTaskResponse,
    TriggerAgentPipelineRequest,
)
from app.workers.worker import enqueue_daily_pipeline

router = APIRouter(prefix="/agents", tags=["Agents"])
agent_repo = AgentRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


@router.post(
    "/run",
    response_model=AgentTaskResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_agent_pipeline(
    request: Request,
    background_tasks: BackgroundTasks,
    payload: TriggerAgentPipelineRequest | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> AgentTaskResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    req = payload or TriggerAgentPipelineRequest()

    pool: asyncpg.Pool | None = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database pool is required for background agent execution.",
        )

    input_payload = req.model_dump()
    task = await agent_repo.create_task(
        conn=conn,
        user_id=user_uuid,
        task_type="daily_pipeline",
        input_payload=input_payload,
    )

    dispatch_mode = await enqueue_daily_pipeline(
        background_tasks=background_tasks,
        pool=pool,
        settings=settings,
        user_id=user_uuid,
        task_id=UUID(task.id),
        input_payload=input_payload,
    )
    updated = await agent_repo.update_task_state(
        conn=conn,
        task_id=UUID(task.id),
        user_id=user_uuid,
        status="queued",
        result_summary={"dispatch_mode": dispatch_mode},
    )
    return updated or task


@router.get("/tasks", response_model=list[AgentTaskResponse])
async def list_agent_tasks(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[AgentTaskResponse]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await agent_repo.list_tasks(conn, user_uuid)


@router.get("/tasks/{task_id}", response_model=AgentTaskDetailResponse)
async def get_agent_task_detail(
    task_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> AgentTaskDetailResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    task_uuid = _parse_uuid(task_id, "task ID")

    task = await agent_repo.get_task(conn, user_uuid, task_uuid)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent task not found.",
        )
    logs = await agent_repo.list_logs_for_task(conn, user_uuid, task_uuid)
    return AgentTaskDetailResponse(task=task, logs=logs)


@router.get("/logs", response_model=list[AgentExecutionLogResponse])
async def list_recent_agent_logs(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[AgentExecutionLogResponse]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await agent_repo.list_recent_logs(conn, user_uuid)