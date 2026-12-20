from collections.abc import AsyncGenerator
import asyncpg
from fastapi import HTTPException, Request, status

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def create_db_pool(settings: Settings) -> asyncpg.Pool | None:
    if not settings.DATABASE_URL:
        logger.warning("DATABASE_URL is not configured; skipping DB pool creation.")
        return None

    pool = await asyncpg.create_pool(
        dsn=settings.DATABASE_URL,
        min_size=settings.DB_POOL_MIN_SIZE,
        max_size=settings.DB_POOL_MAX_SIZE,
        ssl="require",
        statement_cache_size=0,
    )
    logger.info("PostgreSQL asyncpg connection pool initialized.")
    return pool


async def close_db_pool(pool: asyncpg.Pool | None) -> None:
    if pool is not None:
        await pool.close()
        logger.info("PostgreSQL asyncpg connection pool closed.")


async def get_db_connection(
    request: Request,
) -> AsyncGenerator[asyncpg.Connection, None]:
    pool: asyncpg.Pool | None = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection pool is not available.",
        )

    async with pool.acquire() as connection:
        yield connection