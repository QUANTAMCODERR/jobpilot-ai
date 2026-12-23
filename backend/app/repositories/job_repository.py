import json
from typing import Any
from uuid import UUID
import asyncpg

from app.integrations.job_sources.base import NormalizedJobRecord
from app.schemas.jobs import (
    EditableMatchStatus,
    JobDetailResponse,
    JobMatchItem,
    SearchRunResponse,
)
from app.services.matching_service import MatchScoreBreakdown


def _record_to_match_item(r: asyncpg.Record) -> JobMatchItem:
    weights_raw = r["weights_used"]
    weights_dict = (
        json.loads(weights_raw) if isinstance(weights_raw, str) else dict(weights_raw)
    )
    return JobMatchItem(
        match_id=str(r["match_id"]),
        job_id=str(r["job_id"]),
        source_name=r["source_name"],
        title=r["title"],
        company=r["company"],
        location=r["location"],
        is_remote=r["is_remote"],
        salary_text=r["salary_text"],
        employment_type=r["employment_type"],
        application_url=r["application_url"],
        published_at=r["published_at"],
        required_skills=list(r["required_skills"]),
        min_experience=(
            float(r["min_experience"]) if r["min_experience"] is not None else None
        ),
        max_experience=(
            float(r["max_experience"]) if r["max_experience"] is not None else None
        ),
        skills_score=float(r["skills_score"]),
        experience_score=float(r["experience_score"]),
        role_score=float(r["role_score"]),
        education_score=float(r["education_score"]),
        location_score=float(r["location_score"]),
        total_score=float(r["total_score"]),
        weights_used=weights_dict,
        matched_skills=list(r["matched_skills"]),
        missing_skills=list(r["missing_skills"]),
        unknown_factors=list(r["unknown_factors"]),
        match_explanation=r["match_explanation"],
        is_recommended=r["is_recommended"],
        status=r["status"],
        created_at=r["created_at"],
    )


def _record_to_search_run(r: asyncpg.Record) -> SearchRunResponse:
    sr_raw = r["source_results"]
    sr_dict = json.loads(sr_raw) if isinstance(sr_raw, str) else dict(sr_raw)
    return SearchRunResponse(
        id=str(r["id"]),
        trigger_type=r["trigger_type"],
        status=r["status"],
        target_roles=list(r["target_roles"]),
        target_locations=list(r["target_locations"]),
        sources_queried=list(r["sources_queried"]),
        source_results=sr_dict,
        total_fetched=r["total_fetched"],
        unique_processed=r["unique_processed"],
        recommended_count=r["recommended_count"],
        started_at=r["started_at"],
        completed_at=r["completed_at"],
    )


