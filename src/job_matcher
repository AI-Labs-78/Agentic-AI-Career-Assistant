"""Job description matching module powered by the configured Gemini model."""

from typing import Any

from src.llm_utils import invoke_llm_json
from src.prompts import JOB_MATCH_PROMPT


def _clamp_int(value: Any, minimum: int, maximum: int) -> int:
    """Safely convert a score value to an integer within [minimum, maximum]."""
    try:
        numeric = round(float(value))
    except (TypeError, ValueError):
        return minimum
    return max(minimum, min(maximum, numeric))


def _normalize_match_scores(match_data: dict[str, Any]) -> dict[str, Any]:
    """Clamp score breakdown fields and keep overall_match_score consistent."""
    raw_breakdown = match_data.get("score_breakdown")
    breakdown = raw_breakdown if isinstance(raw_breakdown, dict) else {}

    normalized_breakdown = {
        "technical_skills": _clamp_int(breakdown.get("technical_skills"), 0, 50),
        "projects_and_experience": _clamp_int(
            breakdown.get("projects_and_experience"), 0, 25
        ),
        "education_and_qualifications": _clamp_int(
            breakdown.get("education_and_qualifications"), 0, 15
        ),
        "other_requirements": _clamp_int(breakdown.get("other_requirements"), 0, 10),
    }

    match_data["score_breakdown"] = normalized_breakdown

    if raw_breakdown and isinstance(raw_breakdown, dict):
        # Ensure the headline score transparently equals the sum of its components.
        match_data["overall_match_score"] = sum(normalized_breakdown.values())
    else:
        match_data["overall_match_score"] = _clamp_int(
            match_data.get("overall_match_score"), 0, 100
        )

    return match_data


def match_resume_to_job(resume_text: str, job_description: str) -> dict[str, Any]:
    """Compare extracted resume text against a job description using Gemini.

    Reuses the centralized Gemini client via src.llm_utils.invoke_llm_json()
    and never logs or exposes API keys or resume contents.
    """
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError(
            "Resume text is missing. Please upload and analyse your resume first."
        )

    if not isinstance(job_description, str) or not job_description.strip():
        raise ValueError("Please paste a job description before analysing the match.")

    # Use .replace() instead of .format() so JSON braces in the prompt or
    # candidate resume/JD text never trigger KeyError.
    prompt = (
        JOB_MATCH_PROMPT.replace("{resume_text}", resume_text.strip())
        .replace("{job_description}", job_description.strip())
    )

    match_data = invoke_llm_json(prompt, task_label="job matching")
    return _normalize_match_scores(match_data)
