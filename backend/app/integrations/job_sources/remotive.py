import httpx

from app.core.config import Settings
from app.core.logging import get_logger
from app.integrations.job_sources.base import (
    BaseJobSourceAdapter,
    NormalizedJobRecord,
    SourceFetchResult,
)
from app.integrations.job_sources.normalizer import (
    build_dedupe_key,
    detect_expired,
    extract_jd_skills_and_experience,
    is_eligible_for_roles_and_locations,
    is_valid_http_url,
    parse_iso_datetime,
    strip_html_to_text,
)

logger = get_logger(__name__)


class RemotiveJobAdapter(BaseJobSourceAdapter):
    source_name = "remotive"

    async def fetch_jobs(
        self,
        roles: list[str],
        locations: list[str],
        settings: Settings,
    ) -> SourceFetchResult:
        url = "https://remotive.com/api/remote-jobs"
        params = {"category": "software-dev", "limit": 50}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
            raw_jobs = payload.get("jobs") or []
        except Exception as exc:
            logger.warning("Remotive source failed: %s", exc)
            return SourceFetchResult(
                source_name=self.source_name,
                status="error",
                error_message=str(exc),
            )

        normalized: list[NormalizedJobRecord] = []
        for item in raw_jobs:
            title = str(item.get("title") or "").strip()
            company = str(item.get("company_name") or "").strip()
            app_url = str(item.get("url") or "").strip()
            if not title or not company or not is_valid_http_url(app_url):
                continue

            description = strip_html_to_text(str(item.get("description") or ""))
            location = str(item.get("candidate_required_location") or "Remote").strip()
            published_at = parse_iso_datetime(item.get("publication_date"))

            if detect_expired(description, None):
                continue

            if not is_eligible_for_roles_and_locations(
                title=title,
                description=description,
                location=location,
                is_remote=True,
                target_roles=roles,
                target_locations=locations,
            ):
                continue

            skills, min_exp, max_exp = extract_jd_skills_and_experience(
                title, description
            )
            tags = [str(t).strip() for t in (item.get("tags") or []) if str(t).strip()]
            combined_skills = list(dict.fromkeys([*skills, *tags[:10]]))

            normalized.append(
                NormalizedJobRecord(
                    source_name=self.source_name,
                    external_id=str(item.get("id")) if item.get("id") else None,
                    dedupe_key=build_dedupe_key(title, company, app_url),
                    title=title,
                    company=company,
                    description=description[:10000],
                    required_skills=combined_skills,
                    min_experience=min_exp,
                    max_experience=max_exp,
                    location=location,
                    is_remote=True,
                    salary_text=str(item.get("salary") or "").strip() or None,
                    employment_type=str(item.get("job_type") or "").strip() or None,
                    application_url=app_url,
                    published_at=published_at,
                    is_expired=False,
                    is_valid_url=True,
                    raw_payload={"id": item.get("id"), "category": item.get("category")},
                )
            )

        return SourceFetchResult(
            source_name=self.source_name,
            status="ok",
            fetched_count=len(raw_jobs),
            jobs=normalized,
        )