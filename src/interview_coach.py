"""AI mock interview question generation, evaluation, and reporting module."""

from typing import Any

from src.llm_utils import clean_str_list as _clean_str_list
from src.llm_utils import invoke_llm_json as _invoke_gemini_json
from src.prompts import (
    INTERVIEW_ANSWER_EVAL_PROMPT,
    INTERVIEW_QUESTIONS_PROMPT,
    INTERVIEW_REPORT_PROMPT,
)

ALLOWED_EXPERIENCE_LEVELS = ("Fresher", "0–2 years", "2–5 years")
ALLOWED_INTERVIEW_CATEGORIES = (
    "Technical",
    "HR",
    "Project-based",
    "Scenario-based",
    "Behavioural",
    "Mixed interview",
)
ALLOWED_DIFFICULTY_LEVELS = ("Easy", "Medium", "Hard")
ALLOWED_QUESTION_COUNTS = (5, 10, 15)


def _clamp_score(value: Any, minimum: int = 0, maximum: int = 10) -> int:
    """Safely convert a score to an integer within [minimum, maximum]."""
    try:
        numeric = round(float(value))
    except (TypeError, ValueError):
        return minimum
    return max(minimum, min(maximum, numeric))


def build_interview_context(
    resume_data: dict[str, Any] | None = None,
    job_match_data: dict[str, Any] | None = None,
    job_research_data: dict[str, Any] | None = None,
) -> tuple[str, list[str]]:
    """Build a compact, non-PII candidate context summary for interviews.

    Intentionally excludes personal contact details (name, email, phone).
    """
    sections: list[str] = []
    sources_used: list[str] = []

    if isinstance(resume_data, dict) and resume_data:
        sources_used.append("Resume analysis")
        lines = ["### Candidate Resume (contact PII omitted)"]

        summary = resume_data.get("professional_summary")
        if isinstance(summary, str) and summary.strip():
            lines.append(f"Summary: {summary.strip()}")

        education = resume_data.get("education")
        if isinstance(education, list):
            edu_parts = []
            for item in education:
                if isinstance(item, dict):
                    degree = str(item.get("degree") or "").strip()
                    year = str(item.get("year") or "").strip()
                    if degree:
                        edu_parts.append(f"{degree} ({year})" if year else degree)
            if edu_parts:
                lines.append(f"Education: {', '.join(edu_parts)}")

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
                    lines.append(f"{label}: {', '.join(cleaned)}")

        projects = resume_data.get("projects")
        if isinstance(projects, list):
            proj_lines = []
            for proj in projects:
                if isinstance(proj, dict):
                    name = str(proj.get("name") or "").strip()
                    desc = str(proj.get("description") or "").strip()
                    techs = _clean_str_list(proj.get("technologies"))
                    if name:
                        entry = f"- {name}"
                        if techs:
                            entry += f" [technologies: {', '.join(techs)}]"
                        if desc:
                            entry += f": {desc[:220]}"
                        proj_lines.append(entry)
            if proj_lines:
                lines.append("Projects:\n" + "\n".join(proj_lines))

        experience = resume_data.get("work_experience")
        if isinstance(experience, list):
            exp_lines = []
            for job in experience:
                if isinstance(job, dict):
                    role = str(job.get("role") or "").strip()
                    company = str(job.get("company") or "").strip()
                    duration = str(job.get("duration") or "").strip()
                    resps = _clean_str_list(job.get("responsibilities"))
                    if role or company:
                        header = f"- {role or 'Role'}"
                        if company:
                            header += f" at {company}"
                        if duration:
                            header += f" ({duration})"
                        if resps:
                            header += f": {'; '.join(resps[:3])}"
                        exp_lines.append(header)
            if exp_lines:
                lines.append("Work / Internship Experience:\n" + "\n".join(exp_lines))

        certs = _clean_str_list(resume_data.get("certifications"))
        if certs:
            lines.append(f"Certifications: {', '.join(certs)}")

        sections.extend(lines)

    if isinstance(job_match_data, dict) and job_match_data:
        sources_used.append("Job description match")
        match_lines = ["", "### Target Job Match Requirements"]
        for key, label in (
            ("matching_technical_skills", "Matching skills"),
            ("missing_technical_skills", "Missing skills"),
            ("important_requirements_not_demonstrated", "Undemonstrated requirements"),
        ):
            cleaned = _clean_str_list(job_match_data.get(key))
            if cleaned:
                match_lines.append(f"{label}: {', '.join(cleaned)}")
        sections.extend(match_lines)

    if isinstance(job_research_data, dict) and job_research_data:
        sources_used.append("Live job research")
        research_lines = ["", "### Live Job Market Skills"]
        for key, label in (
            ("commonly_requested_skills", "Commonly requested skills"),
            ("skills_to_improve", "Skills to improve"),
        ):
            cleaned = _clean_str_list(job_research_data.get(key))
            if cleaned:
                research_lines.append(f"{label}: {', '.join(cleaned)}")
        sections.extend(research_lines)

    if not sources_used:
        sources_used.append("Role & difficulty only")
        sections.append(
            "No candidate resume or prior job analysis was provided. "
            "Do NOT invent candidate projects or experience."
        )

    return "\n".join(sections).strip(), sources_used


