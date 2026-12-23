import asyncio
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
    clean_location_label,
    detect_expired,
    extract_jd_skills_and_experience,
    is_eligible_for_roles_and_locations,
    is_valid_http_url,
    parse_iso_datetime,
    strip_html_to_text,
)

logger = get_logger(__name__)


class JobicyJobAdapter(BaseJobSourceAdapter):
    source_name = "jobicy"

    async def fetch_jobs(
        self,
        roles: list[str],
        locations: list[str],
        settings: Settings,
    ) -> SourceFetchResult:
        url = "https://jobicy.com/api/v2/remote-jobs"
        queries = [
            {"count": 50, "geo": "india"},
            {"count": 50, "tag": "react"},
            {"count": 50, "tag": "javascript"},
        ]

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                responses = await asyncio.gather(
                    *[client.get(url, params=q) for q in queries],
                    return_exceptions=True,
                )
        except Exception as exc:
            logger.warning("Jobicy source failed: %s", exc)
            return SourceFetchResult(
                source_name=self.source_name,
                status="error",
                error_message=str(exc),
            )

        raw_jobs: list[dict] = []
        seen_ids: set[str] = set()
        for resp in responses:
            if isinstance(resp, Exception) or resp.status_code != 200:
                continue
            for item in resp.json().get("jobs") or []:
                jid = str(item.get("id") or "")
                if jid and jid not in seen_ids:
                    seen_ids.add(jid)
                    raw_jobs.append(item)

        if not raw_jobs and all(isinstance(r, Exception) for r in responses):
            return SourceFetchResult(
                source_name=self.source_name,
                status="error",
                error_message="All Jobicy requests failed.",
            )

        normalized: list[NormalizedJobRecord] = []
        for item in raw_jobs:
            title = str(item.get("jobTitle") or "").strip()
            company = str(item.get("companyName") or "").strip()
            app_url = str(item.get("url") or "").strip()
            if not title or not company or not is_valid_http_url(app_url):
                continue

            description = strip_html_to_text(
                str(item.get("jobDescription") or item.get("jobExcerpt") or "")
            )
            raw_geo = str(item.get("jobGeo") or "Remote").strip()
            published_at = parse_iso_datetime(item.get("pubDate"))
            expires_at = parse_iso_datetime(item.get("expiryDate"))

            if detect_expired(description, expires_at):
                continue

            if not is_eligible_for_roles_and_locations(
                title=title,
                description=description,
                location=raw_geo,
                is_remote=True,
                target_roles=roles,
                target_locations=locations,
            ):
                continue

            skills, min_exp, max_exp = extract_jd_skills_and_experience(
                title, description
            )
            job_types = item.get("jobType") or []
            s_min = item.get("annualSalaryMin")
            s_max = item.get("annualSalaryMax")
            salary_text = f"${s_min}-${s_max}/yr" if s_min and s_max else None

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
                    location=clean_location_label(raw_geo, is_remote=True),
                    is_remote=True,
                    salary_text=salary_text,
                    employment_type=str(job_types[0]) if job_types else None,
                    application_url=app_url,
                    published_at=published_at,
                    expires_at=expires_at,
                    is_expired=False,
                    is_valid_url=True,
                    raw_payload={"id": item.get("id"), "geo": raw_geo},
                )
            )

        return SourceFetchResult(
            source_name=self.source_name,
            status="ok",
            fetched_count=len(raw_jobs),
            jobs=normalized,
        )