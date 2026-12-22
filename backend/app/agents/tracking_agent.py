from langchain_core.runnables import RunnableConfig

from app.agents.base import AgentRuntime, PipelineState


async def run_tracking_agent(
    state: PipelineState,
    config: RunnableConfig,
) -> PipelineState:
    runtime: AgentRuntime = config["configurable"]["runtime"]
    agent_name = "tracking_agent"

    await runtime.agent_repo.update_task_state(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        status="running",
        current_agent=agent_name,
    )

    paused = bool(state.get("automation_paused", False))
    discovered_count = len(state.get("discovered_jobs") or [])
    recommended_count = len(state.get("recommended_job_ids") or [])
    tailored_count = len(state.get("tailored_job_ids") or [])
    prepared_count = len(state.get("prepared_application_ids") or [])

    if paused:
        summary_msg = "Automation is paused. No job discovery or preparation ran."
        final_status = "paused"
    else:
        summary_msg = (
            f"Daily pipeline complete: processed {discovered_count} eligible jobs, "
            f"found {recommended_count} recommended (70%+), tailored {tailored_count} packages, "
            f"and staged {prepared_count} applications for your approval."
        )
        final_status = "completed"

    summary_payload = {
        "automation_paused": paused,
        "discovered_count": discovered_count,
        "recommended_count": recommended_count,
        "tailored_count": tailored_count,
        "prepared_count": prepared_count,
        "source_results": state.get("source_results") or {},
        "summary_message": summary_msg,
    }

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "completed",
        summary_msg,
        summary_payload,
    )
    await runtime.agent_repo.create_notification(
        runtime.conn,
        runtime.user_id,
        runtime.task_id,
        title="Daily JobPilot Summary" if not paused else "Automation Paused",
        message=summary_msg,
    )
    await runtime.agent_repo.update_task_state(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        status=final_status,  # type: ignore[arg-type]
        current_agent=agent_name,
        result_summary=summary_payload,
        mark_completed=True,
    )

    return {"summary_message": summary_msg}