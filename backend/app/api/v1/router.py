from fastapi import APIRouter

from app.api.v1.endpoints import (
    applications,
    approvals,
    auth,
    health,
    jobs,
    matches,
    profile,
    resumes,
    studio,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(resumes.router)
api_router.include_router(jobs.router)
api_router.include_router(matches.router)
api_router.include_router(studio.router)
api_router.include_router(applications.router)
api_router.include_router(approvals.router)