import json
from uuid import UUID
import asyncpg

from app.schemas.studio import (
    CoverLetterResponse,
    CoverLetterUpdateRequest,
    TailoredExperienceItem,
    TailoredProjectItem,
    TailoredResumeResponse,
    TailoredResumeUpdateRequest,
)


def _record_to_tailored_resume(r: asyncpg.Record) -> TailoredResumeResponse:
    raw_exp = r["tailored_experience"]
    exp_list = json.loads(raw_exp) if isinstance(raw_exp, str) else list(raw_exp)
    raw_proj = r["tailored_projects"]
    proj_list = json.loads(raw_proj) if isinstance(raw_proj, str) else list(raw_proj)

    return TailoredResumeResponse(
        id=str(r["id"]),
        user_id=str(r["user_id"]),
        job_id=str(r["job_id"]),
        career_profile_id=(
            str(r["career_profile_id"]) if r["career_profile_id"] else None
        ),
        headline=r["headline"],
        tailored_summary=r["tailored_summary"],
        highlighted_skills=list(r["highlighted_skills"]),
        tailored_experience=[TailoredExperienceItem(**item) for item in exp_list],
        tailored_projects=[TailoredProjectItem(**item) for item in proj_list],
        ats_keywords_matched=list(r["ats_keywords_matched"]),
        generation_method=r["generation_method"],
        is_user_approved=r["is_user_approved"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
    )


def _record_to_cover_letter(r: asyncpg.Record) -> CoverLetterResponse:
    return CoverLetterResponse(
        id=str(r["id"]),
        user_id=str(r["user_id"]),
        job_id=str(r["job_id"]),
        tailored_resume_id=(
            str(r["tailored_resume_id"]) if r["tailored_resume_id"] else None
        ),
        subject_line=r["subject_line"],
        content=r["content"],
        generation_method=r["generation_method"],
        is_user_approved=r["is_user_approved"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
    )


class StudioRepository:
    async def upsert_tailored_resume(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
        career_profile_id: UUID | None,
        headline: str | None,
        tailored_summary: str | None,
        highlighted_skills: list[str],
        tailored_experience: list[TailoredExperienceItem],
        tailored_projects: list[TailoredProjectItem],
        ats_keywords_matched: list[str],
        generation_method: str,
        is_user_approved: bool,
    ) -> TailoredResumeResponse:
        row = await conn.fetchrow(
            """
            INSERT INTO public.tailored_resumes (
                user_id, job_id, career_profile_id, headline,
                tailored_summary, highlighted_skills, tailored_experience,
                tailored_projects, ats_keywords_matched, generation_method,
                is_user_approved
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9, $10, $11)
            ON CONFLICT (user_id, job_id) DO UPDATE SET
                career_profile_id = EXCLUDED.career_profile_id,
                headline = EXCLUDED.headline,
                tailored_summary = EXCLUDED.tailored_summary,
                highlighted_skills = EXCLUDED.highlighted_skills,
                tailored_experience = EXCLUDED.tailored_experience,
                tailored_projects = EXCLUDED.tailored_projects,
                ats_keywords_matched = EXCLUDED.ats_keywords_matched,
                generation_method = EXCLUDED.generation_method,
                is_user_approved = EXCLUDED.is_user_approved
            RETURNING *
            """,
            user_id,
            job_id,
            career_profile_id,
            headline,
            tailored_summary,
            highlighted_skills,
            json.dumps([e.model_dump() for e in tailored_experience]),
            json.dumps([p.model_dump() for p in tailored_projects]),
            ats_keywords_matched,
            generation_method,
            is_user_approved,
        )
        if row is None:
            raise RuntimeError("Failed to save tailored resume.")
        return _record_to_tailored_resume(row)

    async def upsert_cover_letter(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
        tailored_resume_id: UUID | None,
        subject_line: str | None,
        content: str,
        generation_method: str,
        is_user_approved: bool,
    ) -> CoverLetterResponse:
        row = await conn.fetchrow(
            """
            INSERT INTO public.cover_letters (
                user_id, job_id, tailored_resume_id, subject_line,
                content, generation_method, is_user_approved
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (user_id, job_id) DO UPDATE SET
                tailored_resume_id = COALESCE(EXCLUDED.tailored_resume_id, public.cover_letters.tailored_resume_id),
                subject_line = EXCLUDED.subject_line,
                content = EXCLUDED.content,
                generation_method = EXCLUDED.generation_method,
                is_user_approved = EXCLUDED.is_user_approved
            RETURNING *
            """,
            user_id,
            job_id,
            tailored_resume_id,
            subject_line,
            content,
            generation_method,
            is_user_approved,
        )
        if row is None:
            raise RuntimeError("Failed to save cover letter.")
        return _record_to_cover_letter(row)

    async def get_tailored_resume(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
    ) -> TailoredResumeResponse | None:
        row = await conn.fetchrow(
            "SELECT * FROM public.tailored_resumes WHERE user_id = $1 AND job_id = $2",
            user_id,
            job_id,
        )
        return _record_to_tailored_resume(row) if row else None

    async def get_cover_letter(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
    ) -> CoverLetterResponse | None:
        row = await conn.fetchrow(
            "SELECT * FROM public.cover_letters WHERE user_id = $1 AND job_id = $2",
            user_id,
            job_id,
        )
        return _record_to_cover_letter(row) if row else None

    async def update_tailored_resume(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
        payload: TailoredResumeUpdateRequest,
    ) -> TailoredResumeResponse | None:
        row = await conn.fetchrow(
            """
            UPDATE public.tailored_resumes
            SET headline = $3,
                tailored_summary = $4,
                highlighted_skills = $5,
                tailored_experience = $6::jsonb,
                tailored_projects = $7::jsonb,
                is_user_approved = $8
            WHERE user_id = $1 AND job_id = $2
            RETURNING *
            """,
            user_id,
            job_id,
            payload.headline,
            payload.tailored_summary,
            payload.highlighted_skills,
            json.dumps([e.model_dump() for e in payload.tailored_experience]),
            json.dumps([p.model_dump() for p in payload.tailored_projects]),
            payload.is_user_approved,
        )
        return _record_to_tailored_resume(row) if row else None

    async def update_cover_letter(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        job_id: UUID,
        payload: CoverLetterUpdateRequest,
    ) -> CoverLetterResponse | None:
        row = await conn.fetchrow(
            """
            UPDATE public.cover_letters
            SET subject_line = $3,
                content = $4,
                is_user_approved = $5
            WHERE user_id = $1 AND job_id = $2
            RETURNING *
            """,
            user_id,
            job_id,
            payload.subject_line,
            payload.content,
            payload.is_user_approved,
        )
        return _record_to_cover_letter(row) if row else None