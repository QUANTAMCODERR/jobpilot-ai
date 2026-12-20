from typing import Any
from uuid import UUID
import asyncpg

from app.schemas.profile import ProfileResponse, ProfileUpdateRequest

PROFILE_COLUMNS = """
    id,
    email,
    full_name,
    headline,
    target_roles,
    target_locations,
    years_of_experience,
    phone,
    location,
    linkedin_url,
    github_url,
    portfolio_url,
    automation_enabled,
    created_at,
    updated_at
"""

ALLOWED_UPDATE_FIELDS = {
    "full_name",
    "headline",
    "target_roles",
    "target_locations",
    "years_of_experience",
    "phone",
    "location",
    "linkedin_url",
    "github_url",
    "portfolio_url",
    "automation_enabled",
}


def _record_to_profile(record: asyncpg.Record) -> ProfileResponse:
    yoe = record["years_of_experience"]
    return ProfileResponse(
        id=str(record["id"]),
        email=record["email"],
        full_name=record["full_name"],
        headline=record["headline"],
        target_roles=list(record["target_roles"]),
        target_locations=list(record["target_locations"]),
        years_of_experience=float(yoe) if yoe is not None else None,
        phone=record["phone"],
        location=record["location"],
        linkedin_url=record["linkedin_url"],
        github_url=record["github_url"],
        portfolio_url=record["portfolio_url"],
        automation_enabled=record["automation_enabled"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
    )


class ProfileRepository:
    async def get_by_user_id(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
    ) -> ProfileResponse | None:
        query = f"""
            SELECT {PROFILE_COLUMNS}
            FROM public.profiles
            WHERE id = $1
        """
        record = await conn.fetchrow(query, user_id)
        return _record_to_profile(record) if record else None

    async def get_or_create_profile(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        email: str,
        full_name: str | None = None,
    ) -> ProfileResponse:
        existing = await self.get_by_user_id(conn, user_id)
        if existing is not None:
            return existing

        insert_query = f"""
            INSERT INTO public.profiles (id, email, full_name)
            VALUES ($1, $2, $3)
            ON CONFLICT (id) DO NOTHING
            RETURNING {PROFILE_COLUMNS}
        """
        created = await conn.fetchrow(insert_query, user_id, email, full_name)
        if created is not None:
            return _record_to_profile(created)

        existing_after_conflict = await self.get_by_user_id(conn, user_id)
        if existing_after_conflict is None:
            raise RuntimeError("Failed to create or fetch user profile.")
        return existing_after_conflict

    async def update_profile(
        self,
        conn: asyncpg.Connection,
        user_id: UUID,
        payload: ProfileUpdateRequest,
    ) -> ProfileResponse | None:
        updates: dict[str, Any] = {
            k: v
            for k, v in payload.model_dump(exclude_unset=True).items()
            if k in ALLOWED_UPDATE_FIELDS
        }

        if not updates:
            return await self.get_by_user_id(conn, user_id)

        set_clauses: list[str] = []
        values: list[Any] = [user_id]
        for idx, (column, value) in enumerate(updates.items(), start=2):
            set_clauses.append(f"{column} = ${idx}")
            values.append(value)

        query = f"""
            UPDATE public.profiles
            SET {", ".join(set_clauses)}
            WHERE id = $1
            RETURNING {PROFILE_COLUMNS}
        """
        record = await conn.fetchrow(query, *values)
        return _record_to_profile(record) if record else None