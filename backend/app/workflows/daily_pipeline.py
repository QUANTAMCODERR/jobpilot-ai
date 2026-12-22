from typing import Any
from uuid import UUID
import asyncpg
from langgraph.graph import END, START, StateGraph

from app.agents.application_agent import run_application_agent
from app.agents.base import AgentRuntime, PipelineState
from app.agents.job_search_agent import run_job_search_agent
from app.agents.matching_agent import run_matching_agent
from app.agents.resume_agent import run_resume_agent
from app.agents.resume_studio_agent import run_resume_studio_agent
from app.agents.tracking_agent import run_tracking_agent
from app.core.config import Settings
from app.core.logging import get_logger
from app.repositories.agent_repository import AgentRepository
from app.repositories.application_repository import ApplicationRepository
from app.repositories.job_repository import JobRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.resume_repository import ResumeRepository
from app.repositories.studio_repository import StudioRepository

logger = get_logger(__name__)


def route_after_resume(state: PipelineState) -> str:
    if state.get("automation_paused"):
        return "paused"
    return "continue"


def route_after_matching(state: PipelineState) -> str:
    if state.get("recommended_job_ids"):
        return "has_recommendations"
    return "no_recommendations"


def build_daily_pipeline_graph():
    graph = StateGraph(PipelineState)

    graph.add_node("resume_agent", run_resume_agent)
    graph.add_node("job_search_agent", run_job_search_agent)
    graph.add_node("matching_agent", run_matching_agent)
    graph.add_node("resume_studio_agent", run_resume_studio_agent)
    graph.add_node("application_agent", run_application_agent)
    graph.add_node("tracking_agent", run_tracking_agent)

    graph.add_edge(START, "resume_agent")
    graph.add_conditional_edges(
        "resume_agent",
        route_after_resume,
        {
            "paused": "tracking_agent",
            "continue": "job_search_agent",
        },
    )
    graph.add_edge("job_search_agent", "matching_agent")
    graph.add_conditional_edges(
        "matching_agent",
        route_after_matching,
        {
            "has_recommendations": "resume_studio_agent",
            "no_recommendations": "tracking_agent",
        },
    )
    graph.add_edge("resume_studio_agent", "application_agent")
    graph.add_edge("application_agent", "tracking_agent")
    graph.add_edge("tracking_agent", END)

    return graph.compile()


compiled_daily_pipeline = build_daily_pipeline_graph()


async def execute_pipeline_with_connection(
    conn: asyncpg.Connection,
    settings: Settings,
    user_id: UUID,
    task_id: UUID,
    input_payload: dict[str, Any],
) -> PipelineState:
    agent_repo = AgentRepository()
    runtime = AgentRuntime(
        conn=conn,
        settings=settings,
        user_id=user_id,
        task_id=task_id,
        agent_repo=agent_repo,
        profile_repo=ProfileRepository(),
        resume_repo=ResumeRepository(),
        job_repo=JobRepository(),
        studio_repo=StudioRepository(),
        app_repo=ApplicationRepository(),
    )

    initial_state: PipelineState = {
        "user_id": str(user_id),
        "task_id": str(task_id),
        "force_when_paused": bool(input_payload.get("force_when_paused", False)),
        "max_jobs": int(input_payload.get("max_jobs", settings.DAILY_MAX_JOBS)),
        "max_prepare_top": int(input_payload.get("max_prepare_top", 3)),
        "errors": [],
    }

    try:
        final_state = await compiled_daily_pipeline.ainvoke(
            initial_state,
            config={"configurable": {"runtime": runtime}},
        )
        return final_state
    except Exception as exc:
        logger.exception("LangGraph pipeline failed for task %s: %s", task_id, exc)
        await agent_repo.log_step(
            conn,
            task_id,
            user_id,
            "orchestrator",
            "failed",
            f"Workflow failed: {exc}",
        )
        await agent_repo.update_task_state(
            conn,
            task_id,
            user_id,
            status="failed",
            error_message=str(exc),
            mark_completed=True,
        )
        raise


async def execute_pipeline_from_pool(
    pool: asyncpg.Pool,
    settings: Settings,
    user_id: UUID,
    task_id: UUID,
    input_payload: dict[str, Any],
) -> None:
    async with pool.acquire() as conn:
        await execute_pipeline_with_connection(
            conn=conn,
            settings=settings,
            user_id=user_id,
            task_id=task_id,
            input_payload=input_payload,
        )