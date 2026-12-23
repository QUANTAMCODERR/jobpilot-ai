import asyncio
from langchain_core.runnables import RunnableConfig

from app.agents.base import AgentRuntime, PipelineState
from app.integrations.job_sources.adzuna import AdzunaIndiaJobAdapter
from app.integrations.job_sources.arbeitnow import ArbeitnowJobAdapter
from app.integrations.job_sources.base import NormalizedJobRecord, SourceFetchResult
from app.integrations.job_sources.google_search import GoogleJobsSearchAdapter
from app.integrations.job_sources.jobicy import JobicyJobAdapter
from app.integrations.job_sources.normalizer import is_india_location
from app.integrations.job_sources.remoteok import RemoteOKJobAdapter
from app.integrations.job_sources.remotive import RemotiveJobAdapter


def get_pipeline_adapters() -> list:
    return [
        GoogleJobsSearchAdapter(),
        AdzunaIndiaJobAdapter(),
        JobicyJobAdapter(),
        RemotiveJobAdapter(),
        RemoteOKJobAdapter(),
        ArbeitnowJobAdapter(),
    ]


async def run_job_search_agent(
    state: PipelineState,
    config: RunnableConfig,
) -> PipelineState:
    runtime: AgentRuntime = config["configurable"]["runtime"]
    agent_name = "job_search_agent"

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
        "Querying permitted job sources independently.",
    )

    roles = state.get("target_roles") or [
        "Frontend Developer",
        "MERN Stack Developer",
        "React Developer",
    ]
    locations = state.get("target_locations") or ["India", "Remote"]
    max_jobs = min(int(state.get("max_jobs", 20)), runtime.settings.DAILY_MAX_JOBS)

    adapters = get_pipeline_adapters()
    raw_results = await asyncio.gather(
        *[a.fetch_jobs(roles, locations, runtime.settings) for a in adapters],
        return_exceptions=True,
    )

    source_results: dict[str, dict] = {}
    unique_jobs_map: dict[str, NormalizedJobRecord] = {}
    errors = list(state.get("errors") or [])

    for adapter, res in zip(adapters, raw_results):
        if isinstance(res, Exception):
            errors.append(f"{adapter.source_name}: {res}")
            source_results[adapter.source_name] = {
                "status": "error",
                "eligible_count": 0,
                "error": str(res),
            }
            continue

        assert isinstance(res, SourceFetchResult)
        source_results[res.source_name] = {
            "status": res.status,
            "fetched_count": res.fetched_count,
            "eligible_count": len(res.jobs),
        }
        for job in res.jobs:
            if job.dedupe_key not in unique_jobs_map:
                unique_jobs_map[job.dedupe_key] = job

    prioritized = sorted(
        unique_jobs_map.values(),
        key=lambda j: (0 if is_india_location(j.location) else 1),
    )
    eligible_jobs = prioritized[:max_jobs]
    serialized_jobs = [job.model_dump(mode="json") for job in eligible_jobs]

    await runtime.agent_repo.log_step(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        "completed",
        f"Discovered {len(serialized_jobs)} unique eligible jobs (cap {max_jobs}).",
        {"source_results": source_results},
    )
    await runtime.agent_repo.save_checkpoint(
        runtime.conn,
        runtime.task_id,
        runtime.user_id,
        agent_name,
        {"unique_jobs_count": len(serialized_jobs), "source_results": source_results},
    )

    return {
        "source_results": source_results,
        "discovered_jobs": serialized_jobs,
        "errors": errors,
    }