"""Personalized AI learning roadmap generator using the configured Gemini model."""

import math
from typing import Any

from src.llm_utils import clean_str_list as _clean_str_list
from src.llm_utils import invoke_llm_json
from src.prompts import LEARNING_ROADMAP_PROMPT

ALLOWED_SKILL_LEVELS = ("Beginner", "Intermediate", "Advanced")
ALLOWED_DURATIONS = (30, 60, 90)
MIN_DAILY_HOURS = 0.5
MAX_DAILY_HOURS = 12.0


def _build_candidate_context(
    target_role: str,
    skill_level: str,
    daily_hours: float,
    duration_days: int,
    resume_data: dict[str, Any] | None,
    job_match_data: dict[str, Any] | None,
    job_research_data: dict[str, Any] | None,
    manual_skills: str,
) -> tuple[str, list[str]]:
    """Build a non-PII structured context block from all available app inputs."""
    sections = [
        f"Target job role: {target_role}",
        f"Self-reported skill level: {skill_level}",
        f"Daily available learning hours: {daily_hours}",
        f"Learning duration: {duration_days} days",
    ]
    sources_used: list[str] = []

    if isinstance(resume_data, dict) and resume_data:
        sources_used.append("Resume analysis")
        resume_lines = ["", "### Candidate Resume Profile (contact PII omitted)"]

        summary = resume_data.get("professional_summary")
        if isinstance(summary, str) and summary.strip():
            resume_lines.append(f"Summary: {summary.strip()}")

        education = resume_data.get("education")
        if isinstance(education, list):
            edu_items = []
            for item in education:
                if isinstance(item, dict):
                    degree = str(item.get("degree") or "").strip()
                    year = str(item.get("year") or "").strip()
                    if degree:
                        edu_items.append(f"{degree} ({year})" if year else degree)
            if edu_items:
                resume_lines.append(f"Education: {', '.join(edu_items)}")

        tech_skills = resume_data.get("technical_skills")
        if isinstance(tech_skills, dict):
            for key, label in (
                ("programming_languages", "Programming languages"),
                ("libraries_and_frameworks", "Libraries & frameworks"),
                ("databases", "Databases"),
                ("tools_and_platforms", "Tools & platforms"),
                ("other_skills", "Other skills"),
            ):
                cleaned = _clean_str_list(tech_skills.get(key))
                if cleaned:
                    resume_lines.append(f"{label}: {', '.join(cleaned)}")

        projects = resume_data.get("projects")
        if isinstance(projects, list):
            proj_items = []
            for proj in projects:
                if isinstance(proj, dict):
                    name = str(proj.get("name") or "").strip()
                    desc = str(proj.get("description") or "").strip()
                    techs = _clean_str_list(proj.get("technologies"))
                    if name:
                        detail = f"{name}"
                        if techs:
                            detail += f" [tech: {', '.join(techs)}]"
                        if desc:
                            detail += f" — {desc[:180]}"
                        proj_items.append(detail)
            if proj_items:
                resume_lines.append("Projects:\n" + "\n".join(f"- {p}" for p in proj_items))

        experience = resume_data.get("work_experience")
        if isinstance(experience, list):
            exp_items = []
            for job in experience:
                if isinstance(job, dict):
                    role = str(job.get("role") or "").strip()
                    duration = str(job.get("duration") or "").strip()
                    if role:
                        exp_items.append(f"{role} ({duration})" if duration else role)
            if exp_items:
                resume_lines.append(f"Work experience: {'; '.join(exp_items)}")

        certs = _clean_str_list(resume_data.get("certifications"))
        if certs:
            resume_lines.append(f"Certifications: {', '.join(certs)}")

        sections.extend(resume_lines)

    if isinstance(job_match_data, dict) and job_match_data:
        sources_used.append("Job description match")
        match_lines = ["", "### Prior Job Description Match Results"]
        score = job_match_data.get("overall_match_score")
        if score is not None:
            match_lines.append(f"Overall match score: {score}/100")
        for key, label in (
            ("matching_technical_skills", "Matching skills"),
            ("missing_technical_skills", "Missing skills"),
            ("skills_not_mentioned_in_resume", "Skills not mentioned in resume"),
            ("important_requirements_not_demonstrated", "Requirements not demonstrated"),
            ("suggested_topics_to_learn", "Previously suggested topics"),
        ):
            cleaned = _clean_str_list(job_match_data.get(key))
            if cleaned:
                match_lines.append(f"{label}: {', '.join(cleaned)}")

        partial = job_match_data.get("partially_demonstrated_skills")
        if isinstance(partial, list):
            partial_names = [
                str(item.get("skill")).strip()
                for item in partial
                if isinstance(item, dict) and item.get("skill")
            ]
            if partial_names:
                match_lines.append(f"Partially demonstrated skills: {', '.join(partial_names)}")

        sections.extend(match_lines)

    if isinstance(job_research_data, dict) and job_research_data:
        sources_used.append("Live job research")
        research_lines = ["", "### Live Job Research Insights"]
        for key, label in (
            ("commonly_requested_skills", "Commonly requested skills"),
            ("skills_to_improve", "Skills to improve"),
        ):
            cleaned = _clean_str_list(job_research_data.get(key))
            if cleaned:
                research_lines.append(f"{label}: {', '.join(cleaned)}")
        sections.extend(research_lines)

    clean_manual = manual_skills.strip() if isinstance(manual_skills, str) else ""
    if clean_manual:
        sources_used.append("Manual input")
        sections.extend(["", "### Additional User-Provided Skills / Background", clean_manual])

    if not sources_used:
        sources_used.append("Target role & skill level only")
        sections.extend(
            [
                "",
                "No resume, job match, or live job research was provided. "
                "Generate a realistic general roadmap for the target role and "
                "explicitly note that skill gaps are based on typical role expectations "
                "rather than a verified resume.",
            ]
        )

    return "\n".join(sections), sources_used


