import asyncio
from uuid import UUID
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.database.pool import get_db_connection
from app.integrations.job_sources.adzuna import AdzunaIndiaJobAdapter
from app.integrations.job_sources.arbeitnow import ArbeitnowJobAdapter
from app.integrations.job_sources.base import NormalizedJobRecord, SourceFetchResult
from app.integrations.job_sources.google_search import GoogleJobsSearchAdapter
from app.integrations.job_sources.jobicy import JobicyJobAdapter
from app.integrations.job_sources.normalizer import (
    build_dedupe_key,
    extract_jd_skills_and_experience,
    is_india_location,
)
from app.integrations.job_sources.remoteok import RemoteOKJobAdapter
from app.integrations.job_sources.remotive import RemotiveJobAdapter
from app.repositories.job_repository import JobRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.resume_repository import ResumeRepository
from app.schemas.jobs import (
    DiscoveryRunResponse,
    JobDetailResponse,
    JobDiscoveryRequest,
    JobMatchItem,
    ManualJobImportRequest,
    SearchRunResponse,
)
from app.services.matching_service import calculate_job_match

router = APIRouter(prefix="/jobs", tags=["Jobs"])
job_repo = JobRepository()
profile_repo = ProfileRepository()
resume_repo = ResumeRepository()


def _parse_uuid(value: str, label: str = "identifier") -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}.",
        ) from exc


def get_active_adapters() -> list:
    return [
        GoogleJobsSearchAdapter(),
        AdzunaIndiaJobAdapter(),
        JobicyJobAdapter(),
        RemotiveJobAdapter(),
        RemoteOKJobAdapter(),
        ArbeitnowJobAdapter(),
    ]


def _location_priority_key(
    job: NormalizedJobRecord,
    preferred_city: str | None,
) -> tuple[int, int]:
    loc_lower = (job.location or "").lower()
    city_hit = (
        0
        if preferred_city and preferred_city.lower() in loc_lower
        else 1
    )
    india_hit = 0 if is_india_location(job.location) else 1
    return (city_hit, india_hit)


