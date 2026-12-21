from datetime import datetime, timezone
import hashlib
import html
import re
from urllib.parse import urlparse

SKILL_DICTIONARY: list[str] = [
    "React",
    "Next.js",
    "TypeScript",
    "JavaScript",
    "HTML",
    "CSS",
    "Tailwind CSS",
    "Redux",
    "Node.js",
    "Express.js",
    "MongoDB",
    "PostgreSQL",
    "MySQL",
    "Redis",
    "Python",
    "FastAPI",
    "Django",
    "REST API",
    "GraphQL",
    "Git",
    "Docker",
    "Kubernetes",
    "AWS",
    "Supabase",
    "Vercel",
    "Playwright",
]

SKILL_ALIASES: dict[str, str] = {
    "reactjs": "React",
    "react.js": "React",
    "nextjs": "Next.js",
    "next.js": "Next.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "expressjs": "Express.js",
    "express.js": "Express.js",
    "express": "Express.js",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "mongo": "MongoDB",
    "mongodb": "MongoDB",
    "ts": "TypeScript",
    "js": "JavaScript",
}

INDIA_LOCATION_KEYWORDS = (
    "india",
    "bengaluru",
    "bangalore",
    "pune",
    "hyderabad",
    "mumbai",
    "delhi",
    "noida",
    "gurugram",
    "gurgaon",
    "chennai",
    "kolkata",
    "ahmedabad",
    "jaipur",
)

GLOBAL_OR_INDIA_REMOTE_MARKERS = (
    "worldwide",
    "anywhere",
    "global",
    "apac",
    "asia",
    "india",
)

RESTRICTED_NON_INDIA_REMOTE = (
    "us only",
    "usa only",
    "united states only",
    "u.s. only",
    "usa timezones",
    "us timezones",
    "uk only",
    "europe only",
    "eu only",
    "canada only",
    "americas only",
    "latam only",
    "north america",
    "emea only",
)


def strip_html_to_text(raw_html: str) -> str:
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    with_breaks = re.sub(
        r"</(?:p|div|li|br|h\d)>", "\n", unescaped, flags=re.IGNORECASE
    )
    no_tags = re.sub(r"<[^>]+>", " ", with_breaks)
    cleaned = re.sub(r"[ \t]+", " ", no_tags)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def is_valid_http_url(url: str) -> bool:
    if not url:
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def build_dedupe_key(title: str, company: str, application_url: str) -> str:
    norm_title = re.sub(r"\s+", " ", title.strip().lower())
    norm_company = re.sub(r"\s+", " ", company.strip().lower())
    parsed = urlparse(application_url.strip())
    norm_url = f"{parsed.netloc.lower()}{parsed.path.rstrip('/').lower()}"
    raw = f"{norm_title}|{norm_company}|{norm_url}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def extract_jd_skills_and_experience(
    title: str,
    description: str,
) -> tuple[list[str], float | None, float | None]:
    combined = f"{title}\n{description}"
    lowered = combined.lower()

    found_skills: list[str] = []
    seen: set[str] = set()

    for alias, canonical in SKILL_ALIASES.items():
        pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
        if re.search(pattern, lowered) and canonical.lower() not in seen:
            seen.add(canonical.lower())
            found_skills.append(canonical)

    for skill in SKILL_DICTIONARY:
        pattern = r"(?<!\w)" + re.escape(skill.lower()) + r"(?!\w)"
        if re.search(pattern, lowered) and skill.lower() not in seen:
            seen.add(skill.lower())
            found_skills.append(skill)

    min_exp: float | None = None
    max_exp: float | None = None

    range_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?)",
        combined,
        re.IGNORECASE,
    )
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        if 0 <= low <= high <= 30:
            min_exp, max_exp = low, high
    else:
        single_match = re.search(
            r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)?",
            combined,
            re.IGNORECASE,
        )
        if single_match:
            val = float(single_match.group(1))
            if 0 <= val <= 30:
                min_exp = val

    return found_skills, min_exp, max_exp


def parse_iso_datetime(value: str | int | float | None) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    try:
        normalized = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def detect_expired(description: str, expires_at: datetime | None) -> bool:
    if expires_at is not None and expires_at < datetime.now(timezone.utc):
        return True
    lowered = description.lower()
    closed_markers = (
        "this job has expired",
        "no longer accepting applications",
        "position has been filled",
    )
    return any(marker in lowered for marker in closed_markers)


def is_eligible_for_roles_and_locations(
    title: str,
    description: str,
    location: str | None,
    is_remote: bool,
    target_roles: list[str],
    target_locations: list[str],
) -> bool:
    combined_title = title.lower()
    combined_text = f"{title} {description}".lower()
    loc_lower = (location or "").strip().lower()

    has_global_or_india = any(
        marker in loc_lower for marker in GLOBAL_OR_INDIA_REMOTE_MARKERS
    )
    if not has_global_or_india and any(
        marker in loc_lower or marker in combined_title
        for marker in RESTRICTED_NON_INDIA_REMOTE
    ):
        return False

    explicit_non_india = (
        "usa",
        "united states",
        "canada",
        "europe",
        "uk",
        "germany",
        "berlin",
        "munich",
        "london",
        "paris",
        "amsterdam",
    )
    if (
        loc_lower
        and not has_global_or_india
        and any(country in loc_lower for country in explicit_non_india)
    ):
        return False

    # Require title to indicate engineering / frontend / react / fullstack / web role
    title_role_tokens = {
        "frontend",
        "front-end",
        "front end",
        "react",
        "next.js",
        "nextjs",
        "mern",
        "full stack",
        "full-stack",
        "fullstack",
        "javascript",
        "typescript",
        "ui developer",
        "web developer",
        "software developer",
        "software engineer",
    }
    for role in target_roles:
        cleaned_role = role.strip().lower()
        if cleaned_role:
            title_role_tokens.add(cleaned_role)

    if not any(token in combined_title for token in title_role_tokens):
        return False

    # Ensure frontend/MERN/React relevance in title or description
    stack_tokens = (
        "frontend",
        "front-end",
        "react",
        "next.js",
        "nextjs",
        "mern",
        "javascript",
        "typescript",
        "node.js",
    )
    if not any(token in combined_text for token in stack_tokens):
        return False

    wants_remote = any("remote" in loc.lower() for loc in target_locations)
    wants_india = any("india" in loc.lower() for loc in target_locations)

    is_india_loc = any(city in loc_lower for city in INDIA_LOCATION_KEYWORDS)
    is_open_remote = (
        (is_remote and (not loc_lower or "remote" in loc_lower or has_global_or_india))
        or "remote" in loc_lower
        or has_global_or_india
    )

    if wants_india and is_india_loc:
        return True
    if wants_remote and is_open_remote:
        return True
    return False