def _normalize_roadmap(
    roadmap_data: dict[str, Any],
    duration_days: int,
    daily_hours: float,
    target_role: str,
    skill_level: str,
    sources_used: list[str],
) -> dict[str, Any]:
    """Enforce duration bounds, safe URLs, and consistent milestone IDs."""
    max_phases = duration_days // 30
    expected_weeks = math.ceil(duration_days / 7)
    max_weeks = expected_weeks

    # Enforce strict phase count matching 30 / 60 / 90 days.
    raw_phases = roadmap_data.get("roadmap_phases")
    phases = [p for p in raw_phases if isinstance(p, dict)] if isinstance(raw_phases, list) else []
    roadmap_data["roadmap_phases"] = phases[:max_phases]

    # Cap weekly schedule cleanly to the selected duration.
    raw_weeks = roadmap_data.get("weekly_schedule")
    weeks = [w for w in raw_weeks if isinstance(w, dict)] if isinstance(raw_weeks, list) else []
    roadmap_data["weekly_schedule"] = weeks[:max_weeks]

    # Keep only valid http(s) resource URLs.
    raw_resources = roadmap_data.get("learning_resources")
    clean_resources: list[dict[str, Any]] = []
    if isinstance(raw_resources, list):
        for res in raw_resources:
            if not isinstance(res, dict):
                continue
            url = str(res.get("url") or "").strip()
            res["url"] = url if url.startswith(("http://", "https://")) else ""
            clean_resources.append(res)
    roadmap_data["learning_resources"] = clean_resources

    # Ensure every milestone has a stable unique ID for Streamlit checkboxes.
    raw_milestones = roadmap_data.get("progress_milestones")
    clean_milestones: list[dict[str, Any]] = []
    if isinstance(raw_milestones, list):
        for idx, ms in enumerate(raw_milestones, start=1):
            if not isinstance(ms, dict):
                continue
            ms_id = str(ms.get("id") or f"m{idx}").strip()
            ms["id"] = f"{idx}_{ms_id}"
            clean_milestones.append(ms)
    roadmap_data["progress_milestones"] = clean_milestones

    # Ensure disclaimer always notes no employment guarantee and link verification.
    disclaimers = _clean_str_list(roadmap_data.get("disclaimer_notes"))
    if not any("guarantee" in d.lower() for d in disclaimers):
        disclaimers.append(
            "This roadmap supports structured skill development and does not guarantee job placement or interviews."
        )
    if not any("link" in d.lower() or "url" in d.lower() for d in disclaimers):
        disclaimers.append(
            "Please verify external resource links and current documentation versions before relying on them."
        )
    roadmap_data["disclaimer_notes"] = disclaimers

    # Ground-truth metadata computed in Python.
    roadmap_data["target_role"] = target_role
    roadmap_data["skill_level"] = skill_level
    roadmap_data["daily_hours"] = daily_hours
    roadmap_data["duration_days"] = duration_days
    roadmap_data["total_planned_hours"] = round(duration_days * daily_hours, 1)
    roadmap_data["expected_weeks"] = expected_weeks
    roadmap_data["context_sources_used"] = sources_used

    return roadmap_data