@router.post("/discover", response_model=DiscoveryRunResponse)
async def run_job_discovery(
    payload: JobDiscoveryRequest | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> DiscoveryRunResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    req = payload or JobDiscoveryRequest()

    user_profile = await profile_repo.get_by_user_id(conn, user_uuid)
    career_profile = await resume_repo.get_career_profile(conn, user_uuid)

    target_roles = req.roles or (
        user_profile.target_roles
        if user_profile
        else ["Frontend Developer", "MERN Stack Developer", "React Developer"]
    )
    target_locations = req.locations or (
        user_profile.target_locations if user_profile else ["India", "Remote"]
    )
    preferred_city = (
        user_profile.location.split(",")[0].strip()
        if user_profile and user_profile.location
        else None
    )
    max_jobs = min(req.max_jobs, settings.DAILY_MAX_JOBS)

    adapters = get_active_adapters()
    sources_queried = [a.source_name for a in adapters]

    run_id = await job_repo.create_search_run(
        conn=conn,
        user_id=user_uuid,
        trigger_type="manual",
        target_roles=target_roles,
        target_locations=target_locations,
        sources_queried=sources_queried,
    )

    raw_results = await asyncio.gather(
        *[
            adapter.fetch_jobs(target_roles, target_locations, settings)
            for adapter in adapters
        ],
        return_exceptions=True,
    )

    source_results: dict[str, dict] = {}
    unique_jobs_map: dict[str, NormalizedJobRecord] = {}
    total_fetched = 0
    had_error = False
    had_ok = False

    for adapter, res in zip(adapters, raw_results):
        if isinstance(res, Exception):
            had_error = True
            source_results[adapter.source_name] = {
                "status": "error",
                "fetched_count": 0,
                "eligible_count": 0,
                "error": str(res),
            }
            continue

        assert isinstance(res, SourceFetchResult)
        if res.status == "ok":
            had_ok = True
        elif res.status == "error":
            had_error = True

        total_fetched += res.fetched_count
        source_results[res.source_name] = {
            "status": res.status,
            "fetched_count": res.fetched_count,
            "eligible_count": len(res.jobs),
            "error": res.error_message,
        }
        for job in res.jobs:
            if job.dedupe_key not in unique_jobs_map:
                unique_jobs_map[job.dedupe_key] = job

    prioritized = sorted(
        unique_jobs_map.values(),
        key=lambda j: _location_priority_key(j, preferred_city),
    )
    eligible_jobs = prioritized[:max_jobs]
    recommended_count = 0

    for job in eligible_jobs:
        job_id = await job_repo.upsert_job(conn, job)
        breakdown = calculate_job_match(
            job=job,
            career_profile=career_profile,
            candidate_yoe_fallback=(
                user_profile.years_of_experience if user_profile else None
            ),
            candidate_headline_fallback=(
                user_profile.headline if user_profile else None
            ),
            target_roles=target_roles,
            target_locations=target_locations,
            min_threshold=settings.MIN_MATCH_SCORE,
        )
        if breakdown.is_recommended:
            recommended_count += 1
        await job_repo.upsert_job_match(
            conn=conn,
            user_id=user_uuid,
            job_id=job_id,
            search_run_id=run_id,
            breakdown=breakdown,
        )

    final_status = "completed"
    if had_error and had_ok:
        final_status = "partial"
    elif had_error and not had_ok:
        final_status = "failed"

    completed_run = await job_repo.complete_search_run(
        conn=conn,
        run_id=run_id,
        user_id=user_uuid,
        status=final_status,
        source_results=source_results,
        total_fetched=total_fetched,
        unique_processed=len(eligible_jobs),
        recommended_count=recommended_count,
    )

    matches = await job_repo.list_matches(conn, user_uuid, limit=50)
    return DiscoveryRunResponse(search_run=completed_run, matches=matches)


@router.post(
    "/manual",
    response_model=JobMatchItem,
    status_code=status.HTTP_201_CREATED,
)
async def import_manual_job(
    payload: ManualJobImportRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
    settings: Settings = Depends(get_settings),
) -> JobMatchItem:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    user_profile = await profile_repo.get_by_user_id(conn, user_uuid)
    career_profile = await resume_repo.get_career_profile(conn, user_uuid)

    skills, min_exp, max_exp = extract_jd_skills_and_experience(
        payload.title, payload.description
    )
    normalized = NormalizedJobRecord(
        source_name="manual",
        external_id=None,
        dedupe_key=build_dedupe_key(
            payload.title, payload.company, payload.application_url
        ),
        title=payload.title.strip(),
        company=payload.company.strip(),
        description=payload.description.strip(),
        required_skills=skills,
        min_experience=min_exp,
        max_experience=max_exp,
        location=payload.location,
        is_remote=payload.is_remote,
        salary_text=payload.salary_text,
        employment_type=payload.employment_type,
        application_url=payload.application_url,
    )

    target_roles = (
        user_profile.target_roles
        if user_profile
        else ["Frontend Developer", "MERN Stack Developer", "React Developer"]
    )
    target_locations = (
        user_profile.target_locations if user_profile else ["India", "Remote"]
    )

    job_id = await job_repo.upsert_job(conn, normalized)
    breakdown = calculate_job_match(
        job=normalized,
        career_profile=career_profile,
        candidate_yoe_fallback=(
            user_profile.years_of_experience if user_profile else None
        ),
        candidate_headline_fallback=(
            user_profile.headline if user_profile else None
        ),
        target_roles=target_roles,
        target_locations=target_locations,
        min_threshold=settings.MIN_MATCH_SCORE,
    )
    await job_repo.upsert_job_match(
        conn=conn,
        user_id=user_uuid,
        job_id=job_id,
        search_run_id=None,
        breakdown=breakdown,
    )
    detail = await job_repo.get_match_detail(conn, user_uuid, job_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve imported job.",
        )
    return JobMatchItem(**detail.model_dump(exclude={"description"}))


@router.get("", response_model=list[JobMatchItem])
async def list_discovered_jobs(
    q: str | None = Query(default=None, max_length=100),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[JobMatchItem]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await job_repo.list_matches(
        conn=conn,
        user_id=user_uuid,
        recommended_only=False,
        status_filter=status_filter,
        search_query=q,
    )


@router.get("/runs", response_model=list[SearchRunResponse])
async def list_search_runs(
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> list[SearchRunResponse]:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    return await job_repo.list_recent_runs(conn, user_uuid)


@router.get("/{job_id}", response_model=JobDetailResponse)
async def get_job_detail(
    job_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> JobDetailResponse:
    user_uuid = _parse_uuid(current_user.id, "user ID")
    job_uuid = _parse_uuid(job_id, "job ID")
    detail = await job_repo.get_match_detail(conn, user_uuid, job_uuid)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )
    return detail