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
    extract_jd_skills_and_experience,
    is_valid_http_url,
)

logger = get_logger(__name__)


def _infer_portal_and_company(title: str, link: str) -> tuple[str, str]:
    lower_link = link.lower()
    portal = "Web"
    if "linkedin.com" in lower_link:
        portal = "LinkedIn"
    elif "naukri.com" in lower_link:
        portal = "Naukri"
    elif "indeed." in lower_link:
        portal = "Indeed"

    company = f"{portal} Listing"
    if " - " in title:
        parts = [p.strip() for p in title.split(" - ") if p.strip()]
        if len(parts) >= 2:
            company = parts[1]
    elif " at " in title.lower():
        idx = title.lower().find(" at ")
        company = title[idx + 4 :].split("|")[0].strip() or company
    return title.split(" - ")[0].split("|")[0].strip(), company[:120]


class GoogleJobsSearchAdapter(BaseJobSourceAdapter):
    source_name = "google_search"

    async def fetch_jobs(
        self,
        roles: list[str],
        locations: list[str],
        settings: Settings,
    ) -> SourceFetchResult:
        if not settings.SERPER_API_KEY:
            return SourceFetchResult(
                source_name=self.source_name,
                status="skipped",
                error_message="SERPER_API_KEY not configured.",
            )

        role_query = " OR ".join(f'"{r}"' for r in (roles[:3] or ["Frontend Developer", "React Developer", "MERN Stack Developer"]))
        loc_hint = "India" if any("india" in l.lower() for l in locations) else (locations[0] if locations else "India")

        queries = [
            f"site:naukri.com/job-listings ({role_query}) {loc_hint}",
            f"site:linkedin.com/jobs/view ({role_query}) {loc_hint}",
            f"site:in.indeed.com ({role_query}) {loc_hint}",
        ]

        url = "https://google.serper.dev/search"
        headers = {
            "X-API-KEY": settings.SERPER_API_KEY,
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                responses = await asyncio.gather(
                    *[
                        client.post(
                            url,
                            headers=headers,
                            json={"q": q, "gl": "in", "num": 10},
                        )
                        for q in queries
                    ],
                    return_exceptions=True,
                )
        except Exception as exc:
            logger.warning("Serper Google Search failed: %s", exc)
            return SourceFetchResult(
                source_name=self.source_name,
                status="error",
                error_message=str(exc),
            )

        organic_items: list[dict] = []
        for resp in responses:
            if isinstance(resp, Exception) or resp.status_code != 200:
                continue
            organic_items.extend(resp.json().get("organic") or [])

        normalized: list[NormalizedJobRecord] = []
        for item in organic_items:
            raw_title = str(item.get("title") or "").strip()
            link = str(item.get("link") or "").strip()
            snippet = str(item.get("snippet") or "").strip()
            if not raw_title or not is_valid_http_url(link):
                continue

            clean_title, company = _infer_portal_and_company(raw_title, link)
            description = f"{raw_title}\n\n{snippet}\n\nSource URL: {link}"
            skills, min_exp, max_exp = extract_jd_skills_and_experience(
                clean_title, description
            )
            is_remote = "remote" in f"{raw_title} {snippet}".lower()

            normalized.append(
                NormalizedJobRecord(
                    source_name=self.source_name,
                    external_id=link[:200],
                    dedupe_key=build_dedupe_key(clean_title, company, link),
                    title=clean_title[:200],
                    company=company,
                    description=description,
                    required_skills=skills,
                    min_experience=min_exp,
                    max_experience=max_exp,
                    location=f"{loc_hint} (via Google Search)",
                    is_remote=is_remote,
                    application_url=link,
                    is_expired=False,
                    is_valid_url=True,
                    raw_payload={"link": link, "position": item.get("position")},
                )
            )

        return SourceFetchResult(
            source_name=self.source_name,
            status="ok",
            fetched_count=len(organic_items),
            jobs=normalized,
        )