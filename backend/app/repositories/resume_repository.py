from uuid import UUID
import asyncpg

from app.schemas.resume import (
    CareerProfileData,
    CareerProfileResponse,
    EducationItem,
    ExperienceItem,
    ProjectItem,
    ResumeResponse,
    SkillItem,
)

RESUME_COLUMNS = """
    id,
    file_name,
    file_type,
    file_size_bytes,
    parse_status,
    parse_error,
    is_active,
    created_at,
    updated_at
"""


def _record_to_resume(record: asyncpg.Record) -> ResumeResponse:
    return ResumeResponse(
        id=str(record["id"]),
        file_name=record["file_name"],
        file_type=record["file_type"],
        file_size_bytes=record["file_size_bytes"],
        parse_status=record["parse_status"],
        parse_error=record["parse_error"],
        is_active=record["is_active"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
    )


class ResumeRepository:
    async def create_resume(
        self,
        conn: asyncpg.Connection,
        resume_id: UUID,
        user_id: UUID,
        file_name: str,
        file_type: str,
        mime_type: str,
        file_size_bytes: int,
        storage_bucket: str,
        storage_path: str,
        raw_text: str,
    ) -> ResumeResponse:
        async with conn.transaction():
            await conn.execute(
                "UPDATE public.resumes SET is_active = FALSE WHERE user_id = $1",
                user_id,
            )
            record = await conn.fetchrow(
                f"""
                INSERT INTO public.resumes (
                    id, user_id, file_name, file_type, mime_type,
                    file_size_bytes, storage_bucket, storage_path,
                    raw_text, parse_status, is_active
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'parsed', TRUE)
                RETURNING {RESUME_COLUMNS}
                """,
                resume_id,
                user_id,
                file_name,
                file_type,
                mime_type,
                file_size_bytes,
                storage_bucket,
                storage_path,
                raw_text,
            )
        if record is None:
            raise RuntimeError("Failed to persist resume record.")
        return _record_to_resume(record)

    async def list_resumes(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
    ) -> list[ResumeResponse]:
        records = await conn.fetch(
            f"""
            SELECT {RESUME_COLUMNS}
            FROM public.resumes
            WHERE user_id = $1
            ORDER BY created_at DESC
            """,
            user_id,
        )
        return [_record_to_resume(r) for r in records]

    async def get_resume_storage_path(
        self,
        conn: asyncpg.Connection,
        resume_id: UUID,
        user_id: UUID,
    ) -> str | None:
        return await conn.fetchval(
            """
            SELECT storage_path
            FROM public.resumes
            WHERE id = $1 AND user_id = $2
            """,
            resume_id,
            user_id,
        )

    async def delete_resume(
        self,
        conn: asyncpg.Connection,
        resume_id: UUID,
        user_id: UUID,
    ) -> str | None:
        storage_path = await conn.fetchval(
            """
            DELETE FROM public.resumes
            WHERE id = $1 AND user_id = $2
            RETURNING storage_path
            """,
            resume_id,
            user_id,
        )
        return storage_path

    async def upsert_career_profile(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        data: CareerProfileData,
        source_resume_id: UUID | None,
        is_user_verified: bool,
    ) -> CareerProfileResponse:
        async with conn.transaction():
            if source_resume_id is not None:
                profile_row = await conn.fetchrow(
                    """
                    INSERT INTO public.career_profiles (
                        user_id, source_resume_id, full_name, email, phone,
                        location, headline, summary, years_of_experience,
                        technologies, certifications, linkedin_url,
                        github_url, portfolio_url, is_user_verified
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9,
                        $10, $11, $12, $13, $14, $15
                    )
                    ON CONFLICT (user_id) DO UPDATE SET
                        source_resume_id = EXCLUDED.source_resume_id,
                        full_name = EXCLUDED.full_name,
                        email = EXCLUDED.email,
                        phone = EXCLUDED.phone,
                        location = EXCLUDED.location,
                        headline = EXCLUDED.headline,
                        summary = EXCLUDED.summary,
                        years_of_experience = EXCLUDED.years_of_experience,
                        technologies = EXCLUDED.technologies,
                        certifications = EXCLUDED.certifications,
                        linkedin_url = EXCLUDED.linkedin_url,
                        github_url = EXCLUDED.github_url,
                        portfolio_url = EXCLUDED.portfolio_url,
                        is_user_verified = EXCLUDED.is_user_verified
                    RETURNING *
                    """,
                    user_id,
                    source_resume_id,
                    data.full_name,
                    data.email,
                    data.phone,
                    data.location,
                    data.headline,
                    data.summary,
                    data.years_of_experience,
                    data.technologies,
                    data.certifications,
                    data.linkedin_url,
                    data.github_url,
                    data.portfolio_url,
                    is_user_verified,
                )
            else:
                profile_row = await conn.fetchrow(
                    """
                    INSERT INTO public.career_profiles (
                        user_id, full_name, email, phone,
                        location, headline, summary, years_of_experience,
                        technologies, certifications, linkedin_url,
                        github_url, portfolio_url, is_user_verified
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8,
                        $9, $10, $11, $12, $13, $14
                    )
                    ON CONFLICT (user_id) DO UPDATE SET
                        full_name = EXCLUDED.full_name,
                        email = EXCLUDED.email,
                        phone = EXCLUDED.phone,
                        location = EXCLUDED.location,
                        headline = EXCLUDED.headline,
                        summary = EXCLUDED.summary,
                        years_of_experience = EXCLUDED.years_of_experience,
                        technologies = EXCLUDED.technologies,
                        certifications = EXCLUDED.certifications,
                        linkedin_url = EXCLUDED.linkedin_url,
                        github_url = EXCLUDED.github_url,
                        portfolio_url = EXCLUDED.portfolio_url,
                        is_user_verified = EXCLUDED.is_user_verified
                    RETURNING *
                    """,
                    user_id,
                    data.full_name,
                    data.email,
                    data.phone,
                    data.location,
                    data.headline,
                    data.summary,
                    data.years_of_experience,
                    data.technologies,
                    data.certifications,
                    data.linkedin_url,
                    data.github_url,
                    data.portfolio_url,
                    is_user_verified,
                )

            if profile_row is None:
                raise RuntimeError("Failed to persist career profile.")

            profile_id: UUID = profile_row["id"]

            await conn.execute(
                "DELETE FROM public.resume_skills WHERE career_profile_id = $1 AND user_id = $2",
                profile_id,
                user_id,
            )
            await conn.execute(
                "DELETE FROM public.resume_experience WHERE career_profile_id = $1 AND user_id = $2",
                profile_id,
                user_id,
            )
            await conn.execute(
                "DELETE FROM public.resume_projects WHERE career_profile_id = $1 AND user_id = $2",
                profile_id,
                user_id,
            )
            await conn.execute(
                "DELETE FROM public.resume_education WHERE career_profile_id = $1 AND user_id = $2",
                profile_id,
                user_id,
            )

            seen_skills: set[str] = set()
            skill_rows = []
            for s in data.skills:
                key = s.skill_name.strip().lower()
                if key and key not in seen_skills:
                    seen_skills.add(key)
                    skill_rows.append((profile_id, user_id, s.skill_name.strip(), s.category))
            if skill_rows:
                await conn.executemany(
                    """
                    INSERT INTO public.resume_skills (career_profile_id, user_id, skill_name, category)
                    VALUES ($1, $2, $3, $4)
                    """,
                    skill_rows,
                )

            if data.experience:
                await conn.executemany(
                    """
                    INSERT INTO public.resume_experience (
                        career_profile_id, user_id, company, role_title,
                        employment_type, location, start_date, end_date,
                        is_current, highlights, sort_order
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    """,
                    [
                        (
                            profile_id,
                            user_id,
                            exp.company,
                            exp.role_title,
                            exp.employment_type,
                            exp.location,
                            exp.start_date,
                            exp.end_date,
                            exp.is_current,
                            exp.highlights,
                            idx,
                        )
                        for idx, exp in enumerate(data.experience)
                    ],
                )

            if data.projects:
                await conn.executemany(
                    """
                    INSERT INTO public.resume_projects (
                        career_profile_id, user_id, title, description,
                        tech_stack, highlights, project_url, sort_order
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    """,
                    [
                        (
                            profile_id,
                            user_id,
                            proj.title,
                            proj.description,
                            proj.tech_stack,
                            proj.highlights,
                            proj.project_url,
                            idx,
                        )
                        for idx, proj in enumerate(data.projects)
                    ],
                )

            if data.education:
                await conn.executemany(
                    """
                    INSERT INTO public.resume_education (
                        career_profile_id, user_id, institution, degree,
                        field_of_study, start_year, end_year, grade, sort_order
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    """,
                    [
                        (
                            profile_id,
                            user_id,
                            edu.institution,
                            edu.degree,
                            edu.field_of_study,
                            edu.start_year,
                            edu.end_year,
                            edu.grade,
                            idx,
                        )
                        for idx, edu in enumerate(data.education)
                    ],
                )

        result = await self.get_career_profile(conn, user_id)
        if result is None:
            raise RuntimeError("Failed to reload saved career profile.")
        return result

    async def get_career_profile(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
    ) -> CareerProfileResponse | None:
        profile_row = await conn.fetchrow(
            "SELECT * FROM public.career_profiles WHERE user_id = $1",
            user_id,
        )
        if profile_row is None:
            return None

        profile_id: UUID = profile_row["id"]
        skill_rows = await conn.fetch(
            "SELECT skill_name, category FROM public.resume_skills WHERE career_profile_id = $1 AND user_id = $2 ORDER BY created_at",
            profile_id,
            user_id,
        )
        exp_rows = await conn.fetch(
            "SELECT * FROM public.resume_experience WHERE career_profile_id = $1 AND user_id = $2 ORDER BY sort_order",
            profile_id,
            user_id,
        )
        proj_rows = await conn.fetch(
            "SELECT * FROM public.resume_projects WHERE career_profile_id = $1 AND user_id = $2 ORDER BY sort_order",
            profile_id,
            user_id,
        )
        edu_rows = await conn.fetch(
            "SELECT * FROM public.resume_education WHERE career_profile_id = $1 AND user_id = $2 ORDER BY sort_order",
            profile_id,
            user_id,
        )

        yoe = profile_row["years_of_experience"]
        return CareerProfileResponse(
            id=str(profile_row["id"]),
            user_id=str(profile_row["user_id"]),
            source_resume_id=(
                str(profile_row["source_resume_id"])
                if profile_row["source_resume_id"]
                else None
            ),
            full_name=profile_row["full_name"],
            email=profile_row["email"],
            phone=profile_row["phone"],
            location=profile_row["location"],
            headline=profile_row["headline"],
            summary=profile_row["summary"],
            years_of_experience=float(yoe) if yoe is not None else None,
            technologies=list(profile_row["technologies"]),
            certifications=list(profile_row["certifications"]),
            linkedin_url=profile_row["linkedin_url"],
            github_url=profile_row["github_url"],
            portfolio_url=profile_row["portfolio_url"],
            skills=[
                SkillItem(skill_name=r["skill_name"], category=r["category"])
                for r in skill_rows
            ],
            experience=[
                ExperienceItem(
                    company=r["company"],
                    role_title=r["role_title"],
                    employment_type=r["employment_type"],
                    location=r["location"],
                    start_date=r["start_date"],
                    end_date=r["end_date"],
                    is_current=r["is_current"],
                    highlights=list(r["highlights"]),
                )
                for r in exp_rows
            ],
            projects=[
                ProjectItem(
                    title=r["title"],
                    description=r["description"],
                    tech_stack=list(r["tech_stack"]),
                    highlights=list(r["highlights"]),
                    project_url=r["project_url"],
                )
                for r in proj_rows
            ],
            education=[
                EducationItem(
                    institution=r["institution"],
                    degree=r["degree"],
                    field_of_study=r["field_of_study"],
                    start_year=r["start_year"],
                    end_year=r["end_year"],
                    grade=r["grade"],
                )
                for r in edu_rows
            ],
            is_user_verified=profile_row["is_user_verified"],
            created_at=profile_row["created_at"],
            updated_at=profile_row["updated_at"],
        )