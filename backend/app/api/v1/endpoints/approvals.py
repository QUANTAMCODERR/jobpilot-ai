from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.repositories.application_repository import ApplicationRepository
from app.schemas.applications import ApplicationItem, ApprovalDecisionRequest

router = APIRouter(prefix="/approvals", tags=["Approvals"])
app_repo = ApplicationRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


@router.get("", response_model=list[ApplicationItem])
async def list_pending_approvals(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[ApplicationItem]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await app_repo.list_pending_approvals(conn, user_uuid)


@router.post("/{application_id}/decide", response_model=ApplicationItem)
async def decide_application_approval(
    application_id: str,
    payload: ApprovalDecisionRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ApplicationItem:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    app_uuid = _parse_uuid(application_id, "application ID")
    return await app_repo.decide_approval(
        conn=conn,
        user_id=user_uuid,
        application_id=app_uuid,
        decision=payload.decision,
        note=payload.note,
    )