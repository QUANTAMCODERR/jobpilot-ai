import json
from typing import Any
from uuid import UUID
import asyncpg
from fastapi import HTTPException, status

from app.schemas.applications import (
    ApplicationEventItem,
    ApplicationItem,
    ApplicationStatsResponse,
    ApprovalDecision,
    SubmissionOutcome,
    TrackerDashboardResponse,
    TrackerUpdateRequest,
)


def _record_to_application(r: asyncpg.Record) -> ApplicationItem:
    raw_payload = r["prepared_payload"]
    payload_dict = (
        json.loads(raw_payload)
        if isinstance(raw_payload, str)
        else dict(raw_payload)
    )
    return ApplicationItem(
        id=str(r["id"]),
        user_id=str(r["user_id"]),
        job_id=str(r["job_id"]),
        job_title=r["job_title"],
        company=r["company"],
        location=r["location"],
        application_url=r["application_url"],
        tailored_resume_id=(
            str(r["tailored_resume_id"]) if r["tailored_resume_id"] else None
        ),
        cover_letter_id=(
            str(r["cover_letter_id"]) if r["cover_letter_id"] else None
        ),
        status=r["status"],
        approval_status=r["approval_status"],
        approved_at=r["approved_at"],
        decision_note=r["decision_note"],
        prepared_payload=payload_dict,
        submission_notes=r["submission_notes"],
        applied_at=r["applied_at"],
        follow_up_date=r["follow_up_date"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
    )


BASE_SELECT = """
    SELECT
        a.id,
        a.user_id,
        a.job_id,
        j.title AS job_title,
        j.company,
        j.location,
        a.application_url,
        a.tailored_resume_id,
        a.cover_letter_id,
        a.status,
        ap.approval_status,
        ap.approved_at,
        ap.decision_note,
        a.prepared_payload,
        a.submission_notes,
        a.applied_at,
        a.follow_up_date,
        a.created_at,
        a.updated_at
    FROM public.applications a
    JOIN public.jobs j ON j.id = a.job_id
    JOIN public.application_approvals ap ON ap.application_id = a.id
"""


class ApplicationRepository:
    async def _log_event(
        self,
        conn: asyncpg.Connection,
        application_id: UUID,
        user_id: UUID,
        event_type: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO public.application_events (application_id, user_id, event_type, details)
            VALUES ($1, $2, $3, $4::jsonb)
            """,
            application_id,
            user_id,
            event_type,
            json.dumps(details or {}),
        )

    async def get_by_id(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        application_id: UUID,
    ) -> ApplicationItem | None:
        row = await conn.fetchrow(
            f"{BASE_SELECT} WHERE a.id = $1 AND a.user_id = $2",
            application_id,
            user_id,
        )
        return _record_to_application(row) if row else None

    async def prepare_application(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
        tailored_resume_id: UUID | None,
        cover_letter_id: UUID | None,
        application_url: str,
        prepared_payload: dict[str, Any],
        submission_notes: str | None,
    ) -> ApplicationItem:
        existing = await conn.fetchrow(
            "SELECT id, status FROM public.applications WHERE user_id = $1 AND job_id = $2",
            user_id,
            job_id,
        )
        if existing and existing["status"] in ("submitted", "interview"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An application for this job has already been submitted.",
            )

        async with conn.transaction():
            app_id = await conn.fetchval(
                """
                INSERT INTO public.applications (
                    user_id, job_id, tailored_resume_id, cover_letter_id,
                    status, application_url, prepared_payload, submission_notes
                )
                VALUES ($1, $2, $3, $4, 'pending_approval', $5, $6::jsonb, $7)
                ON CONFLICT (user_id, job_id) DO UPDATE SET
                    tailored_resume_id = EXCLUDED.tailored_resume_id,
                    cover_letter_id = EXCLUDED.cover_letter_id,
                    status = 'pending_approval',
                    application_url = EXCLUDED.application_url,
                    prepared_payload = EXCLUDED.prepared_payload,
                    submission_notes = COALESCE(EXCLUDED.submission_notes, public.applications.submission_notes)
                RETURNING id
                """,
                user_id,
                job_id,
                tailored_resume_id,
                cover_letter_id,
                application_url,
                json.dumps(prepared_payload),
                submission_notes,
            )
            if app_id is None:
                raise RuntimeError("Failed to prepare application.")

            await conn.execute(
                """
                INSERT INTO public.application_approvals (
                    application_id, user_id, approval_status, approved_by_user_id, approved_at, decision_note
                )
                VALUES ($1, $2, 'pending', NULL, NULL, NULL)
                ON CONFLICT (application_id) DO UPDATE SET
                    approval_status = 'pending',
                    approved_by_user_id = NULL,
                    approved_at = NULL,
                    decision_note = NULL
                """,
                app_id,
                user_id,
            )

            await self._log_event(
                conn,
                app_id,
                user_id,
                "prepared",
                {"prep_mode": prepared_payload.get("prep_mode", "assisted_preview")},
            )

        item = await self.get_by_id(conn, user_id, app_id)
        if item is None:
            raise RuntimeError("Failed to reload prepared application.")
        return item

    async def list_pending_approvals(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
    ) -> list[ApplicationItem]:
        rows = await conn.fetch(
            f"""
            {BASE_SELECT}
            WHERE a.user_id = $1
              AND a.status IN ('pending_approval', 'approved')
            ORDER BY a.updated_at DESC
            """,
            user_id,
        )
        return [_record_to_application(r) for r in rows]

    async def decide_approval(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        application_id: UUID,
        decision: ApprovalDecision,
        note: str | None,
    ) -> ApplicationItem:
        existing = await self.get_by_id(conn, user_id, application_id)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Application not found.",
            )

        if existing.status in ("submitted", "interview"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot change approval for an already submitted application.",
            )

        new_app_status = "approved" if decision == "approved" else "rejected"
        async with conn.transaction():
            if decision == "approved":
                await conn.execute(
                    """
                    UPDATE public.application_approvals
                    SET approval_status = 'approved',
                        approved_by_user_id = $2,
                        approved_at = NOW(),
                        decision_note = $3
                    WHERE application_id = $1 AND user_id = $2
                    """,
                    application_id,
                    user_id,
                    note,
                )
            else:
                await conn.execute(
                    """
                    UPDATE public.application_approvals
                    SET approval_status = 'rejected',
                        approved_by_user_id = NULL,
                        approved_at = NULL,
                        decision_note = $3
                    WHERE application_id = $1 AND user_id = $2
                    """,
                    application_id,
                    user_id,
                    note,
                )

            await conn.execute(
                """
                UPDATE public.applications
                SET status = $3
                WHERE id = $1 AND user_id = $2
                """,
                application_id,
                user_id,
                new_app_status,
            )

            await self._log_event(
                conn,
                application_id,
                user_id,
                decision,
                {"note": note} if note else {},
            )

        updated = await self.get_by_id(conn, user_id, application_id)
        if updated is None:
            raise RuntimeError("Failed to reload application after decision.")
        return updated

    async def submit_approved_application(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        application_id: UUID,
        submission_outcome: SubmissionOutcome,
        notes: str | None,
    ) -> ApplicationItem:
        row = await conn.fetchrow(
            """
            SELECT
                a.id,
                a.job_id,
                a.status,
                ap.approval_status,
                ap.approved_by_user_id,
                ap.approved_at
            FROM public.applications a
            JOIN public.application_approvals ap ON ap.application_id = a.id
            WHERE a.id = $1 AND a.user_id = $2
            """,
            application_id,
            user_id,
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Application not found.",
            )

        if row["status"] in ("submitted", "interview"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate submission blocked: this application was already submitted.",
            )

        # CRITICAL BACKEND GUARDRAIL: Strict user approval check
        if (
            row["approval_status"] != "approved"
            or row["approved_by_user_id"] != user_id
            or row["approved_at"] is None
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Explicit user approval is required before submitting any application.",
            )

        final_status = "submitted" if submission_outcome == "submitted" else "unverified"
        event_type = "submitted" if submission_outcome == "submitted" else "marked_unverified"

        async with conn.transaction():
            if final_status == "submitted":
                await conn.execute(
                    """
                    UPDATE public.applications
                    SET status = 'submitted',
                        applied_at = NOW(),
                        submission_notes = COALESCE($3, submission_notes)
                    WHERE id = $1 AND user_id = $2
                    """,
                    application_id,
                    user_id,
                    notes,
                )
                await conn.execute(
                    """
                    UPDATE public.job_matches
                    SET status = 'applied'
                    WHERE user_id = $1 AND job_id = $2
                    """,
                    user_id,
                    row["job_id"],
                )
            else:
                await conn.execute(
                    """
                    UPDATE public.applications
                    SET status = 'unverified',
                        submission_notes = COALESCE($3, submission_notes)
                    WHERE id = $1 AND user_id = $2
                    """,
                    application_id,
                    user_id,
                    notes,
                )

            await self._log_event(
                conn,
                application_id,
                user_id,
                event_type,
                {"notes": notes} if notes else {},
            )

        updated = await self.get_by_id(conn, user_id, application_id)
        if updated is None:
            raise RuntimeError("Failed to reload application after submit.")
        return updated

    async def list_tracker(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        status_filter: str | None = None,
    ) -> TrackerDashboardResponse:
        all_rows = await conn.fetch(
            f"{BASE_SELECT} WHERE a.user_id = $1 ORDER BY a.updated_at DESC",
            user_id,
        )
        all_items = [_record_to_application(r) for r in all_rows]

        stats = ApplicationStatsResponse(
            total=len(all_items),
            pending_approval=sum(1 for i in all_items if i.status == "pending_approval"),
            approved=sum(1 for i in all_items if i.status == "approved"),
            submitted=sum(1 for i in all_items if i.status == "submitted"),
            unverified=sum(1 for i in all_items if i.status == "unverified"),
            interview=sum(1 for i in all_items if i.status == "interview"),
            rejected=sum(1 for i in all_items if i.status == "rejected"),
        )

        filtered = (
            [i for i in all_items if i.status == status_filter]
            if status_filter
            else all_items
        )
        return TrackerDashboardResponse(stats=stats, applications=filtered)

    async def update_tracker_item(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        application_id: UUID,
        payload: TrackerUpdateRequest,
    ) -> ApplicationItem:
        existing = await self.get_by_id(conn, user_id, application_id)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Application not found.",
            )

        # Prevent sneaking past approval via tracker status update
        if payload.status in ("submitted", "interview") and existing.approval_status != "approved":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot mark unapproved application as submitted or interview.",
            )

        async with conn.transaction():
            await conn.execute(
                """
                UPDATE public.applications
                SET status = $3,
                    follow_up_date = COALESCE($4, follow_up_date),
                    submission_notes = COALESCE($5, submission_notes),
                    applied_at = CASE
                        WHEN $3 = 'submitted' AND applied_at IS NULL THEN NOW()
                        ELSE applied_at
                    END
                WHERE id = $1 AND user_id = $2
                """,
                application_id,
                user_id,
                payload.status,
                payload.follow_up_date,
                payload.submission_notes,
            )
            await self._log_event(
                conn,
                application_id,
                user_id,
                "status_updated",
                {"status": payload.status},
            )

        updated = await self.get_by_id(conn, user_id, application_id)
        if updated is None:
            raise RuntimeError("Failed to reload updated application.")
        return updated

    async def list_events(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        application_id: UUID,
    ) -> list[ApplicationEventItem]:
        rows = await conn.fetch(
            """
            SELECT id, event_type, details, created_at
            FROM public.application_events
            WHERE application_id = $1 AND user_id = $2
            ORDER BY created_at DESC
            """,
            application_id,
            user_id,
        )
        return [
            ApplicationEventItem(
                id=str(r["id"]),
                event_type=r["event_type"],
                details=(
                    json.loads(r["details"])
                    if isinstance(r["details"], str)
                    else dict(r["details"])
                ),
                created_at=r["created_at"],
            )
            for r in rows
        ]