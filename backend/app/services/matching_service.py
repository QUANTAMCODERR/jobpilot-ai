from pydantic import BaseModel, Field, model_validator

from app.integrations.job_sources.base import NormalizedJobRecord
from app.integrations.job_sources.normalizer import (
    GLOBAL_OR_INDIA_REMOTE_MARKERS,
    INDIA_LOCATION_KEYWORDS,
    SKILL_ALIASES,
)
from app.schemas.resume import CareerProfileResponse


class MatchWeights(BaseModel):
    skills: float = Field(default=0.35, ge=0, le=1)
    experience: float = Field(default=0.25, ge=0, le=1)
    role: float = Field(default=0.20, ge=0, le=1)
    education: float = Field(default=0.10, ge=0, le=1)
    location: float = Field(default=0.10, ge=0, le=1)

    @model_validator(mode="after")
    def validate_sum(self) -> "MatchWeights":
        total = self.skills + self.experience + self.role + self.education + self.location
        if abs(total - 1.0) > 0.01:
            raise ValueError("Matching weights must sum to 1.0.")
        return self


class MatchScoreBreakdown(BaseModel):
    skills_score: float
    experience_score: float
    role_score: float
    education_score: float
    location_score: float
    total_score: float
    weights_used: dict[str, float]
    matched_skills: list[str]
    missing_skills: list[str]
    unknown_factors: list[str]
    match_explanation: str
    is_recommended: bool


def _canonicalize_skill(skill: str) -> str:
    cleaned = skill.strip().lower()
    if cleaned in SKILL_ALIASES:
        return SKILL_ALIASES[cleaned].lower()
    return cleaned


