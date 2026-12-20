from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.database.pool import close_db_pool, create_db_pool
from app.schemas.health import HealthResponse

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.db_pool = await create_db_pool(settings)
    try:
        yield
    finally:
        await close_db_pool(getattr(app.state, "db_pool", None))


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        description="Modular monolith backend for JobPilot AI.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/", response_model=HealthResponse, tags=["Root"])
    def root() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=settings.APP_NAME,
            environment=settings.APP_ENV,
            version="v1",
        )

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def root_health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=settings.APP_NAME,
            environment=settings.APP_ENV,
            version="v1",
        )

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    logger.info("FastAPI application initialized (env=%s)", settings.APP_ENV)
    return app


app = create_app()