def generate_interview_questions(
    target_role: str,
    experience_level: str = "Fresher",
    category: str = "Mixed interview",
    difficulty: str = "Medium",
    num_questions: int = 5,
    resume_data: dict[str, Any] | None = None,
    job_match_data: dict[str, Any] | None = None,
    job_research_data: dict[str, Any] | None = None,
) -> tuple[list[dict[str, str]], str, list[str]]:
    """Generate a tailored set of interview questions using Gemini.

    Returns (questions, candidate_context_summary, context_sources_used).
    """
    clean_role = target_role.strip() if isinstance(target_role, str) else ""
    if not clean_role:
        raise ValueError("Please enter a target job role.")
    if experience_level not in ALLOWED_EXPERIENCE_LEVELS:
        raise ValueError(
            f"Invalid experience level '{experience_level}'. "
            f"Choose one of: {', '.join(ALLOWED_EXPERIENCE_LEVELS)}."
        )
    if category not in ALLOWED_INTERVIEW_CATEGORIES:
        raise ValueError(
            f"Invalid interview category '{category}'. "
            f"Choose one of: {', '.join(ALLOWED_INTERVIEW_CATEGORIES)}."
        )
    if difficulty not in ALLOWED_DIFFICULTY_LEVELS:
        raise ValueError(
            f"Invalid difficulty '{difficulty}'. "
            f"Choose one of: {', '.join(ALLOWED_DIFFICULTY_LEVELS)}."
        )
    if num_questions not in ALLOWED_QUESTION_COUNTS:
        raise ValueError(
            f"Invalid question count '{num_questions}'. Choose 5, 10, or 15."
        )

    context_summary, sources_used = build_interview_context(
        resume_data=resume_data,
        job_match_data=job_match_data,
        job_research_data=job_research_data,
    )

    prompt = (
        INTERVIEW_QUESTIONS_PROMPT.replace("{num_questions}", str(num_questions))
        .replace("{target_role}", clean_role)
        .replace("{experience_level}", experience_level)
        .replace("{category}", category)
        .replace("{difficulty}", difficulty)
        .replace("{candidate_context}", context_summary)
    )

    data = _invoke_gemini_json(prompt, task_label="interview question generation")
    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list) or not raw_questions:
        raise ValueError(
            "Gemini did not return any interview questions. Please try again."
        )

    questions: list[dict[str, str]] = []
    for idx, item in enumerate(raw_questions[:num_questions], start=1):
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question") or "").strip()
        if not q_text:
            continue
        questions.append(
            {
                "id": str(idx),
                "question": q_text,
                "category": str(item.get("category") or category).strip(),
                "difficulty": str(item.get("difficulty") or difficulty).strip(),
                "topic": str(item.get("topic") or clean_role).strip(),
                "focus_hint": str(item.get("focus_hint") or "").strip(),
            }
        )

    if not questions:
        raise ValueError(
            "Gemini returned unusable interview questions. Please try again."
        )

    return questions, context_summary, sources_used


