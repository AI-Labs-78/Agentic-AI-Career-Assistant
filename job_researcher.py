"""Live job research agent built on the existing LangChain + Gemini + Tavily stack."""

import json
from datetime import datetime
from typing import Any

from src.agent import build_career_agent
from src.llm_utils import (
    extract_response_text,
    format_api_error_message,
    strip_markdown_fences,
)
from src.prompts import LIVE_JOB_RESEARCH_PROMPT

ALLOWED_WORK_MODES = ("Any", "On-site", "Hybrid", "Remote")
MAX_AGENT_RECURSION_LIMIT = 12


def _summarize_candidate_profile(candidate_profile: dict[str, Any] | None) -> str:
    """Build a concise, non-sensitive summary of the analysed resume profile.

    Intentionally excludes direct contact PII (email, phone, full name) before
    sending candidate context to the live web research agent.
    """
    if not isinstance(candidate_profile, dict) or not candidate_profile:
        return ""

    lines: list[str] = []

    summary = candidate_profile.get("professional_summary")
    if isinstance(summary, str) and summary.strip():
        lines.append(f"Summary: {summary.strip()}")

    education = candidate_profile.get("education")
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

    tech_skills = candidate_profile.get("technical_skills")
    if isinstance(tech_skills, dict):
        for key, label in (
            ("programming_languages", "Programming languages"),
            ("libraries_and_frameworks", "Libraries & frameworks"),
            ("databases", "Databases"),
            ("tools_and_platforms", "Tools & platforms"),
            ("other_skills", "Other skills"),
        ):
            raw_items = tech_skills.get(key)
            if isinstance(raw_items, list):
                cleaned = [str(s).strip() for s in raw_items if s and str(s).strip()]
                if cleaned:
                    lines.append(f"{label}: {', '.join(cleaned)}")

    projects = candidate_profile.get("projects")
    if isinstance(projects, list):
        project_parts = []
        for proj in projects:
            if isinstance(proj, dict):
                name = str(proj.get("name") or "").strip()
                techs = proj.get("technologies")
                tech_str = ""
                if isinstance(techs, list):
                    clean_techs = [str(t).strip() for t in techs if t and str(t).strip()]
                    if clean_techs:
                        tech_str = f" [{', '.join(clean_techs)}]"
                if name:
                    project_parts.append(f"{name}{tech_str}")
        if project_parts:
            lines.append(f"Projects: {'; '.join(project_parts)}")

    experience = candidate_profile.get("work_experience")
    if isinstance(experience, list):
        exp_parts = []
        for job in experience:
            if isinstance(job, dict):
                role = str(job.get("role") or "").strip()
                duration = str(job.get("duration") or "").strip()
                if role:
                    exp_parts.append(f"{role} ({duration})" if duration else role)
        if exp_parts:
            lines.append(f"Experience: {'; '.join(exp_parts)}")

    certs = candidate_profile.get("certifications")
    if isinstance(certs, list):
        clean_certs = [str(c).strip() for c in certs if c and str(c).strip()]
        if clean_certs:
            lines.append(f"Certifications: {', '.join(clean_certs)}")

    return "\n".join(lines).strip()


def _parse_tool_payload(content: Any) -> dict[str, Any] | None:
    """Safely parse a Tavily tool message payload into a dictionary."""
    if isinstance(content, dict):
        return content

    if isinstance(content, str):
        stripped = content.strip()
        if not stripped:
            return None
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None

    return None


def _extract_tavily_evidence(
    messages: list[Any],
) -> tuple[list[str], list[dict[str, str]], set[str]]:
    """Extract executed queries and verified source URLs from agent messages."""
    executed_queries: list[str] = []
    sources: list[dict[str, str]] = []
    verified_urls: set[str] = set()

    for msg in messages:
        tool_calls = getattr(msg, "tool_calls", None) or []
        for call in tool_calls:
            if call.get("name") == "tavily_search":
                query = (call.get("args") or {}).get("query")
                if query:
                    executed_queries.append(str(query).strip())

        if getattr(msg, "name", None) == "tavily_search":
            payload = _parse_tool_payload(getattr(msg, "content", None))
            if not payload:
                continue
            raw_results = payload.get("results")
            if not isinstance(raw_results, list):
                continue
            for item in raw_results:
                if not isinstance(item, dict):
                    continue
                url = str(item.get("url") or "").strip()
                title = str(item.get("title") or "").strip() or url
                if url and url.startswith(("http://", "https://")):
                    if url not in verified_urls:
                        verified_urls.add(url)
                        sources.append({"title": title, "url": url})

    return executed_queries, sources, verified_urls


def _normalize_url(url: Any, verified_urls: set[str]) -> tuple[str, bool]:
    """Keep a URL only if it matches a URL actually returned by Tavily."""
    if not isinstance(url, str):
        return "", False
    cleaned = url.strip()
    if not cleaned:
        return "", False
    if cleaned in verified_urls:
        return cleaned, False
    # Allow minor trailing-slash normalization against retrieved URLs.
    alt = cleaned.rstrip("/")
    for verified in verified_urls:
        if verified.rstrip("/") == alt:
            return verified, False
    return "", True


