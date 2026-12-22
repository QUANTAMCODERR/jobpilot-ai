import json
from typing import Any
from uuid import UUID
import asyncpg

from app.schemas.agents import (
    AgentExecutionLogResponse,
    AgentTaskResponse,
    DashboardSummaryResponse,
    NotificationResponse,
    StepStatus,
    TaskStatus,
)


def _decode_json(raw: Any) -> dict[str, Any]:
    if raw is None:
        return {}
    if isinstance(raw, str):
        return json.loads(raw)
    return dict(raw)


def _record_to_task(r: asyncpg.Record) -> AgentTaskResponse:
    return AgentTaskResponse(
        id=str(r["id"]),
        user_id=str(r["user_id"]),
        task_type=r["task_type"],
        status=r["status"],
        current_agent=r["current_agent"],
        input_payload=_decode_json(r["input_payload"]),
        result_summary=_decode_json(r["result_summary"]),
        error_message=r["error_message"],
        started_at=r["started_at"],
        completed_at=r["completed_at"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
    )


def _record_to_log(r: asyncpg.Record) -> AgentExecutionLogResponse:
    return AgentExecutionLogResponse(
        id=str(r["id"]),
        task_id=str(r["task_id"]),
        agent_name=r["agent_name"],
        step_status=r["step_status"],
        message=r["message"],
        metadata=_decode_json(r["metadata"]),
        created_at=r["created_at"],
    )


def _record_to_notification(r: asyncpg.Record) -> NotificationResponse:
    return NotificationResponse(
        id=str(r["id"]),
        task_id=str(r["task_id"]) if r["task_id"] else None,
        title=r["title"],
        message=r["message"],
        is_read=r["is_read"],
        created_at=r["created_at"],
    )


class AgentRepository:
    async def create_task(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        task_type: str,
        input_payload: dict[str, Any],
    ) -> AgentTaskResponse:
        row = await conn.fetchrow(
            """
            INSERT INTO public.agent_tasks (user_id, task_type, status, input_payload)
            VALUES ($1, $2, 'queued', $3::jsonb)
            RETURNING *
            """,
            user_id,
            task_type,
            json.dumps(input_payload),
        )
        if row is None:
            raise RuntimeError("Failed to create agent task.")
        return _record_to_task(row)

    async def update_task_state(
        self,
        conn: asyncpg.Connection,
        task_id: UUID,
        user_id: UUID,
        status: TaskStatus,
        current_agent: str | None = None,
        result_summary: dict[str, Any] | None = None,
        error_message: str | None = None,
        mark_started: bool = False,
        mark_completed: bool = False,
    ) -> AgentTaskResponse | None:
        row = await conn.fetchrow(
            """
            UPDATE public.agent_tasks
            SET status = $3,
                current_agent = COALESCE($4, current_agent),
                result_summary = COALESCE($5::jsonb, result_summary),
                error_message = COALESCE($6, error_message),
                started_at = CASE WHEN $7 THEN COALESCE(started_at, NOW()) ELSE started_at END,
                completed_at = CASE WHEN $8 THEN NOW() ELSE completed_at END
            WHERE id = $1 AND user_id = $2
            RETURNING *
            """,
            task_id,
            user_id,
            status,
            current_agent,
            json.dumps(result_summary) if result_summary is not None else None,
            error_message,
            mark_started,
            mark_completed,
        )
        return _record_to_task(row) if row else None

    async def log_step(
        self,
        conn: asyncpg.Connection,
        task_id: UUID,
        user_id: UUID,
        agent_name: str,
        step_status: StepStatus,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO public.agent_execution_logs (
                task_id, user_id, agent_name, step_status, message, metadata
            )
            VALUES ($1, $2, $3, $4, $5, $6::jsonb)
            """,
            task_id,
            user_id,
            agent_name,
            step_status,
            message,
            json.dumps(metadata or {}),
        )

    async def save_checkpoint(
        self,
        conn: asyncpg.Connection,
        task_id: UUID,
        user_id: UUID,
        node_name: str,
        state_snapshot: dict[str, Any],
    ) -> None:
        await conn.execute(
            """
            INSERT INTO public.agent_checkpoints (
                task_id, user_id, node_name, state_snapshot
            )
            VALUES ($1, $2, $3, $4::jsonb)
            """,
            task_id,
            user_id,
            node_name,
            json.dumps(state_snapshot),
        )

    async def create_notification(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        task_id: UUID | None,
        title: str,
        message: str,
    ) -> NotificationResponse:
        row = await conn.fetchrow(
            """
            INSERT INTO public.notifications (user_id, task_id, title, message)
            VALUES ($1, $2, $3, $4)
            RETURNING *
            """,
            user_id,
            task_id,
            title,
            message,
        )
        if row is None:
            raise RuntimeError("Failed to create notification.")
        return _record_to_notification(row)

    async def get_task(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        task_id: UUID,
    ) -> AgentTaskResponse | None:
        row = await conn.fetchrow(
            "SELECT * FROM public.agent_tasks WHERE id = $1 AND user_id = $2",
            task_id,
            user_id,
        )
        return _record_to_task(row) if row else None

    async def list_tasks(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        limit: int = 15,
    ) -> list[AgentTaskResponse]:
        rows = await conn.fetch(
            """
            SELECT * FROM public.agent_tasks
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )
        return [_record_to_task(r) for r in rows]

    async def list_logs_for_task(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        task_id: UUID,
    ) -> list[AgentExecutionLogResponse]:
        rows = await conn.fetch(
            """
            SELECT * FROM public.agent_execution_logs
            WHERE task_id = $1 AND user_id = $2
            ORDER BY created_at ASC
            """,
            task_id,
            user_id,
        )
        return [_record_to_log(r) for r in rows]

    async def list_recent_logs(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        limit: int = 50,
    ) -> list[AgentExecutionLogResponse]:
        rows = await conn.fetch(
            """
            SELECT * FROM public.agent_execution_logs
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )
        return [_record_to_log(r) for r in rows]

    async def mark_notification_read(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        notification_id: UUID,
    ) -> NotificationResponse | None:
        row = await conn.fetchrow(
            """
            UPDATE public.notifications
            SET is_read = TRUE
            WHERE id = $1 AND user_id = $2
            RETURNING *
            """,
            notification_id,
            user_id,
        )
        return _record_to_notification(row) if row else None

    async def list_active_automation_user_ids(
        self,
        conn: asyncpg.Connection,
    ) -> list[UUID]:
        rows = await conn.fetch(
            "SELECT id FROM public.profiles WHERE automation_enabled = TRUE"
        )
        return [r["id"] for r in rows]

    async def get_dashboard_summary(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        timezone: str,
        daily_max_jobs: int,
        min_match_score: float,
    ) -> DashboardSummaryResponse:
        automation_enabled = await conn.fetchval(
            "SELECT automation_enabled FROM public.profiles WHERE id = $1",
            user_id,
        )
        has_cp = bool(
            await conn.fetchval(
                "SELECT 1 FROM public.career_profiles WHERE user_id = $1",
                user_id,
            )
        )
        discovered_count = int(
            await conn.fetchval(
                "SELECT COUNT(*) FROM public.job_matches WHERE user_id = $1",
                user_id,
            )
            or 0
        )
        recommended_count = int(
            await conn.fetchval(
                """
                SELECT COUNT(*) FROM public.job_matches
                WHERE user_id = $1 AND is_recommended = TRUE AND status != 'dismissed'
                """,
                user_id,
            )
            or 0
        )
        pending_approvals = int(
            await conn.fetchval(
                """
                SELECT COUNT(*) FROM public.applications
                WHERE user_id = $1 AND status IN ('pending_approval', 'approved')
                """,
                user_id,
            )
            or 0
        )
        submitted_count = int(
            await conn.fetchval(
                """
                SELECT COUNT(*) FROM public.applications
                WHERE user_id = $1 AND status IN ('submitted', 'interview')
                """,
                user_id,
            )
            or 0
        )
        unverified_count = int(
            await conn.fetchval(
                """
                SELECT COUNT(*) FROM public.applications
                WHERE user_id = $1 AND status = 'unverified'
                """,
                user_id,
            )
            or 0
        )
        unread_notifs = int(
            await conn.fetchval(
                """
                SELECT COUNT(*) FROM public.notifications
                WHERE user_id = $1 AND is_read = FALSE
                """,
                user_id,
            )
            or 0
        )
        latest_task_row = await conn.fetchrow(
            """
            SELECT * FROM public.agent_tasks
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT 1
            """,
            user_id,
        )
        notif_rows = await conn.fetch(
            """
            SELECT * FROM public.notifications
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT 10
            """,
            user_id,
        )

        return DashboardSummaryResponse(
            automation_enabled=(
                True if automation_enabled is None else bool(automation_enabled)
            ),
            timezone=timezone,
            daily_max_jobs=daily_max_jobs,
            min_match_score=min_match_score,
            has_career_profile=has_cp,
            discovered_jobs_count=discovered_count,
            recommended_jobs_count=recommended_count,
            pending_approvals_count=pending_approvals,
            submitted_count=submitted_count,
            unverified_count=unverified_count,
            unread_notifications_count=unread_notifs,
            latest_task=_record_to_task(latest_task_row) if latest_task_row else None,
            notifications=[_record_to_notification(r) for r in notif_rows],
        )