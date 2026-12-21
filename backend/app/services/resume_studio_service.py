import json
import textwrap
from typing import Any
import httpx
import pymupdf

from app.core.config import Settings
from app.core.logging import get_logger
from app.integrations.job_sources.normalizer import SKILL_ALIASES
from app.schemas.jobs import JobDetailResponse
from app.schemas.resume import CareerProfileResponse
from app.schemas.studio import (
    TailoredExperienceItem,
    TailoredProjectItem,
    TailoredResumeResponse,
)

logger = get_logger(__name__)

STUDIO_SYSTEM_PROMPT = """You are JobPilot AI's Resume Studio Agent.
Tailor the candidate's summary, bullet highlights, and cover letter for the target job.
STRICT RULES:
1. NEVER invent, fabricate, or imply any skill, technology, company, role, project, certification, or years of experience not present in the candidate profile.
2. Only highlight verified skills and experiences from the candidate data.
3. Keep ATS formatting clean and concise (no buzzword fluff).
4. Return ONLY valid JSON with keys:
{
  "headline": string,
  "tailored_summary": string,
  "experience_highlights": [[string, ...]],
  "project_highlights": [[string, ...]],
  "cover_letter_subject": string,
  "cover_letter_content": string
}
"""


def _canon(skill: str) -> str:
    cleaned = skill.strip().lower()
    return SKILL_ALIASES.get(cleaned, cleaned).lower()


def _collect_verified_skills(profile: CareerProfileResponse) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    raw_items = [
        *profile.technologies,
        *[s.skill_name for s in profile.skills],
        *[tech for p in profile.projects for tech in p.tech_stack],
    ]
    for item in raw_items:
        cleaned = item.strip()
        if not cleaned:
            continue
        c = _canon(cleaned)
        if c not in seen:
            seen.add(c)
            ordered.append(cleaned)
    return ordered


def _rank_skills_for_job(
    verified_skills: list[str],
    job: JobDetailResponse,
) -> tuple[list[str], list[str]]:
    jd_text = f"{job.title} {job.description}".lower()
    jd_skill_set = {_canon(s) for s in job.required_skills}

    matched: list[str] = []
    others: list[str] = []
    for skill in verified_skills:
        c = _canon(skill)
        if c in jd_skill_set or skill.lower() in jd_text:
            matched.append(skill)
        else:
            others.append(skill)

    return [*matched, *others], matched


def _score_relevance(text: str, jd_keywords: set[str]) -> int:
    lowered = text.lower()
    return sum(1 for kw in jd_keywords if kw in lowered)


def _build_deterministic_materials(
    profile: CareerProfileResponse,
    job: JobDetailResponse,
    highlighted_skills: list[str],
    matched_ats: list[str],
    ranked_experience: list[TailoredExperienceItem],
    ranked_projects: list[TailoredProjectItem],
) -> dict[str, Any]:
    candidate_name = profile.full_name or "Candidate"
    headline = profile.headline or f"Candidate targeting {job.title}"
    top_skills_str = ", ".join(matched_ats[:6] or highlighted_skills[:6])

    if profile.summary and profile.summary.strip():
        summary = profile.summary.strip()
    elif top_skills_str:
        exp_phrase = (
            f"with {profile.years_of_experience:g} years of hands-on experience "
            if profile.years_of_experience is not None
            else ""
        )
        summary = (
            f"{headline} {exp_phrase}focused on {top_skills_str}. "
            f"Experienced in building full-stack web applications and collaborating on clean, production-ready features aligned with {job.company}'s {job.title} requirements."
        )
    else:
        summary = f"{headline} applying for the {job.title} opportunity at {job.company}."

    project_line = ""
    if ranked_projects:
        top_proj = ranked_projects[0]
        proj_tech = ", ".join(top_proj.tech_stack[:5])
        project_line = (
            f"\n\nIn my project work — such as {top_proj.title}"
            + (f" ({proj_tech})" if proj_tech else "")
            + (f", where I worked on {top_proj.description}" if top_proj.description else "")
            + " — I focused on reliable engineering, clean architecture, and practical problem-solving."
        )

    exp_line = ""
    if ranked_experience:
        top_exp = ranked_experience[0]
        exp_line = (
            f" Previously, as {top_exp.role_title} at {top_exp.company}, "
            f"I contributed directly to software delivery and real-world workflows."
        )

    skills_clause = (
        f"with hands-on experience in {top_skills_str}"
        if top_skills_str
        else "with relevant full-stack development experience"
    )

    cover_letter = (
        f"Dear Hiring Team at {job.company},\n\n"
        f"I am writing to express my interest in the {job.title} position at {job.company}. "
        f"As a {headline} {skills_clause}, I am excited about the opportunity to contribute to your engineering team."
        f"{exp_line}"
        f"{project_line}\n\n"
        f"I would welcome the chance to discuss how my background aligns with your goals for the {job.title} role. "
        f"Thank you for your time and consideration.\n\n"
        f"Sincerely,\n{candidate_name}"
    )

    return {
        "headline": headline,
        "tailored_summary": summary,
        "experience": ranked_experience,
        "projects": ranked_projects,
        "cover_letter_subject": f"Application for {job.title} — {candidate_name}",
        "cover_letter_content": cover_letter,
        "method": "deterministic",
    }


