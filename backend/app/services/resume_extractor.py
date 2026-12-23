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
    ("Axios", "frontend"),
    ("NextAuth", "auth"),
    ("OAuth", "auth"),
    ("Node.js", "backend"),
    ("Express.js", "backend"),
    ("Express", "backend"),
    ("MERN", "fullstack"),
    ("Python", "language"),
    ("FastAPI", "backend"),
    ("Django", "backend"),
    ("Java", "language"),
    ("C++", "language"),
    ("SQL", "database"),
    ("REST API", "backend"),
    ("RESTful APIs", "backend"),
    ("PostgreSQL", "database"),
    ("MongoDB", "database"),
    ("MySQL", "database"),
    ("Redis", "database"),
    ("Supabase", "platform"),
    ("Cloudinary", "cloud"),
    ("Stripe", "integrations"),
    ("Vercel", "deployment"),
    ("Render", "deployment"),
    ("Git", "tooling"),
    ("GitHub", "tooling"),
    ("Docker", "devops"),
    ("Kubernetes", "devops"),
    ("AWS", "cloud"),
    ("LangGraph", "ai"),
    ("LangChain", "ai"),
    ("Generative AI", "ai"),
    ("Machine Learning", "ai"),
    ("Deep Learning", "ai"),
    ("NLP", "ai"),
    ("PyTorch", "ai"),
    ("TensorFlow", "ai"),
    ("Scikit-Learn", "ai"),
    ("Pandas", "ai"),
    ("NumPy", "ai"),
    ("Playwright", "automation"),
]

BULLET_CHARS = ("\uf06c", "\uf0b7", "•", "●", "◦", "▪", "-", "*", "–")

SECTION_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("summary", ("summary", "professional summary", "profile", "about me", "career objective", "objective")),
    ("experience", ("work experience", "experience", "professional experience", "internships", "employment")),
    ("projects", ("projects", "academic projects", "personal projects", "key projects")),
    ("education", ("education", "academic background", "qualifications")),
    ("skills", ("technical skills", "skills", "core competencies", "technologies")),
    ("certifications", ("certifications", "certificates", "licenses & certifications", "achievements")),
    ("links", ("[extracted links]",)),
]

INDIAN_STATES_AND_CITIES = (
    "maharashtra",
    "karnataka",
    "telangana",
    "tamil nadu",
    "gujarat",
    "rajasthan",
    "uttar pradesh",
    "pune",
    "mumbai",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "nagpur",
    "chandrapur",
    "sambhajinagar",
    "aurangabad",
    "delhi",
    "noida",
    "gurugram",
    "chennai",
    "kolkata",
    "india",
)

MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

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


def _match_section_heading(line: str) -> str | None:
    cleaned = re.sub(r"[:\-–—]+$", "", line.strip()).strip().lower()
    for section_key, aliases in SECTION_PATTERNS:
        if cleaned in aliases:
            return section_key
    return None