def evaluate_interview_answer(
    question: str,
    candidate_answer: str,
    target_role: str,
    experience_level: str = "Fresher",
    difficulty: str = "Medium",
    candidate_context: str = "",
) -> dict[str, Any]:
    """Evaluate a single interview answer on 5 dimensions with a score out of 10."""
    clean_question = question.strip() if isinstance(question, str) else ""
    clean_answer = candidate_answer.strip() if isinstance(candidate_answer, str) else ""

    if not clean_question:
        raise ValueError("Interview question is missing.")
    if not clean_answer:
        raise ValueError("Please type your answer before clicking Submit Answer.")

    prompt = (
        INTERVIEW_ANSWER_EVAL_PROMPT.replace("{target_role}", target_role.strip())
        .replace("{experience_level}", experience_level)
        .replace("{difficulty}", difficulty)
        .replace("{question}", clean_question)
        .replace("{candidate_answer}", clean_answer)
        .replace(
            "{candidate_context}",
            candidate_context.strip() or "No resume context provided.",
        )
    )

    data = _invoke_gemini_json(prompt, task_label="answer evaluation")

    raw_criteria = data.get("criteria")
    criteria = raw_criteria if isinstance(raw_criteria, dict) else {}

    return {
        "score_out_of_10": _clamp_score(data.get("score_out_of_10"), 0, 10),
        "criteria": {
            "technical_correctness": str(criteria.get("technical_correctness") or "Not assessed.").strip(),
            "relevance": str(criteria.get("relevance") or "Not assessed.").strip(),
            "clarity": str(criteria.get("clarity") or "Not assessed.").strip(),
            "completeness": str(criteria.get("completeness") or "Not assessed.").strip(),
            "practical_understanding": str(criteria.get("practical_understanding") or "Not assessed.").strip(),
        },
        "what_was_good": _clean_str_list(data.get("what_was_good")),
        "what_was_missing": _clean_str_list(data.get("what_was_missing")),
        "how_to_improve": _clean_str_list(data.get("how_to_improve")),
        "stronger_answer_example": str(data.get("stronger_answer_example") or "").strip(),
    }


def generate_interview_report(
    target_role: str,
    experience_level: str,
    category: str,
    difficulty: str,
    qa_history: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate the final interview performance report with exact Python scoring."""
    if not isinstance(qa_history, list) or not qa_history:
        raise ValueError("Answer at least one question before generating the final report.")

    answered_entries = [
        entry
        for entry in qa_history
        if isinstance(entry, dict) and isinstance(entry.get("evaluation"), dict)
    ]
    if not answered_entries:
        raise ValueError("No evaluated answers are available yet.")

    total_questions = len(qa_history)
    answered_count = len(answered_entries)
    total_score = sum(
        _clamp_score(entry["evaluation"].get("score_out_of_10"), 0, 10)
        for entry in answered_entries
    )
    max_possible_score = answered_count * 10
    average_score = round(total_score / answered_count, 1) if answered_count else 0.0

    transcript_lines: list[str] = []
    for idx, entry in enumerate(answered_entries, start=1):
        eval_data = entry["evaluation"]
        transcript_lines.append(
            f"Q{idx} [{entry.get('category', category)} | {entry.get('topic', '')}]: {entry.get('question', '')}\n"
            f"Candidate answer: {entry.get('answer', '')}\n"
            f"Score: {eval_data.get('score_out_of_10', 0)}/10\n"
            f"Good: {', '.join(_clean_str_list(eval_data.get('what_was_good')))}\n"
            f"Missing: {', '.join(_clean_str_list(eval_data.get('what_was_missing')))}\n"
        )

    prompt = (
        INTERVIEW_REPORT_PROMPT.replace("{target_role}", target_role.strip())
        .replace("{experience_level}", experience_level)
        .replace("{category}", category)
        .replace("{difficulty}", difficulty)
        .replace("{answered_count}", str(answered_count))
        .replace("{total_questions}", str(total_questions))
        .replace("{total_score}", str(total_score))
        .replace("{max_possible_score}", str(max_possible_score))
        .replace("{average_score}", str(average_score))
        .replace("{interview_transcript}", "\n".join(transcript_lines))
    )

    data = _invoke_gemini_json(prompt, task_label="final interview report generation")

    return {
        "total_score": total_score,
        "max_possible_score": max_possible_score,
        "average_score": average_score,
        "answered_count": answered_count,
        "total_questions": total_questions,
        "summary": str(data.get("summary") or "").strip(),
        "strong_areas": _clean_str_list(data.get("strong_areas")),
        "weak_areas": _clean_str_list(data.get("weak_areas")),
        "technical_knowledge_assessment": str(
            data.get("technical_knowledge_assessment") or "Not assessed."
        ).strip(),
        "communication_assessment": str(
            data.get("communication_assessment") or "Not assessed."
        ).strip(),
        "recommended_revision_topics": _clean_str_list(
            data.get("recommended_revision_topics")
        ),
        "actionable_next_steps": _clean_str_list(data.get("actionable_next_steps")),
        "disclaimer": (
            "Practice scores are generated for self-assessment only and do not "
            "guarantee interview success or employment outcomes."
        ),
    }