async def _call_gemini_studio(
    prompt_payload: str,
    settings: Settings,
) -> dict[str, Any]:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent"
    )
    payload = {
        "system_instruction": {"parts": [{"text": STUDIO_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt_payload}]}],
        "generationConfig": {
            "temperature": 0.2,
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
    return json.loads(text_output)


async def _call_groq_studio(
    prompt_payload: str,
    settings: Settings,
) -> dict[str, Any]:
    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": settings.GROQ_MODEL,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": STUDIO_SYSTEM_PROMPT},
            {"role": "user", "content": prompt_payload},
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
    return json.loads(data["choices"][0]["message"]["content"])


async def generate_tailored_materials(
    profile: CareerProfileResponse,
    job: JobDetailResponse,
    settings: Settings,
) -> dict[str, Any]:
    verified_skills = _collect_verified_skills(profile)
    highlighted_skills, matched_ats = _rank_skills_for_job(verified_skills, job)
    jd_keywords = {_canon(s) for s in job.required_skills}

    ranked_experience = sorted(
        [
            TailoredExperienceItem(
                company=exp.company,
                role_title=exp.role_title,
                start_date=exp.start_date,
                end_date="Present" if exp.is_current else exp.end_date,
                highlights=list(exp.highlights),
            )
            for exp in profile.experience
        ],
        key=lambda e: _score_relevance(
            f"{e.role_title} {' '.join(e.highlights)}", jd_keywords
        ),
        reverse=True,
    )

    ranked_projects = sorted(
        [
            TailoredProjectItem(
                title=proj.title,
                description=proj.description,
                tech_stack=list(proj.tech_stack),
                highlights=list(proj.highlights),
            )
            for proj in profile.projects
        ],
        key=lambda p: _score_relevance(
            f"{p.title} {p.description or ''} {' '.join(p.tech_stack)}", jd_keywords
        ),
        reverse=True,
    )

    base_result = _build_deterministic_materials(
        profile=profile,
        job=job,
        highlighted_skills=highlighted_skills,
        matched_ats=matched_ats,
        ranked_experience=ranked_experience,
        ranked_projects=ranked_projects,
    )

    llm_prompt = json.dumps(
        {
            "target_job": {
                "title": job.title,
                "company": job.company,
                "required_skills": job.required_skills,
                "description": job.description[:4000],
            },
            "verified_candidate": {
                "full_name": profile.full_name,
                "headline": profile.headline,
                "summary": profile.summary,
                "years_of_experience": profile.years_of_experience,
                "verified_skills": highlighted_skills,
                "experience": [e.model_dump() for e in ranked_experience],
                "projects": [p.model_dump() for p in ranked_projects],
                "education": [e.model_dump() for e in profile.education],
            },
        },
        ensure_ascii=False,
    )

    llm_raw: dict[str, Any] | None = None
    method = "deterministic"
    if settings.GEMINI_API_KEY:
        try:
            llm_raw = await _call_gemini_studio(llm_prompt, settings)
            method = "gemini"
        except Exception as exc:
            logger.warning("Gemini Resume Studio failed, trying Groq/fallback: %s", exc)

    if llm_raw is None and settings.GROQ_API_KEY:
        try:
            llm_raw = await _call_groq_studio(llm_prompt, settings)
            method = "groq"
        except Exception as exc:
            logger.warning("Groq Resume Studio failed, using deterministic fallback: %s", exc)

    if llm_raw:
        if isinstance(llm_raw.get("headline"), str) and llm_raw["headline"].strip():
            base_result["headline"] = llm_raw["headline"].strip()[:200]
        if (
            isinstance(llm_raw.get("tailored_summary"), str)
            and llm_raw["tailored_summary"].strip()
        ):
            base_result["tailored_summary"] = llm_raw["tailored_summary"].strip()[:2500]
        if (
            isinstance(llm_raw.get("cover_letter_subject"), str)
            and llm_raw["cover_letter_subject"].strip()
        ):
            base_result["cover_letter_subject"] = llm_raw["cover_letter_subject"].strip()[:250]
        if (
            isinstance(llm_raw.get("cover_letter_content"), str)
            and llm_raw["cover_letter_content"].strip()
        ):
            base_result["cover_letter_content"] = llm_raw["cover_letter_content"].strip()[:8000]

        exp_hl = llm_raw.get("experience_highlights")
        if isinstance(exp_hl, list):
            for idx, exp in enumerate(ranked_experience):
                if idx < len(exp_hl) and isinstance(exp_hl[idx], list):
                    cleaned = [str(b).strip() for b in exp_hl[idx] if str(b).strip()]
                    if cleaned:
                        exp.highlights = cleaned[:5]

        proj_hl = llm_raw.get("project_highlights")
        if isinstance(proj_hl, list):
            for idx, proj in enumerate(ranked_projects):
                if idx < len(proj_hl) and isinstance(proj_hl[idx], list):
                    cleaned = [str(b).strip() for b in proj_hl[idx] if str(b).strip()]
                    if cleaned:
                        proj.highlights = cleaned[:5]

        base_result["method"] = method

    base_result["highlighted_skills"] = highlighted_skills
    base_result["ats_keywords_matched"] = matched_ats
    return base_result


