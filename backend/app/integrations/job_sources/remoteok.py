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
    filter_known_tech_tags,
    is_eligible_for_roles_and_locations,
    is_valid_http_url,
    parse_iso_datetime,
    strip_html_to_text,
)

logger = get_logger(__name__)


class RemoteOKJobAdapter(BaseJobSourceAdapter):
    source_name = "remoteok"

    async def fetch_jobs(
        self,
        roles: list[str],
        locations: list[str],
        settings: Settings,
    ) -> SourceFetchResult:
        url = "https://remoteok.com/api"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(
                    url, headers={"User-Agent": "JobPilotAI/1.0"}
                )
            response.raise_for_status()
            payload = response.json()
            raw_jobs = [item for item in payload[1:] if isinstance(item, dict)]
        except Exception as exc:
            logger.warning("RemoteOK source failed: %s", exc)
            return SourceFetchResult(
                source_name=self.source_name,
                status="error",
                error_message=str(exc),
            )

        normalized: list[NormalizedJobRecord] = []
        for item in raw_jobs:
            title = str(item.get("position") or "").strip()
            company = str(item.get("company") or "").strip()
            app_url = str(item.get("apply_url") or item.get("url") or "").strip()
            if not title or not company or not is_valid_http_url(app_url):
                continue

            description = strip_html_to_text(str(item.get("description") or ""))
            raw_location = str(item.get("location") or "Worldwide").strip()
            published_at = parse_iso_datetime(item.get("date"))

            if detect_expired(description, None):
                continue

            if not is_eligible_for_roles_and_locations(
                title=title,
                description=description,
                location=raw_location,
                is_remote=True,
                target_roles=roles,
                target_locations=locations,
            ):
                continue

            skills, min_exp, max_exp = extract_jd_skills_and_experience(
                title, description
            )
            clean_tags = filter_known_tech_tags(
                [str(t) for t in (item.get("tags") or [])]
            )
            combined_skills = list(dict.fromkeys([*skills, *clean_tags]))

            s_min = item.get("salary_min")
            s_max = item.get("salary_max")
            salary_text = f"${s_min}-${s_max}/yr" if s_min and s_max else None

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
                    location=clean_location_label(raw_location, is_remote=True),
                    is_remote=True,
                    salary_text=salary_text,
                    employment_type="Full-time",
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