from uuid import UUID
from fastapi import HTTPException
from langchain_core.runnables import RunnableConfig

from app.agents.base import AgentRuntime, PipelineState
from app.services.playwright_prep_service import inspect_application_page


async def run_application_agent(
    state: PipelineState,
    config: RunnableConfig,
) -> PipelineState:
    runtime: AgentRuntime = config["configurable"]["runtime"]
    agent_name = "application_agent"

    await runtime.agent_repo.update_task_state(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        status="running",
        current_agent=agent_name,
    )

    target_ids = state.get("tailored_job_ids") or (
        state.get("recommended_job_ids") or []
    )[: int(state.get("max_prepare_top", 3))]

    if not target_ids:
        await runtime.agent_repo.log_step(
            runtime.conn,
            runtime.task_id,
            runtime.user_id,
            agent_name,
            "skipped",
            "No eligible recommended jobs to stage for approval.",
        )
        return {"prepared_application_ids": []}

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "started",
        f"Preparing {len(target_ids)} applications for explicit user approval (never auto-submitting).",
    )

    career_profile = await runtime.resume_repo.get_career_profile(
        runtime.conn, runtime.user_id
    )
    prepared_ids: list[str] = []

    for job_id_str in target_ids:
        job_uuid = UUID(job_id_str)
        job_detail = await runtime.job_repo.get_match_detail(
            runtime.conn, runtime.user_id, job_uuid
        )
        if job_detail is None:
            continue

        tr = await runtime.studio_repo.get_tailored_resume(
            runtime.conn, runtime.user_id, job_uuid
        )
        cl = await runtime.studio_repo.get_cover_letter(
            runtime.conn, runtime.user_id, job_uuid
        )
        inspection = await inspect_application_page(
            job_detail.application_url,
            enabled=runtime.settings.ENABLE_PLAYWRIGHT_PREP,
        )
        payload = {
            "candidate": {
                "full_name": career_profile.full_name if career_profile else None,
                "email": career_profile.email if career_profile else None,
                "phone": career_profile.phone if career_profile else None,
                "location": career_profile.location if career_profile else None,
            },
            "materials": {
                "has_tailored_resume": tr is not None,
                "tailored_resume_approved": tr.is_user_approved if tr else False,
                "has_cover_letter": cl is not None,
                "cover_letter_approved": cl.is_user_approved if cl else False,
                "cover_letter_excerpt": cl.content[:280] if cl else None,
            },
            **inspection,
        }

        try:
            app_item = await runtime.app_repo.prepare_application(
                conn=runtime.conn,
                user_id=runtime.user_id,
                job_id=job_uuid,
                tailored_resume_id=UUID(tr.id) if tr else None,
                cover_letter_id=UUID(cl.id) if cl else None,
                application_url=job_detail.application_url,
                prepared_payload=payload,
                submission_notes="Prepared by autonomous agent workflow — awaiting user approval.",
            )
            prepared_ids.append(app_item.id)
        except HTTPException:
            # Skip already-submitted duplicates safely
            continue

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "completed",
        f"Staged {len(prepared_ids)} applications in Pending Approval queue.",
        {"prepared_application_ids": prepared_ids},
    )
    await runtime.agent_repo.save_checkpoint(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        {"prepared_application_ids": prepared_ids},
    )

    return {"prepared_application_ids": prepared_ids}