def _sanitize_research_urls(
    research_data: dict[str, Any], verified_urls: set[str]
) -> dict[str, Any]:
    """Remove any source/application URLs not backed by retrieved Tavily results."""
    limitations = research_data.get("limitations")
    limitations_list = (
        [str(x).strip() for x in limitations if x and str(x).strip()]
        if isinstance(limitations, list)
        else []
    )
    removed_unverified_url = False

    opportunities = research_data.get("opportunities")
    if isinstance(opportunities, list):
        clean_opportunities = []
        for opp in opportunities:
            if not isinstance(opp, dict):
                continue
            details = opp.get("unverified_details")
            unverified_list = (
                [str(x).strip() for x in details if x and str(x).strip()]
                if isinstance(details, list)
                else []
            )

            source_url, src_bad = _normalize_url(opp.get("source_url"), verified_urls)
            app_url, app_bad = _normalize_url(opp.get("application_url"), verified_urls)

            if src_bad:
                unverified_list.append("Source URL could not be verified from search results.")
                removed_unverified_url = True
            if app_bad:
                unverified_list.append("Application URL could not be verified from search results.")
                removed_unverified_url = True

            opp["source_url"] = source_url
            opp["application_url"] = app_url
            opp["unverified_details"] = unverified_list
            clean_opportunities.append(opp)
        research_data["opportunities"] = clean_opportunities
    else:
        research_data["opportunities"] = []

    companies = research_data.get("most_relevant_companies")
    if isinstance(companies, list):
        clean_companies = []
        for comp in companies:
            if not isinstance(comp, dict):
                continue
            source_url, src_bad = _normalize_url(comp.get("source_url"), verified_urls)
            if src_bad:
                removed_unverified_url = True
            comp["source_url"] = source_url
            clean_companies.append(comp)
        research_data["most_relevant_companies"] = clean_companies
    else:
        research_data["most_relevant_companies"] = []

    if removed_unverified_url:
        limitations_list.append(
            "One or more URLs returned by the model did not match retrieved Tavily sources and were removed."
        )

    research_data["limitations"] = limitations_list
    return research_data


def _build_user_request(
    role: str,
    location: str,
    experience_level: str,
    work_mode: str,
    research_date: str,
    profile_summary: str,
) -> str:
    """Construct the user prompt sent to the Live Job Research Agent."""
    parts = [
        f"Research date: {research_date}",
        f"Target job role: {role}",
        f"Preferred location: {location}",
        f"Experience level: {experience_level}",
        f"Preferred work mode: {work_mode}",
    ]

    if profile_summary:
        parts.extend(
            [
                "",
                "Candidate profile (from analysed resume; contact PII omitted):",
                profile_summary,
                "",
                "Evaluate each opportunity against this candidate profile and highlight "
                "matching skills, missing requirements, and skills the candidate should improve.",
            ]
        )
    else:
        parts.extend(
            [
                "",
                "No candidate resume was uploaded. Research independently and set "
                'candidate_relevance to "Not evaluated" for each opportunity.',
            ]
        )

    return "\n".join(parts)


def research_live_jobs(
    role: str,
    location: str,
    experience_level: str,
    work_mode: str = "Any",
    candidate_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the agentic live job research workflow using Gemini and Tavily Search.

    Reuses src.agent.build_career_agent() so no duplicate Gemini or Tavily
    clients are created. Never prints or logs API keys or resume details.
    """
    clean_role = role.strip() if isinstance(role, str) else ""
    clean_location = location.strip() if isinstance(location, str) else ""
    clean_exp = experience_level.strip() if isinstance(experience_level, str) else ""
    clean_mode = work_mode.strip() if isinstance(work_mode, str) else "Any"

    if not clean_role:
        raise ValueError("Please enter a target job role.")
    if not clean_location:
        raise ValueError("Please enter a preferred location.")
    if not clean_exp:
        raise ValueError("Please select an experience level.")
    if clean_mode not in ALLOWED_WORK_MODES:
        raise ValueError(
            f"Invalid work mode '{clean_mode}'. Choose one of: {', '.join(ALLOWED_WORK_MODES)}."
        )

    research_date = datetime.now().strftime("%Y-%m-%d")
    profile_summary = _summarize_candidate_profile(candidate_profile)
    has_resume_context = bool(profile_summary)

    user_message = _build_user_request(
        role=clean_role,
        location=clean_location,
        experience_level=clean_exp,
        work_mode=clean_mode,
        research_date=research_date,
        profile_summary=profile_summary,
    )

    try:
        agent = build_career_agent(
            system_prompt=LIVE_JOB_RESEARCH_PROMPT,
            name="live_job_research_agent",
        )
        result = agent.invoke(
            {"messages": [{"role": "user", "content": user_message}]},
            config={"recursion_limit": MAX_AGENT_RECURSION_LIMIT},
        )
    except EnvironmentError:
        raise
    except Exception as exc:
        raise RuntimeError(format_api_error_message(exc, "live job research")) from exc

    messages = result.get("messages", []) if isinstance(result, dict) else []
    if not messages:
        raise RuntimeError("The job research agent did not return any messages.")

    executed_queries, verified_sources, verified_urls = _extract_tavily_evidence(messages)

    if not verified_sources:
        return {
            "research_date": research_date,
            "has_resume_context": has_resume_context,
            "executed_queries": executed_queries,
            "verified_sources": [],
            "research_summary": (
                "No live web sources were returned by Tavily Search for these criteria. "
                "Try broadening the job role, location, or work mode."
            ),
            "opportunities": [],
            "most_relevant_companies": [],
            "commonly_requested_skills": [],
            "skills_to_improve": [],
            "limitations": [
                "Tavily returned no usable web results, so no opportunities were listed to avoid fabricated data."
            ],
        }

    final_text = strip_markdown_fences(extract_response_text(messages[-1].content))

    try:
        research_data = json.loads(final_text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Gemini returned an invalid JSON response for live job research. Please try again."
        ) from exc

    if not isinstance(research_data, dict):
        raise ValueError(
            "Unexpected live job research format returned by Gemini. Please try again."
        )

    research_data = _sanitize_research_urls(research_data, verified_urls)
    research_data["research_date"] = research_date
    research_data["has_resume_context"] = has_resume_context
    research_data["executed_queries"] = executed_queries
    research_data["verified_sources"] = verified_sources

    return research_data
