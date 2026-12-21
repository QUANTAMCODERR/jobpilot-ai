import json
import re
from typing import Any
import httpx

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.resume import (
    CareerProfileData,
    EducationItem,
    ExperienceItem,
    ProjectItem,
    SkillItem,
)

logger = get_logger(__name__)

KNOWN_TECH_KEYWORDS: list[tuple[str, str]] = [
    ("React", "frontend"),
    ("React.js", "frontend"),
    ("Next.js", "frontend"),
    ("TypeScript", "language"),
    ("JavaScript", "language"),
    ("HTML", "frontend"),
    ("CSS", "frontend"),
    ("Tailwind CSS", "frontend"),
    ("Redux", "frontend"),
    ("Node.js", "backend"),
    ("Express.js", "backend"),
    ("Python", "language"),
    ("FastAPI", "backend"),
    ("Django", "backend"),
    ("REST API", "backend"),
    ("PostgreSQL", "database"),
    ("MongoDB", "database"),
    ("MySQL", "database"),
    ("Redis", "database"),
    ("Supabase", "platform"),
    ("Git", "tooling"),
    ("GitHub", "tooling"),
    ("Docker", "devops"),
    ("Kubernetes", "devops"),
    ("AWS", "cloud"),
    ("LangGraph", "ai"),
    ("Generative AI", "ai"),
    ("Machine Learning", "ai"),
    ("Playwright", "automation"),
]

EXTRACTION_SYSTEM_PROMPT = """You are a strict resume parser for JobPilot AI.
Extract ONLY factual information explicitly present in the resume text.
Rules:
1. NEVER fabricate, guess, or embellish skills, experience, dates, or degrees.
2. If a field is missing or unclear, return null (or empty list []).
3. Return valid JSON matching this exact structure:
{
  "full_name": string | null,
  "email": string | null,
  "phone": string | null,
  "location": string | null,
  "headline": string | null,
  "summary": string | null,
  "years_of_experience": number | null,
  "technologies": string[],
  "certifications": string[],
  "linkedin_url": string | null,
  "github_url": string | null,
  "portfolio_url": string | null,
  "skills": [{"skill_name": string, "category": string}],
  "experience": [{
    "company": string,
    "role_title": string,
    "employment_type": "full_time" | "internship" | "contract" | "freelance",
    "location": string | null,
    "start_date": string | null,
    "end_date": string | null,
    "is_current": boolean,
    "highlights": string[]
  }],
  "projects": [{
    "title": string,
    "description": string | null,
    "tech_stack": string[],
    "highlights": string[],
    "project_url": string | null
  }],
  "education": [{
    "institution": string,
    "degree": string | null,
    "field_of_study": string | null,
    "start_year": string | null,
    "end_year": string | null,
    "grade": string | null
  }]
}
"""


def _normalize_employment_type(raw_type: Any) -> str:
    value = str(raw_type or "full_time").strip().lower()
    if "intern" in value:
        return "internship"
    if "contract" in value:
        return "contract"
    if "freelance" in value:
        return "freelance"
    return "full_time"


def _coerce_llm_payload(raw_data: dict[str, Any]) -> CareerProfileData:
    skills: list[SkillItem] = []
    for item in raw_data.get("skills") or []:
        if isinstance(item, dict) and item.get("skill_name"):
            skills.append(
                SkillItem(
                    skill_name=str(item["skill_name"]).strip()[:100],
                    category=str(item.get("category") or "general").strip()[:50],
                )
            )
        elif isinstance(item, str) and item.strip():
            skills.append(SkillItem(skill_name=item.strip()[:100]))

    experience: list[ExperienceItem] = []
    for item in raw_data.get("experience") or []:
        if isinstance(item, dict) and item.get("company") and item.get("role_title"):
            experience.append(
                ExperienceItem(
                    company=str(item["company"]).strip()[:150],
                    role_title=str(item["role_title"]).strip()[:150],
                    employment_type=_normalize_employment_type(
                        item.get("employment_type")
                    ),  # type: ignore[arg-type]
                    location=item.get("location"),
                    start_date=item.get("start_date"),
                    end_date=item.get("end_date"),
                    is_current=bool(item.get("is_current", False)),
                    highlights=[
                        str(h).strip()
                        for h in (item.get("highlights") or [])
                        if str(h).strip()
                    ],
                )
            )

    projects: list[ProjectItem] = []
    for item in raw_data.get("projects") or []:
        if isinstance(item, dict) and item.get("title"):
            projects.append(
                ProjectItem(
                    title=str(item["title"]).strip()[:150],
                    description=item.get("description"),
                    tech_stack=[
                        str(t).strip()
                        for t in (item.get("tech_stack") or [])
                        if str(t).strip()
                    ],
                    highlights=[
                        str(h).strip()
                        for h in (item.get("highlights") or [])
                        if str(h).strip()
                    ],
                    project_url=item.get("project_url"),
                )
            )

    education: list[EducationItem] = []
    for item in raw_data.get("education") or []:
        if isinstance(item, dict) and item.get("institution"):
            education.append(
                EducationItem(
                    institution=str(item["institution"]).strip()[:200],
                    degree=item.get("degree"),
                    field_of_study=item.get("field_of_study"),
                    start_year=item.get("start_year"),
                    end_year=item.get("end_year"),
                    grade=item.get("grade"),
                )
            )

    yoe_raw = raw_data.get("years_of_experience")
    yoe: float | None = None
    if isinstance(yoe_raw, (int, float)) and 0 <= float(yoe_raw) <= 60:
        yoe = round(float(yoe_raw), 1)

    return CareerProfileData(
        full_name=raw_data.get("full_name"),
        email=raw_data.get("email"),
        phone=raw_data.get("phone"),
        location=raw_data.get("location"),
        headline=raw_data.get("headline"),
        summary=raw_data.get("summary"),
        years_of_experience=yoe,
        technologies=[
            str(t).strip()
            for t in (raw_data.get("technologies") or [])
            if str(t).strip()
        ],
        certifications=[
            str(c).strip()
            for c in (raw_data.get("certifications") or [])
            if str(c).strip()
        ],
        linkedin_url=raw_data.get("linkedin_url"),
        github_url=raw_data.get("github_url"),
        portfolio_url=raw_data.get("portfolio_url"),
        skills=skills,
        experience=experience,
        projects=projects,
        education=education,
    )


