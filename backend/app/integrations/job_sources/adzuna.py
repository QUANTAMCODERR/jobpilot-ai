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


class AdzunaIndiaJobAdapter(BaseJobSourceAdapter):
    source_name = "adzuna"

    async def fetch_jobs(
        self,
        roles: list[str],
        locations: list[str],
        settings: Settings,
    ) -> SourceFetchResult:
        if not settings.ADZUNA_APP_ID or not settings.ADZUNA_APP_KEY:
            return SourceFetchResult(
                source_name=self.source_name,
                status="skipped",
                error_message="ADZUNA_APP_ID/ADZUNA_APP_KEY not configured.",
            )

        query = " OR ".join(roles[:3]) if roles else "Frontend React Developer"
        url = "https://api.adzuna.com/v1/api/jobs/in/search/1"
        params = {
            "app_id": settings.ADZUNA_APP_ID,
            "app_key": settings.ADZUNA_APP_KEY,
            "results_per_page": 25,
            "what": query,
            "content-type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
            raw_jobs = payload.get("results") or []
        except Exception as exc:
            logger.warning("Adzuna India source failed: %s", exc)
            return SourceFetchResult(
                source_name=self.source_name,
                status="error",
                error_message=str(exc),
            )

        normalized: list[NormalizedJobRecord] = []
        for item in raw_jobs:
            title = str(item.get("title") or "").strip()
            company_obj = item.get("company") or {}
            company = str(company_obj.get("display_name") or "").strip()
            app_url = str(item.get("redirect_url") or "").strip()
            if not title or not company or not is_valid_http_url(app_url):
                continue

            description = strip_html_to_text(str(item.get("description") or ""))
            loc_obj = item.get("location") or {}
            location = str(loc_obj.get("display_name") or "India").strip()
            is_remote = "remote" in f"{title} {location}".lower()
            published_at = parse_iso_datetime(item.get("created"))

            if detect_expired(description, None):
                continue

            if not is_eligible_for_roles_and_locations(
                title=title,
                description=description,
                location=location,
                is_remote=is_remote,
                target_roles=roles,
                target_locations=locations,
            ):
                continue

            skills, min_exp, max_exp = extract_jd_skills_and_experience(
                title, description
            )
            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            salary_text = (
                f"{int(salary_min)}-{int(salary_max)} INR"
                if salary_min and salary_max
                else None
            )

            normalized.append(
                NormalizedJobRecord(
                    source_name=self.source_name,
                    external_id=str(item.get("id")) if item.get("id") else None,
                    dedupe_key=build_dedupe_key(title, company, app_url),
                    title=title,
                    company=company,
                    description=description[:10000],
                    required_skills=skills,
                    min_experience=min_exp,
                    max_experience=max_exp,
                    location=location,
                    is_remote=is_remote,
                    salary_text=salary_text,
                    employment_type=item.get("contract_time"),
                    application_url=app_url,
                    published_at=published_at,
                    is_expired=False,
                    is_valid_url=True,
                    raw_payload={"id": item.get("id")},
                )
            )

        return SourceFetchResult(
            source_name=self.source_name,
            status="ok",
            fetched_count=len(raw_jobs),
            jobs=normalized,
        )