def _dedupe_skills(skills: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for s in skills:
        cleaned = s.strip()
        if not cleaned:
            continue
        canon = _canonicalize_skill(cleaned)
        if canon not in seen:
            seen.add(canon)
            display = SKILL_ALIASES.get(cleaned.lower(), cleaned)
            unique.append(display)
    return unique


def calculate_job_match(
    job: NormalizedJobRecord,
    career_profile: CareerProfileResponse | None,
    candidate_yoe_fallback: float | None,
    candidate_headline_fallback: str | None,
    target_roles: list[str],
    target_locations: list[str],
    min_threshold: float = 70.0,
    weights: MatchWeights | None = None,
) -> MatchScoreBreakdown:
    w = weights or MatchWeights()
    unknown_factors: list[str] = []

    # 1. Skills Match (S - 35%)
    candidate_skill_map: dict[str, str] = {}
    if career_profile is not None:
        raw_candidate_skills = [
            *career_profile.technologies,
            *[s.skill_name for s in career_profile.skills],
            *[tech for p in career_profile.projects for tech in p.tech_stack],
        ]
        for s in raw_candidate_skills:
            if s.strip():
                candidate_skill_map[_canonicalize_skill(s)] = s.strip()

    job_skills = _dedupe_skills([*job.required_skills, *job.preferred_skills])
    matched_skills: list[str] = []
    missing_skills: list[str] = []

    if not candidate_skill_map:
        skills_score = 40.0
        unknown_factors.append("candidate_skills_missing")
        missing_skills = job_skills[:10]
    elif not job_skills:
        skills_score = 50.0
        unknown_factors.append("job_skills_unspecified")
    else:
        for req in job_skills:
            canon = _canonicalize_skill(req)
            if canon in candidate_skill_map:
                matched_skills.append(req)
            else:
                missing_skills.append(req)
        skills_score = round((len(matched_skills) / len(job_skills)) * 100.0, 2)

    # 2. Experience Match (E - 25%)
    candidate_yoe = (
        career_profile.years_of_experience
        if career_profile and career_profile.years_of_experience is not None
        else candidate_yoe_fallback
    )

    if candidate_yoe is None and job.min_experience is None:
        experience_score = 50.0
        unknown_factors.append("candidate_and_job_experience_unknown")
    elif candidate_yoe is None:
        experience_score = 50.0
        unknown_factors.append("candidate_experience_unknown")
    elif job.min_experience is None:
        experience_score = 50.0
        unknown_factors.append("job_experience_unknown")
    else:
        if candidate_yoe >= job.min_experience:
            if job.max_experience is not None and candidate_yoe > job.max_experience + 4:
                experience_score = 80.0
            else:
                experience_score = 100.0
        elif job.min_experience > 0:
            experience_score = round(
                max(10.0, (candidate_yoe / job.min_experience) * 100.0), 2
            )
        else:
            experience_score = 100.0

    # 3. Role Relevance (R - 20%)
    title_lower = job.title.lower()
    headline = (
        career_profile.headline
        if career_profile and career_profile.headline
        else candidate_headline_fallback
    )
    role_phrases = [r.strip().lower() for r in target_roles if r.strip()]
    if headline:
        role_phrases.append(headline.strip().lower())

    primary_keywords = {"frontend", "front-end", "react", "mern", "next.js", "nextjs"}
    secondary_keywords = {"full stack", "full-stack", "fullstack", "javascript", "typescript", "web developer", "ui"}

    if any(phrase in title_lower for phrase in role_phrases):
        role_score = 100.0
    elif any(kw in title_lower for kw in primary_keywords):
        role_score = 90.0
    elif any(kw in title_lower for kw in secondary_keywords):
        role_score = 75.0
    elif any(kw in job.description.lower() for kw in primary_keywords):
        role_score = 55.0
    else:
        role_score = 30.0

    # 4. Education Match (Q - 10%)
    jd_lower = job.description.lower()
    degree_markers = ("bachelor", "b.tech", "b.e", "mca", "bca", "master", "computer science", "degree")
    jd_requires_degree = any(marker in jd_lower for marker in degree_markers)
    candidate_edu = career_profile.education if career_profile else []

    if not jd_requires_degree and not candidate_edu:
        education_score = 50.0
        unknown_factors.append("education_unspecified")
    elif not jd_requires_degree:
        education_score = 65.0
        unknown_factors.append("job_education_unspecified")
    elif not candidate_edu:
        education_score = 30.0
        unknown_factors.append("candidate_education_missing")
    else:
        edu_text = " ".join(
            f"{e.degree or ''} {e.field_of_study or ''} {e.institution}"
            for e in candidate_edu
        ).lower()
        tech_degrees = ("mca", "bca", "b.tech", "b.e", "computer", "software", "it", "science", "engineering")
        education_score = 100.0 if any(d in edu_text for d in tech_degrees) else 75.0

    # 5. Location Match (L - 10%)
    loc_lower = (job.location or "").lower()
    wants_india = any("india" in l.lower() for l in target_locations)
    wants_remote = any("remote" in l.lower() for l in target_locations)

    is_india_loc = any(city in loc_lower for city in INDIA_LOCATION_KEYWORDS)
    is_open_remote = job.is_remote and (
        not loc_lower
        or "remote" in loc_lower
        or any(marker in loc_lower for marker in GLOBAL_OR_INDIA_REMOTE_MARKERS)
    )

    if (wants_india and is_india_loc) or (wants_remote and is_open_remote):
        location_score = 100.0
    elif job.is_remote and wants_remote:
        location_score = 60.0
        unknown_factors.append("remote_region_unclear")
    else:
        location_score = 15.0

    total_score = round(
        w.skills * skills_score
        + w.experience * experience_score
        + w.role * role_score
        + w.education * education_score
        + w.location * location_score,
        2,
    )

    is_recommended = total_score >= min_threshold

    explanation_parts = [
        f"Skills {skills_score:.0f}% ({len(matched_skills)} matched)",
        f"Experience {experience_score:.0f}%",
        f"Role {role_score:.0f}%",
        f"Education {education_score:.0f}%",
        f"Location {location_score:.0f}%",
    ]
    if unknown_factors:
        explanation_parts.append(f"Unknown: {', '.join(unknown_factors)}")
    explanation_parts.append(
        "Note: Match score is a relevance estimate, not a hiring probability."
    )

    return MatchScoreBreakdown(
        skills_score=skills_score,
        experience_score=experience_score,
        role_score=role_score,
        education_score=education_score,
        location_score=location_score,
        total_score=total_score,
        weights_used=w.model_dump(),
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        unknown_factors=unknown_factors,
        match_explanation=" | ".join(explanation_parts),
        is_recommended=is_recommended,
    )