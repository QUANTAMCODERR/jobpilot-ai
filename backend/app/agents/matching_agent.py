from langchain_core.runnables import RunnableConfig

from app.agents.base import AgentRuntime, PipelineState
from app.integrations.job_sources.base import NormalizedJobRecord
from app.services.matching_service import calculate_job_match


async def run_matching_agent(
    state: PipelineState,
    config: RunnableConfig,
) -> PipelineState:
    runtime: AgentRuntime = config["configurable"]["runtime"]
    agent_name = "matching_agent"

    await runtime.agent_repo.update_task_state(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        status="running",
        current_agent=agent_name,
    )
    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "started",
        "Scoring eligible jobs using weighted relevance formula.",
    )

    raw_jobs = state.get("discovered_jobs") or []
    career_profile = await runtime.resume_repo.get_career_profile(
        runtime.conn, runtime.user_id
    )
    roles = state.get("target_roles") or []
    locations = state.get("target_locations") or []

    scored_pairs: list[tuple[str, float]] = []
    for item in raw_jobs:
        job = NormalizedJobRecord(**item)
        job_id = await runtime.job_repo.upsert_job(runtime.conn, job)
        breakdown = calculate_job_match(
            job=job,
            career_profile=career_profile,
            candidate_yoe_fallback=state.get("candidate_yoe_fallback"),
            candidate_headline_fallback=state.get("candidate_headline_fallback"),
            target_roles=roles,
            target_locations=locations,
            min_threshold=runtime.settings.MIN_MATCH_SCORE,
        )
        await runtime.job_repo.upsert_job_match(
            conn=runtime.conn,
            user_id=runtime.user_id,
            job_id=job_id,
            search_run_id=None,
            breakdown=breakdown,
        )
        if breakdown.is_recommended:
            scored_pairs.append((str(job_id), breakdown.total_score))

    scored_pairs.sort(key=lambda pair: pair[1], reverse=True)
    recommended_ids = [pair[0] for pair in scored_pairs]

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "completed",
        f"Scored {len(raw_jobs)} jobs; {len(recommended_ids)} met >= {runtime.settings.MIN_MATCH_SCORE:.0f}% threshold.",
        {"recommended_count": len(recommended_ids)},
    )
    await runtime.agent_repo.save_checkpoint(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        {"recommended_job_ids": recommended_ids},
    )

    return {"recommended_job_ids": recommended_ids}