def generate_learning_roadmap(
    target_role: str,
    skill_level: str = "Beginner",
    daily_hours: float = 2.0,
    duration_days: int = 60,
    resume_data: dict[str, Any] | None = None,
    job_match_data: dict[str, Any] | None = None,
    job_research_data: dict[str, Any] | None = None,
    manual_skills: str = "",
) -> dict[str, Any]:
    """Generate a personalized learning roadmap using the existing Gemini config.

    Reuses src.config.get_llm() with no duplicate model instances and never
    exposes API keys or contact PII.
    """
    clean_role = target_role.strip() if isinstance(target_role, str) else ""
    clean_level = skill_level.strip() if isinstance(skill_level, str) else "Beginner"

    if not clean_role:
        raise ValueError("Please enter a target job role.")
    if clean_level not in ALLOWED_SKILL_LEVELS:
        raise ValueError(
            f"Invalid skill level '{clean_level}'. Choose one of: {', '.join(ALLOWED_SKILL_LEVELS)}."
        )
    if duration_days not in ALLOWED_DURATIONS:
        raise ValueError(
            f"Invalid duration '{duration_days}'. Choose 30, 60, or 90 days."
        )
    try:
        hours_float = float(daily_hours)
    except (TypeError, ValueError) as exc:
        raise ValueError("Daily learning hours must be a valid number.") from exc
    if not (MIN_DAILY_HOURS <= hours_float <= MAX_DAILY_HOURS):
        raise ValueError(
            f"Daily learning hours must be between {MIN_DAILY_HOURS} and {MAX_DAILY_HOURS}."
        )

    total_hours = round(duration_days * hours_float, 1)
    expected_weeks = math.ceil(duration_days / 7)

    candidate_context, sources_used = _build_candidate_context(
        target_role=clean_role,
        skill_level=clean_level,
        daily_hours=hours_float,
        duration_days=duration_days,
        resume_data=resume_data,
        job_match_data=job_match_data,
        job_research_data=job_research_data,
        manual_skills=manual_skills,
    )

    prompt = (
        LEARNING_ROADMAP_PROMPT.replace("{duration_days}", str(duration_days))
        .replace("{total_hours}", str(total_hours))
        .replace("{expected_weeks}", str(expected_weeks))
        .replace("{daily_hours}", str(hours_float))
        .replace("{candidate_context}", candidate_context)
    )

    roadmap_data = invoke_llm_json(prompt, task_label="learning roadmap generation")

    return _normalize_roadmap(
        roadmap_data=roadmap_data,
        duration_days=duration_days,
        daily_hours=hours_float,
        target_role=clean_role,
        skill_level=clean_level,
        sources_used=sources_used,
    )
