from langchain_core.runnables import RunnableConfig

from app.agents.base import AgentRuntime, PipelineState


async def run_resume_agent(
    state: PipelineState,
    config: RunnableConfig,
) -> PipelineState:
    runtime: AgentRuntime = config["configurable"]["runtime"]
    agent_name = "resume_agent"

    await runtime.agent_repo.update_task_state(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        status="running",
        current_agent=agent_name,
        mark_started=True,
    )
    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "started",
        "Checking user automation status and verified career profile.",
    )

    user_profile = await runtime.profile_repo.get_by_user_id(
        runtime.conn, runtime.user_id
    )
    career_profile = await runtime.resume_repo.get_career_profile(
        runtime.conn, runtime.user_id
    )

    automation_enabled = user_profile.automation_enabled if user_profile else True
    force_run = bool(state.get("force_when_paused", False))
    if not automation_enabled and not force_run:
        await runtime.agent_repo.log_step(
            runtime.conn,
            runtime.task_id,
            runtime.user_id,
            agent_name,
            "skipped",
            "Automation is currently paused by user preference.",
        )
        return {
            "automation_paused": True,
            "has_career_profile": career_profile is not None,
        }

    target_roles = (
        user_profile.target_roles
        if user_profile
        else ["Frontend Developer", "MERN Stack Developer", "React Developer"]
    )
    target_locations = (
        user_profile.target_locations if user_profile else ["India", "Remote"]
    )

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "completed",
        (
            f"Loaded verified career profile ({len(career_profile.technologies)} technologies)."
            if career_profile
            else "No uploaded career profile yet; using profile preferences fallback."
        ),
        {"has_career_profile": career_profile is not None},
    )
    await runtime.agent_repo.save_checkpoint(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        {
            "has_career_profile": career_profile is not None,
            "target_roles": target_roles,
            "target_locations": target_locations,
        },
    )

    return {
        "automation_paused": False,
        "has_career_profile": career_profile is not None,
        "target_roles": target_roles,
        "target_locations": target_locations,
        "candidate_yoe_fallback": (
            user_profile.years_of_experience if user_profile else None
        ),
        "candidate_headline_fallback": (
            user_profile.headline if user_profile else None
        ),
    }