def extract_with_heuristics(raw_text: str) -> CareerProfileData:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    first_line = lines[0][:120] if lines else None
    if first_line and ("@" in first_line or "http" in first_line.lower()):
        first_line = None

    email_match = re.search(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        raw_text,
    )
    phone_match = re.search(
        r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,5}\)?[\s-]?)?\d{5,10}",
        raw_text,
    )
    linkedin_match = re.search(
        r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?",
        raw_text,
        re.IGNORECASE,
    )
    github_match = re.search(
        r"https?://(?:www\.)?github\.com/[A-Za-z0-9_-]+/?",
        raw_text,
        re.IGNORECASE,
    )
    yoe_match = re.search(
        r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience",
        raw_text,
        re.IGNORECASE,
    )

    matched_tech: list[str] = []
    matched_skills: list[SkillItem] = []
    lowered_text = raw_text.lower()
    for keyword, category in KNOWN_TECH_KEYWORDS:
        pattern = r"(?<!\w)" + re.escape(keyword.lower()) + r"(?!\w)"
        if re.search(pattern, lowered_text):
            matched_tech.append(keyword)
            matched_skills.append(SkillItem(skill_name=keyword, category=category))

    yoe = float(yoe_match.group(1)) if yoe_match else None
    if yoe is not None and (yoe < 0 or yoe > 60):
        yoe = None

    return CareerProfileData(
        full_name=first_line,
        email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0).strip() if phone_match else None,
        years_of_experience=yoe,
        technologies=matched_tech,
        linkedin_url=linkedin_match.group(0) if linkedin_match else None,
        github_url=github_match.group(0) if github_match else None,
        skills=matched_skills,
    )


async def _extract_with_gemini(
    raw_text: str,
    settings: Settings,
) -> CareerProfileData:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent"
    )
    payload = {
        "system_instruction": {"parts": [{"text": EXTRACTION_SYSTEM_PROMPT}]},
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"Resume text:\n\n{raw_text[:15000]}"}],
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            url,
            headers={"x-goog-api-key": settings.GEMINI_API_KEY},
            json=payload,
        )
    response.raise_for_status()
    data = response.json()
    text_output = data["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(text_output)
    return _coerce_llm_payload(parsed)


async def _extract_with_groq(
    raw_text: str,
    settings: Settings,
) -> CareerProfileData:
    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": settings.GROQ_MODEL,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": f"Resume text:\n\n{raw_text[:15000]}"},
        ],
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
            json=payload,
        )
    response.raise_for_status()
    data = response.json()
    text_output = data["choices"][0]["message"]["content"]
    parsed = json.loads(text_output)
    return _coerce_llm_payload(parsed)


async def extract_career_profile(
    raw_text: str,
    settings: Settings,
) -> tuple[CareerProfileData, str]:
    if settings.GEMINI_API_KEY:
        try:
            profile = await _extract_with_gemini(raw_text, settings)
            return profile, "gemini"
        except Exception as exc:
            logger.warning("Gemini extraction failed, trying fallback: %s", exc)

    if settings.GROQ_API_KEY:
        try:
            profile = await _extract_with_groq(raw_text, settings)
            return profile, "groq"
        except Exception as exc:
            logger.warning("Groq extraction failed, falling back to heuristics: %s", exc)

    return extract_with_heuristics(raw_text), "heuristic"