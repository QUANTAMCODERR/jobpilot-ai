# JobPilot AI — LangGraph 6-Agent Workflow

Implemented in `backend/app/workflows/daily_pipeline.py` and `backend/app/agents/`.

## Orchestration Graph

```text
START
  |
  v
resume_agent
  |-- (automation paused) ----------> tracking_agent --> END
  |-- (active)
        v
  job_search_agent (independent adapters, dedupe, max 20/day)
        v
  matching_agent (0.35S + 0.25E + 0.20R + 0.10Q + 0.10L >= 70%)
        |-- (0 recommended jobs) ---> tracking_agent --> END
        |-- (recommended jobs > 0)
              v
        resume_studio_agent (factual tailoring + cover letters)
              v
        application_agent (stages into pending_approval — NEVER auto-submits)
              v
        tracking_agent (persists summary & notification) --> END
```

## Non-Blocking Execution
- `POST /api/v1/agents/run` inserts an `agent_tasks` row in PostgreSQL (`status='queued'`) and returns `202 Accepted` immediately.
- If `REDIS_URL` is configured, tasks are queued in **ARQ + Redis** (`python -m arq app.workers.worker.WorkerSettings`).
- If Redis is unavailable in single-service free-tier deployments, FastAPI `BackgroundTasks` runs the workflow asynchronously while PostgreSQL remains the source of truth for task state, checkpoints, and logs.