class JobRepository:
    async def create_search_run(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        trigger_type: str,
        target_roles: list[str],
        target_locations: list[str],
        sources_queried: list[str],
    ) -> UUID:
        run_id = await conn.fetchval(
            """
            INSERT INTO public.search_runs (
                user_id, trigger_type, status, target_roles,
                target_locations, sources_queried
            )
            VALUES ($1, $2, 'running', $3, $4, $5)
            RETURNING id
            """,
            user_id,
            trigger_type,
            target_roles,
            target_locations,
            sources_queried,
        )
        if run_id is None:
            raise RuntimeError("Failed to create search run.")
        return run_id

    async def complete_search_run(
        self,
        conn: asyncpg.Connection,
        run_id: UUID,
        user_id: UUID,
        status: str,
        source_results: dict[str, Any],
        total_fetched: int,
        unique_processed: int,
        recommended_count: int,
        error_message: str | None = None,
    ) -> SearchRunResponse:
        row = await conn.fetchrow(
            """
            UPDATE public.search_runs
            SET status = $3,
                source_results = $4::jsonb,
                total_fetched = $5,
                unique_processed = $6,
                recommended_count = $7,
                error_message = $8,
                completed_at = NOW()
            WHERE id = $1 AND user_id = $2
            RETURNING *
            """,
            run_id,
            user_id,
            status,
            json.dumps(source_results),
            total_fetched,
            unique_processed,
            recommended_count,
            error_message,
        )
        if row is None:
            raise RuntimeError("Failed to complete search run.")
        return _record_to_search_run(row)

    async def upsert_job(
        self,
        conn: asyncpg.Connection,
        job: NormalizedJobRecord,
    ) -> UUID:
        job_id = await conn.fetchval(
            """
            INSERT INTO public.jobs (
                source_name, external_id, dedupe_key, title, company,
                description, required_skills, preferred_skills,
                min_experience, max_experience, location, is_remote,
                salary_text, employment_type, application_url,
                published_at, expires_at, is_expired, is_valid_url, raw_payload
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                $11, $12, $13, $14, $15, $16, $17, $18, $19, $20::jsonb
            )
            ON CONFLICT (dedupe_key) DO UPDATE SET
                description = EXCLUDED.description,
                location = EXCLUDED.location,
                required_skills = EXCLUDED.required_skills,
                min_experience = COALESCE(EXCLUDED.min_experience, public.jobs.min_experience),
                max_experience = COALESCE(EXCLUDED.max_experience, public.jobs.max_experience),
                salary_text = COALESCE(EXCLUDED.salary_text, public.jobs.salary_text),
                is_expired = EXCLUDED.is_expired
            RETURNING id
            """,
            job.source_name,
            job.external_id,
            job.dedupe_key,
            job.title,
            job.company,
            job.description,
            job.required_skills,
            job.preferred_skills,
            job.min_experience,
            job.max_experience,
            job.location,
            job.is_remote,
            job.salary_text,
            job.employment_type,
            job.application_url,
            job.published_at,
            job.expires_at,
            job.is_expired,
            job.is_valid_url,
            json.dumps(job.raw_payload),
        )
        if job_id is None:
            raise RuntimeError("Failed to upsert job.")

        if job.required_skills:
            await conn.executemany(
                """
                INSERT INTO public.job_skills (job_id, skill_name, is_required)
                VALUES ($1, $2, TRUE)
                ON CONFLICT (job_id, skill_name) DO NOTHING
                """,
                [(job_id, s) for s in job.required_skills],
            )
        return job_id

    async def upsert_job_match(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
        search_run_id: UUID | None,
        breakdown: MatchScoreBreakdown,
    ) -> UUID:
        match_id = await conn.fetchval(
            """
            INSERT INTO public.job_matches (
                user_id, job_id, search_run_id,
                skills_score, experience_score, role_score,
                education_score, location_score, total_score,
                weights_used, matched_skills, missing_skills,
                unknown_factors, match_explanation, is_recommended
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9,
                $10::jsonb, $11, $12, $13, $14, $15
            )
            ON CONFLICT (user_id, job_id) DO UPDATE SET
                search_run_id = COALESCE(EXCLUDED.search_run_id, public.job_matches.search_run_id),
                skills_score = EXCLUDED.skills_score,
                experience_score = EXCLUDED.experience_score,
                role_score = EXCLUDED.role_score,
                education_score = EXCLUDED.education_score,
                location_score = EXCLUDED.location_score,
                total_score = EXCLUDED.total_score,
                weights_used = EXCLUDED.weights_used,
                matched_skills = EXCLUDED.matched_skills,
                missing_skills = EXCLUDED.missing_skills,
                unknown_factors = EXCLUDED.unknown_factors,
                match_explanation = EXCLUDED.match_explanation,
                is_recommended = EXCLUDED.is_recommended
            RETURNING id
            """,
            user_id,
            job_id,
            search_run_id,
            breakdown.skills_score,
            breakdown.experience_score,
            breakdown.role_score,
            breakdown.education_score,
            breakdown.location_score,
            breakdown.total_score,
            json.dumps(breakdown.weights_used),
            breakdown.matched_skills,
            breakdown.missing_skills,
            breakdown.unknown_factors,
            breakdown.match_explanation,
            breakdown.is_recommended,
        )
        if match_id is None:
            raise RuntimeError("Failed to upsert job match.")
        return match_id

    async def list_matches(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        recommended_only: bool = False,
        status_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 50,
    ) -> list[JobMatchItem]:
        conditions = ["jm.user_id = $1", "j.is_expired = FALSE", "j.is_valid_url = TRUE"]
        params: list[Any] = [user_id]
        idx = 2

        if recommended_only:
            conditions.append("jm.is_recommended = TRUE")
            conditions.append("jm.status != 'dismissed'")

        if status_filter:
            conditions.append(f"jm.status = ${idx}")
            params.append(status_filter)
            idx += 1

        if search_query:
            conditions.append(f"(j.title ILIKE ${idx} OR j.company ILIKE ${idx})")
            params.append(f"%{search_query.strip()}%")
            idx += 1

        params.append(limit)
        limit_param = f"${idx}"

        query = f"""
            SELECT
                jm.id AS match_id,
                j.id AS job_id,
                j.source_name,
                j.title,
                j.company,
                j.location,
                j.is_remote,
                j.salary_text,
                j.employment_type,
                j.application_url,
                j.published_at,
                j.required_skills,
                j.min_experience,
                j.max_experience,
                jm.skills_score,
                jm.experience_score,
                jm.role_score,
                jm.education_score,
                jm.location_score,
                jm.total_score,
                jm.weights_used,
                jm.matched_skills,
                jm.missing_skills,
                jm.unknown_factors,
                jm.match_explanation,
                jm.is_recommended,
                jm.status,
                jm.created_at
            FROM public.job_matches jm
            JOIN public.jobs j ON j.id = jm.job_id
            WHERE {" AND ".join(conditions)}
            ORDER BY jm.total_score DESC, jm.created_at DESC
            LIMIT {limit_param}
        """
        rows = await conn.fetch(query, *params)
        return [_record_to_match_item(r) for r in rows]

    async def get_match_detail(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
    ) -> JobDetailResponse | None:
        row = await conn.fetchrow(
            """
            SELECT
                jm.id AS match_id,
                j.id AS job_id,
                j.source_name,
                j.title,
                j.company,
                j.description,
                j.location,
                j.is_remote,
                j.salary_text,
                j.employment_type,
                j.application_url,
                j.published_at,
                j.required_skills,
                j.min_experience,
                j.max_experience,
                jm.skills_score,
                jm.experience_score,
                jm.role_score,
                jm.education_score,
                jm.location_score,
                jm.total_score,
                jm.weights_used,
                jm.matched_skills,
                jm.missing_skills,
                jm.unknown_factors,
                jm.match_explanation,
                jm.is_recommended,
                jm.status,
                jm.created_at
            FROM public.job_matches jm
            JOIN public.jobs j ON j.id = jm.job_id
            WHERE jm.user_id = $1 AND jm.job_id = $2
            """,
            user_id,
            job_id,
        )
        if row is None:
            return None
        base = _record_to_match_item(row)
        return JobDetailResponse(description=row["description"], **base.model_dump())

    async def update_match_status(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
        status: EditableMatchStatus,
    ) -> JobMatchItem | None:
        updated_job_id = await conn.fetchval(
            """
            UPDATE public.job_matches
            SET status = $3
            WHERE user_id = $1 AND job_id = $2
            RETURNING job_id
            """,
            user_id,
            job_id,
            status,
        )
        if updated_job_id is None:
            return None
        detail = await self.get_match_detail(conn, user_id, job_id)
        if detail is None:
            return None
        return JobMatchItem(**detail.model_dump(exclude={"description"}))

    async def list_recent_runs(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        limit: int = 10,
    ) -> list[SearchRunResponse]:
        rows = await conn.fetch(
            """
            SELECT *
            FROM public.search_runs
            WHERE user_id = $1
            ORDER BY started_at DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )
        return [_record_to_search_run(r) for r in rows]