def _split_into_sections(raw_text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        sec = _match_section_heading(line)
        if sec is not None:
            current = sec
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def _is_bullet_line(line: str) -> bool:
    return line.startswith(BULLET_CHARS)


def _clean_bullet(line: str) -> str:
    return line.lstrip("".join(BULLET_CHARS) + " \t").strip()


def _merge_bullet_blocks(lines: list[str]) -> list[tuple[str, list[str]]]:
    """Group non-bullet entry headers with their wrapped bullet points."""
    entries: list[tuple[str, list[str]]] = []
    current_header: str | None = None
    current_bullets: list[str] = []
    pending_bullet = False

    for line in lines:
        if _is_bullet_line(line):
            cleaned = _clean_bullet(line)
            if cleaned:
                current_bullets.append(cleaned)
                pending_bullet = True
            else:
                # Standalone bullet symbol line (e.g. Wingdings glyph on its own line)
                pending_bullet = True
            continue

        if pending_bullet and current_bullets and not ("|" in line or "Tech:" in line or re.search(r"\b20\d{2}\b", line)):
            # Wrapped continuation of previous bullet
            current_bullets[-1] = f"{current_bullets[-1]} {line}".strip()
            continue

        if pending_bullet and not current_bullets:
            # First line right after standalone bullet symbol
            current_bullets.append(line)
            continue

        # New entry header
        if current_header is not None:
            entries.append((current_header, current_bullets))
        current_header = line
        current_bullets = []
        pending_bullet = False

    if current_header is not None:
        entries.append((current_header, current_bullets))
    return entries


def _parse_date_range(text: str) -> tuple[str | None, str | None, bool, str | None]:
    m = re.search(
        r"\(([^)]*(?:19|20)\d{2}[^)]*)\)",
        text,
    )
    if not m:
        return None, None, False, None

    inside = m.group(1).strip()
    parts = [p.strip() for p in inside.split("|")]
    date_part = parts[0]
    loc_part = parts[1] if len(parts) > 1 else None

    is_current = "present" in date_part.lower() or "current" in date_part.lower()
    range_split = re.split(r"\s*(?:-|–|—|to)\s*", date_part, maxsplit=1)
    start_date = range_split[0].strip() if range_split else None
    end_date = range_split[1].strip() if len(range_split) > 1 else None
    return start_date, end_date, is_current, loc_part


def _estimate_experience_years(experiences: list[ExperienceItem]) -> float | None:
    total_months = 0
    for exp in experiences:
        if not exp.start_date:
            continue
        sm = re.search(r"([A-Za-z]+)\s+(\d{4})", exp.start_date)
        em = re.search(r"([A-Za-z]+)\s+(\d{4})", exp.end_date or "")
        if sm and em:
            m1 = MONTH_MAP.get(sm.group(1).lower())
            y1 = int(sm.group(2))
            m2 = MONTH_MAP.get(em.group(1).lower())
            y2 = int(em.group(2))
            if m1 and m2:
                diff = (y2 - y1) * 12 + (m2 - m1) + 1
                if 0 < diff <= 240:
                    total_months += diff
    if total_months <= 0:
        return None
    return round(total_months / 12.0, 1)


def _parse_experience_section(lines: list[str]) -> list[ExperienceItem]:
    items: list[ExperienceItem] = []
    for header, bullets in _merge_bullet_blocks(lines):
        start_date, end_date, is_current, loc_part = _parse_date_range(header)
        clean_header = re.sub(r"\([^)]*(?:19|20)\d{2}[^)]*\)", "", header).strip()

        # Check for trailing parenthetical note in header like "(Developed responsive...)"
        note_match = re.search(r"\(([^)]{15,})\)\s*$", clean_header)
        if note_match:
            bullets = [note_match.group(1).strip(), *bullets]
            clean_header = clean_header[: note_match.start()].strip()

        if "|" in clean_header:
            left, right = [p.strip() for p in clean_header.split("|", 1)]
            role_title, company = left, right
        elif " - " in clean_header or " – " in clean_header:
            parts = re.split(r"\s+[-–]\s+", clean_header, maxsplit=1)
            role_title = parts[0].strip()
            company = parts[1].strip() if len(parts) > 1 else "Company"
        else:
            role_title, company = clean_header, "Organization"

        if not role_title:
            continue
        emp_type = "internship" if "intern" in role_title.lower() else "full_time"
        items.append(
            ExperienceItem(
                company=company[:150] or "Organization",
                role_title=role_title[:150],
                employment_type=emp_type,  # type: ignore[arg-type]
                location=loc_part,
                start_date=start_date,
                end_date=end_date,
                is_current=is_current,
                highlights=bullets[:6],
            )
        )
    return items


def _parse_projects_section(lines: list[str]) -> list[ProjectItem]:
    items: list[ProjectItem] = []
    for header, bullets in _merge_bullet_blocks(lines):
        tech_stack: list[str] = []
        tech_match = re.search(r"\(\s*Tech\s*:\s*([^)]+)\)", header, re.IGNORECASE)
        clean_header = header
        if tech_match:
            tech_stack = [
                t.strip() for t in tech_match.group(1).split(",") if t.strip()
            ]
            clean_header = header[: tech_match.start()].strip()

        title_parts = re.split(r"\s+[–—-]\s+", clean_header, maxsplit=1)
        title = title_parts[0].strip() or clean_header.strip()
        subtitle = title_parts[1].strip() if len(title_parts) > 1 else None
        description = subtitle or (bullets[0] if bullets else None)

        if title:
            items.append(
                ProjectItem(
                    title=title[:150],
                    description=description[:1000] if description else None,
                    tech_stack=tech_stack,
                    highlights=bullets[:6],
                )
            )
    return items


def _parse_education_section(lines: list[str]) -> list[EducationItem]:
    items: list[EducationItem] = []
    degree_pattern = re.compile(
        r"\b(MCA|BCA|B\.?Tech|M\.?Tech|B\.?E\.?|M\.?E\.?|B\.?Sc|M\.?Sc|Master|Bachelor|Diploma|HSC|SSC)\b",
        re.IGNORECASE,
    )
    buffer_lines: list[str] = []
    for line in lines:
        cleaned = _clean_bullet(line) if _is_bullet_line(line) else line
        if cleaned:
            buffer_lines.append(cleaned)

    # Group lines when a new degree or institution appears
    blocks: list[str] = []
    for line in buffer_lines:
        if degree_pattern.search(line) or not blocks:
            blocks.append(line)
        else:
            blocks[-1] = f"{blocks[-1]} | {line}"

    for block in blocks:
        years = re.findall(r"\b(19\d{2}|20\d{2})\b", block)
        start_year = years[0] if len(years) >= 2 else None
        end_year = years[-1] if years else None
        grade_match = re.search(
            r"(?:CGPA|GPA|Percentage|Score)?\s*:?\s*(\d+(?:\.\d+)?\s*(?:/\s*\d+|%)?)",
            block,
            re.IGNORECASE,
        )
        grade = None
        if grade_match and ("cgpa" in block.lower() or "gpa" in block.lower() or "%" in block.lower()):
            grade = grade_match.group(1).strip()

        deg_match = degree_pattern.search(block)
        degree = deg_match.group(0) if deg_match else None

        parts = [p.strip() for p in re.split(r"\||,", block) if p.strip()]
        institution = next(
            (
                p
                for p in parts
                if any(
                    k in p.lower()
                    for k in ("university", "college", "institute", "school", "academy", "gecs")
                )
            ),
            parts[0] if parts else block[:150],
        )

        items.append(
            EducationItem(
                institution=institution[:200],
                degree=degree,
                start_year=start_year,
                end_year=end_year,
                grade=grade,
            )
        )
    return items


def extract_with_heuristics(raw_text: str) -> CareerProfileData:
    sections = _split_into_sections(raw_text)
    header_lines = sections.get("header") or []
    links_lines = sections.get("links") or []

    first_line = header_lines[0][:120] if header_lines else None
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

    all_urls = re.findall(r"https?://[^\s<>\"')]+", raw_text, re.IGNORECASE)
    linkedin_url = next((u for u in all_urls if "linkedin.com" in u.lower()), None)
    github_url = next((u for u in all_urls if "github.com" in u.lower()), None)
    portfolio_url = next(
        (
            u
            for u in [*links_lines, *all_urls]
            if u.startswith("http")
            and "linkedin.com" not in u.lower()
            and "github.com" not in u.lower()
            and "vercel.app" not in u.lower()
        ),
        None,
    )

    # Location from header lines
    location: str | None = None
    for line in header_lines[:5]:
        for segment in [s.strip() for s in line.split("|")]:
            lowered_seg = segment.lower()
            if (
                any(loc in lowered_seg for loc in INDIAN_STATES_AND_CITIES)
                and "@" not in segment
                and not re.search(r"\+?\d{8,}", segment)
            ):
                location = segment[:120]
                break
        if location:
            break

    experiences = _parse_experience_section(sections.get("experience") or [])
    projects = _parse_projects_section(sections.get("projects") or [])
    education = _parse_education_section(sections.get("education") or [])

    cert_lines = sections.get("certifications") or []
    certifications = [
        _clean_bullet(line) if _is_bullet_line(line) else line
        for line in cert_lines
        if (_clean_bullet(line) if _is_bullet_line(line) else line)
    ][:10]

    summary_lines = sections.get("summary") or []
    summary = " ".join(summary_lines)[:2000] if summary_lines else None

    yoe_match = re.search(
        r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience",
        raw_text,
        re.IGNORECASE,
    )
    yoe = float(yoe_match.group(1)) if yoe_match else _estimate_experience_years(experiences)
    if yoe is not None and (yoe < 0 or yoe > 60):
        yoe = None

    matched_tech: list[str] = []
    matched_skills: list[SkillItem] = []
    seen_tech: set[str] = set()
    lowered_text = raw_text.lower()
    for keyword, category in KNOWN_TECH_KEYWORDS:
        pattern = r"(?<!\w)" + re.escape(keyword.lower()) + r"(?!\w)"
        if re.search(pattern, lowered_text) and keyword.lower() not in seen_tech:
            seen_tech.add(keyword.lower())
            matched_tech.append(keyword)
            matched_skills.append(SkillItem(skill_name=keyword, category=category))

    for proj in projects:
        for t in proj.tech_stack:
            if t.lower() not in seen_tech:
                seen_tech.add(t.lower())
                matched_tech.append(t)
                matched_skills.append(SkillItem(skill_name=t, category="project"))

    headline: str | None = None
    if experiences:
        headline = experiences[0].role_title
    elif matched_tech:
        headline = f"{', '.join(matched_tech[:3])} Developer"

    if not summary and (headline or matched_tech or education):
        deg_str = education[0].degree if education and education[0].degree else None
        top_skills = ", ".join(matched_tech[:6])
        summary_parts = []
        if deg_str:
            summary_parts.append(f"{deg_str} graduate")
        if headline:
            summary_parts.append(headline)
        prefix = " • ".join(summary_parts) if summary_parts else "Software Developer"
        if top_skills:
            summary = f"{prefix} skilled in {top_skills}."
        else:
            summary = prefix

    return CareerProfileData(
        full_name=first_line,
        email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0).strip() if phone_match else None,
        location=location,
        headline=headline,
        summary=summary,
        years_of_experience=yoe,
        technologies=matched_tech,
        certifications=certifications,
        linkedin_url=linkedin_url,
        github_url=github_url,
        portfolio_url=portfolio_url,
        skills=matched_skills,
        experience=experiences,
        projects=projects,
        education=education,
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