def build_ats_resume_pdf(
    profile: CareerProfileResponse,
    tailored: TailoredResumeResponse,
) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)  # A4
    margin_x = 48
    max_y = 790
    y = 50

    def ensure_space(needed: int = 24) -> None:
        nonlocal page, y
        if y + needed > max_y:
            page = doc.new_page(width=595, height=842)
            y = 50

    def draw_wrapped(
        text: str,
        fontsize: float = 10.0,
        fontname: str = "helv",
        width_chars: int = 88,
        line_gap: int = 14,
    ) -> None:
        nonlocal y
        for paragraph in text.splitlines() or [""]:
            wrapped = textwrap.wrap(paragraph, width=width_chars) or [""]
            for line in wrapped:
                ensure_space(line_gap)
                page.insert_text((margin_x, y), line, fontsize=fontsize, fontname=fontname)
                y += line_gap

    def draw_section_header(title: str) -> None:
        nonlocal y
        y += 6
        ensure_space(28)
        page.insert_text((margin_x, y), title.upper(), fontsize=11, fontname="hebo")
        y += 4
        page.draw_line((margin_x, y), (595 - margin_x, y), width=0.6)
        y += 14

    name = (profile.full_name or "Candidate").strip()
    page.insert_text((margin_x, y), name, fontsize=18, fontname="hebo")
    y += 18

    if tailored.headline:
        draw_wrapped(tailored.headline, fontsize=11, fontname="helv", line_gap=15)

    contact_parts = [
        p
        for p in [
            profile.email,
            profile.phone,
            profile.location,
            profile.linkedin_url,
            profile.github_url,
        ]
        if p
    ]
    if contact_parts:
        draw_wrapped(" | ".join(contact_parts), fontsize=9, width_chars=96, line_gap=13)

    if tailored.tailored_summary:
        draw_section_header("Summary")
        draw_wrapped(tailored.tailored_summary, fontsize=10, line_gap=14)

    if tailored.highlighted_skills:
        draw_section_header("Technical Skills")
        draw_wrapped(", ".join(tailored.highlighted_skills), fontsize=10, line_gap=14)

    if tailored.tailored_experience:
        draw_section_header("Experience")
        for exp in tailored.tailored_experience:
            dates = " - ".join(p for p in [exp.start_date, exp.end_date] if p)
            header = f"{exp.role_title} | {exp.company}" + (f" ({dates})" if dates else "")
            draw_wrapped(header, fontsize=10, fontname="hebo", line_gap=14)
            for bullet in exp.highlights:
                draw_wrapped(f"- {bullet}", fontsize=9.5, width_chars=86, line_gap=13)
            y += 4

    if tailored.tailored_projects:
        draw_section_header("Projects")
        for proj in tailored.tailored_projects:
            tech = f" [{', '.join(proj.tech_stack)}]" if proj.tech_stack else ""
            draw_wrapped(f"{proj.title}{tech}", fontsize=10, fontname="hebo", line_gap=14)
            if proj.description:
                draw_wrapped(proj.description, fontsize=9.5, width_chars=88, line_gap=13)
            for bullet in proj.highlights:
                draw_wrapped(f"- {bullet}", fontsize=9.5, width_chars=86, line_gap=13)
            y += 4

    if profile.education:
        draw_section_header("Education")
        for edu in profile.education:
            degree_part = " - ".join(p for p in [edu.degree, edu.field_of_study] if p)
            years = " - ".join(p for p in [edu.start_year, edu.end_year] if p)
            line = " | ".join(p for p in [edu.institution, degree_part, years, edu.grade] if p)
            draw_wrapped(line, fontsize=9.5, line_gap=13)

    if profile.certifications:
        draw_section_header("Certifications")
        draw_wrapped(", ".join(profile.certifications), fontsize=9.5, line_gap=13)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes