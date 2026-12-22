from typing import Any
from uuid import UUID
from arq import create_pool
from arq.connections import RedisSettings
import asyncpg
from fastapi import BackgroundTasks

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.database.pool import close_db_pool, create_db_pool
from app.workflows.daily_pipeline import execute_pipeline_from_pool

logger = get_logger(__name__)


async def run_daily_pipeline_task(
    ctx: dict[str, Any],
    user_id_str: str,
    task_id_str: str,
    input_payload: dict[str, Any],
) -> None:
    pool: asyncpg.Pool | None = ctx.get("db_pool")
    settings: Settings = ctx.get("settings") or get_settings()
    if pool is None:
        raise RuntimeError("Worker DB pool is not initialized.")

    await execute_pipeline_from_pool(
        pool=pool,
        settings=settings,
        user_id=UUID(user_id_str),
        task_id=UUID(task_id_str),
        input_payload=input_payload,
    )


async def worker_startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    ctx["settings"] = settings
    ctx["db_pool"] = await create_db_pool(settings)
    logger.info("ARQ worker started.")


async def worker_shutdown(ctx: dict[str, Any]) -> None:
    await close_db_pool(ctx.get("db_pool"))
    logger.info("ARQ worker stopped.")


def _build_redis_settings() -> RedisSettings:
    settings = get_settings()
    if settings.REDIS_URL:
        return RedisSettings.from_dsn(settings.REDIS_URL)
    return RedisSettings()


class WorkerSettings:
    functions = [run_daily_pipeline_task]
    on_startup = worker_startup
    on_shutdown = worker_shutdown
    redis_settings = _build_redis_settings()
    max_jobs = 5
    job_timeout = 300


async def enqueue_daily_pipeline(
    background_tasks: BackgroundTasks,
    pool: asyncpg.Pool,
    settings: Settings,
    user_id: UUID,
    task_id: UUID,
    input_payload: dict[str, Any],
) -> str:
    if settings.REDIS_URL:
        try:
            redis_pool = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
            try:
                await redis_pool.enqueue_job(
                    "run_daily_pipeline_task",
                    str(user_id),
                    str(task_id),
                    input_payload,
                )
                return "arq_redis"
            finally:
                await redis_pool.aclose()
        except Exception as exc:
            logger.warning(
                "Redis/ARQ unavailable (%s); falling back to FastAPI BackgroundTasks.",
                exc,
            )

    background_tasks.add_task(
        execute_pipeline_from_pool,
        pool,
        settings,
        user_id,
        task_id,
        input_payload,
    )
    return "background_tasks"