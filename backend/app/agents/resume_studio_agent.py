from uuid import UUID
from langchain_core.runnables import RunnableConfig

from app.agents.base import AgentRuntime, PipelineState
from app.services.resume_studio_service import generate_tailored_materials


async def run_resume_studio_agent(
    state: PipelineState,
    config: RunnableConfig,
) -> PipelineState:
    runtime: AgentRuntime = config["configurable"]["runtime"]
    agent_name = "resume_studio_agent"

    await runtime.agent_repo.update_task_state(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        status="running",
        current_agent=agent_name,
    )

    recommended_ids = state.get("recommended_job_ids") or []
    max_prepare = int(state.get("max_prepare_top", 3))
    target_ids = recommended_ids[:max_prepare]

    career_profile = await runtime.resume_repo.get_career_profile(
        runtime.conn, runtime.user_id
    )
    if career_profile is None or not target_ids:
        await runtime.agent_repo.log_step(
            runtime.conn,
            runtime.task_id,
            runtime.user_id,
            agent_name,
            "skipped",
            "Skipped tailoring (no career profile or no recommended jobs).",
        )
        return {"tailored_job_ids": []}

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "started",
        f"Generating factual tailored resumes and cover letters for top {len(target_ids)} matches.",
    )

    tailored_ids: list[str] = []
    for job_id_str in target_ids:
        job_uuid = UUID(job_id_str)
        job_detail = await runtime.job_repo.get_match_detail(
            runtime.conn, runtime.user_id, job_uuid
        )
        if job_detail is None:
            continue

        generated = await generate_tailored_materials(
            career_profile, job_detail, runtime.settings
        )
        tr = await runtime.studio_repo.upsert_tailored_resume(
            conn=runtime.conn,
            user_id=runtime.user_id,
            job_id=job_uuid,
            career_profile_id=UUID(career_profile.id),
            headline=generated["headline"],
            tailored_summary=generated["tailored_summary"],
            highlighted_skills=generated["highlighted_skills"],
            tailored_experience=generated["experience"],
            tailored_projects=generated["projects"],
            ats_keywords_matched=generated["ats_keywords_matched"],
            generation_method=generated["method"],
            is_user_approved=False,
        )
        await runtime.studio_repo.upsert_cover_letter(
            conn=runtime.conn,
            user_id=runtime.user_id,
            job_id=job_uuid,
            tailored_resume_id=UUID(tr.id),
            subject_line=generated["cover_letter_subject"],
            content=generated["cover_letter_content"],
            generation_method=generated["method"],
            is_user_approved=False,
        )
        tailored_ids.append(job_id_str)

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "completed",
        f"Tailored materials prepared for {len(tailored_ids)} recommended roles.",
        {"tailored_job_ids": tailored_ids},
    )
    await runtime.agent_repo.save_checkpoint(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        {"tailored_job_ids": tailored_ids},
    )

    return {"tailored_job_ids": tailored_ids}