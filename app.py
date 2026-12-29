
import streamlit as st

from src.interview_coach import (
    ALLOWED_DIFFICULTY_LEVELS,
    ALLOWED_EXPERIENCE_LEVELS,
    ALLOWED_INTERVIEW_CATEGORIES,
    ALLOWED_QUESTION_COUNTS,
    evaluate_interview_answer,
    generate_interview_questions,
    generate_interview_report,
)
from src.job_matcher import match_resume_to_job
from src.job_researcher import ALLOWED_WORK_MODES, research_live_jobs
from src.resume_parser import analyze_resume, extract_resume_text
from src.roadmap_generator import (
    ALLOWED_DURATIONS,
    ALLOWED_SKILL_LEVELS,
    MAX_DAILY_HOURS,
    MIN_DAILY_HOURS,
    generate_learning_roadmap,
)

st.set_page_config(
    page_title="AI Career Research Assistant",
    page_icon="🚀",
    layout="wide",
)


def _clean_text(value: object, fallback: str = "Not provided") -> str:
    """Return a trimmed string or a friendly fallback for missing/null values."""
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def _clean_list(value: object) -> list[str]:
    """Return a list of non-empty strings from a possibly null/mixed value."""
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if item is not None and str(item).strip()]


def _render_bullet_list(items: list[str], empty_message: str) -> None:
    """Render a Markdown bullet list or a muted empty-state note."""
    if not items:
        st.caption(empty_message)
        return
    st.markdown("\n".join(f"- {item}" for item in items))


def _render_skill_group(title: str, skills: list[str], color: str = "blue", empty_message: str = "None listed.") -> None:
    """Display one skill category as readable badges inside a bordered card."""
    with st.container(border=True):
        st.markdown(f"**{title}**")
        if not skills:
            st.caption(empty_message)
            return
        with st.container(horizontal=True, gap="small"):
            for skill in skills:
                st.badge(skill, color=color)


def _render_resume_analysis(resume_data: dict) -> None:
    """Display structured Gemini resume analysis across organized sections."""
    st.header("Candidate profile")

    # 1. Personal Details
    st.subheader("Personal details")
    personal = resume_data.get("personal_details")
    personal = personal if isinstance(personal, dict) else {}

    with st.container(border=True):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Name:** {_clean_text(personal.get('name'))}")
            st.markdown(f"**Email:** {_clean_text(personal.get('email'))}")
        with col2:
            st.markdown(f"**Phone:** {_clean_text(personal.get('phone'))}")
            st.markdown(f"**Location:** {_clean_text(personal.get('location'))}")

    # 2. Professional Summary
    st.subheader("Professional summary")
    summary = _clean_text(
        resume_data.get("professional_summary"),
        fallback="No professional summary was found in the resume.",
    )
    with st.container(border=True):
        st.markdown(summary)

    # 3. Education
    st.subheader("Education")
    education = resume_data.get("education")
    education_items = [item for item in education if isinstance(item, dict)] if isinstance(education, list) else []
    if not education_items:
        st.caption("No education details listed.")
    else:
        for edu in education_items:
            degree = _clean_text(edu.get("degree"), fallback="Degree not specified")
            institution = _clean_text(edu.get("institution"), fallback="Institution not specified")
            year = _clean_text(edu.get("year"), fallback="Year not specified")
            with st.container(border=True):
                st.markdown(f"**{degree}**")
                st.caption(f"{institution} • {year}")

    # 4. Technical Skills
    st.subheader("Technical skills")
    skills_data = resume_data.get("technical_skills")
    skills_data = skills_data if isinstance(skills_data, dict) else {}

    skill_col1, skill_col2 = st.columns(2)
    with skill_col1:
        _render_skill_group(
            "Programming languages",
            _clean_list(skills_data.get("programming_languages")),
        )
        _render_skill_group(
            "Databases",
            _clean_list(skills_data.get("databases")),
        )
        _render_skill_group(
            "Other skills",
            _clean_list(skills_data.get("other_skills")),
        )
    with skill_col2:
        _render_skill_group(
            "Libraries and frameworks",
            _clean_list(skills_data.get("libraries_and_frameworks")),
        )
        _render_skill_group(
            "Tools and platforms",
            _clean_list(skills_data.get("tools_and_platforms")),
        )

    # 5. Projects
    st.subheader("Projects")
    projects = resume_data.get("projects")
    project_items = [item for item in projects if isinstance(item, dict)] if isinstance(projects, list) else []
    if not project_items:
        st.caption("No projects listed.")
    else:
        for idx, project in enumerate(project_items, start=1):
            project_name = _clean_text(project.get("name"), fallback=f"Project {idx}")
            description = _clean_text(
                project.get("description"),
                fallback="No description provided.",
            )
            technologies = _clean_list(project.get("technologies"))

            with st.expander(project_name, expanded=(idx == 1)):
                st.markdown(description)
                if technologies:
                    st.markdown("**Technologies:**")
                    with st.container(horizontal=True, gap="small"):
                        for tech in technologies:
                            st.badge(tech, color="gray")
                else:
                    st.caption("No technologies listed.")

    # 6. Work Experience
    st.subheader("Work experience")
    experience = resume_data.get("work_experience")
    experience_items = (
        [item for item in experience if isinstance(item, dict)]
        if isinstance(experience, list)
        else []
    )
    if not experience_items:
        st.caption("No work experience listed.")
    else:
        for idx, job in enumerate(experience_items, start=1):
            role = _clean_text(job.get("role"), fallback="Role not specified")
            company = _clean_text(job.get("company"), fallback="Company not specified")
            duration = _clean_text(job.get("duration"), fallback="Duration not specified")
            responsibilities = _clean_list(job.get("responsibilities"))

            with st.expander(f"{role} — {company} ({duration})", expanded=(idx == 1)):
                _render_bullet_list(
                    responsibilities,
                    empty_message="No responsibilities listed.",
                )

    # 7. Certifications & 8. Achievements
    cert_col, ach_col = st.columns(2)
    with cert_col:
        st.subheader("Certifications")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(resume_data.get("certifications")),
                empty_message="No certifications listed.",
            )
    with ach_col:
        st.subheader("Achievements")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(resume_data.get("achievements")),
                empty_message="No achievements listed.",
            )


def _render_job_match(match_data: dict) -> None:
    """Display structured Gemini job description match analysis."""
    st.header("Job match assessment")

    # 1. Overall match score & transparent breakdown
    raw_score = match_data.get("overall_match_score", 0)
    try:
        score = max(0, min(100, round(float(raw_score))))
    except (TypeError, ValueError):
        score = 0

    breakdown = match_data.get("score_breakdown")
    breakdown = breakdown if isinstance(breakdown, dict) else {}

    with st.container(border=True):
        score_col, explain_col = st.columns([1, 2])
        with score_col:
            st.metric("Overall match score", f"{score} / 100")
            st.progress(score / 100)
        with explain_col:
            st.markdown("**Score rationale**")
            st.markdown(
                _clean_text(
                    match_data.get("score_explanation"),
                    fallback="Score computed from the four weighted criteria below.",
                )
            )

        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Technical skills", f"{breakdown.get('technical_skills', 0)} / 50")
        b2.metric(
            "Projects & experience",
            f"{breakdown.get('projects_and_experience', 0)} / 25",
        )
        b3.metric(
            "Education & qualifications",
            f"{breakdown.get('education_and_qualifications', 0)} / 15",
        )
        b4.metric("Other requirements", f"{breakdown.get('other_requirements', 0)} / 10")

    # 2. Skills comparison
    st.subheader("Skills comparison")
    match_col, miss_col = st.columns(2)
    with match_col:
        _render_skill_group(
            "Matching technical skills",
            _clean_list(match_data.get("matching_technical_skills")),
            color="green",
            empty_message="No clearly matching technical skills identified.",
        )
    with miss_col:
        _render_skill_group(
            "Missing technical skills",
            _clean_list(match_data.get("missing_technical_skills")),
            color="red",
            empty_message="No explicitly missing technical skills identified.",
        )

    _render_skill_group(
        "Skills not mentioned in resume (verify whether you have them)",
        _clean_list(match_data.get("skills_not_mentioned_in_resume")),
        color="gray",
        empty_message="No additional unmentioned skills listed.",
    )

    partial = match_data.get("partially_demonstrated_skills")
    partial_items = (
        [item for item in partial if isinstance(item, dict)]
        if isinstance(partial, list)
        else []
    )
    st.markdown("**Partially demonstrated skills**")
    if not partial_items:
        st.caption("No partially demonstrated skills noted.")
    else:
        for item in partial_items:
            skill_name = _clean_text(item.get("skill"), fallback="Skill")
            evidence = _clean_text(
                item.get("evidence_in_resume"),
                fallback="No specific evidence noted.",
            )
            gap = _clean_text(item.get("gap"), fallback="Gap not specified.")
            with st.container(border=True):
                st.markdown(f"**{skill_name}**")
                st.markdown(f"- **Evidence in resume:** {evidence}")
                st.markdown(f"- **Gap to close:** {gap}")

    # 3. Education & qualification match
    st.subheader("Education and qualification match")
    edu_match = match_data.get("education_and_qualification_match")
    edu_match = edu_match if isinstance(edu_match, dict) else {}
    with st.container(border=True):
        st.markdown(
            f"**Status:** {_clean_text(edu_match.get('status'), fallback='Not specified')}"
        )
        st.markdown(
            _clean_text(
                edu_match.get("summary"),
                fallback="No education assessment provided.",
            )
        )

    # 4. Relevant projects & internship experience
    st.subheader("Relevant projects and internship experience")
    relevant = match_data.get("relevant_projects_and_experience")
    relevant_items = (
        [item for item in relevant if isinstance(item, dict)]
        if isinstance(relevant, list)
        else []
    )
    if not relevant_items:
        st.caption("No directly relevant projects or internship experience identified.")
    else:
        for idx, item in enumerate(relevant_items, start=1):
            title = _clean_text(item.get("title"), fallback=f"Item {idx}")
            item_type = _clean_text(item.get("type"), fallback="Experience")
            relevance = _clean_text(
                item.get("relevance"),
                fallback="No relevance explanation provided.",
            )
            with st.expander(f"{title} ({item_type})", expanded=(idx == 1)):
                st.markdown(relevance)

    # 5. Important requirements not demonstrated
    st.subheader("Important requirements not demonstrated")
    with st.container(border=True):
        _render_bullet_list(
            _clean_list(match_data.get("important_requirements_not_demonstrated")),
            empty_message="No major undemonstrated requirements flagged.",
        )

    # 6. Recommendations & suggested topics
    rec_col, topic_col = st.columns(2)
    with rec_col:
        st.subheader("Personalized recommendations")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(match_data.get("recommendations")),
                empty_message="No additional recommendations provided.",
            )
    with topic_col:
        st.subheader("Suggested topics to learn")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(match_data.get("suggested_topics_to_learn")),
                empty_message="No specific study topics listed.",
            )


def _render_job_research(research_data: dict) -> None:
    """Display structured, URL-verified live job research results."""
    st.header("Live job research results")

    research_date = _clean_text(research_data.get("research_date"), fallback="Unknown")
    has_resume = bool(research_data.get("has_resume_context"))
    mode_label = "Personalized with your analysed resume" if has_resume else "Independent search (no resume uploaded)"

    with st.container(horizontal=True, gap="small"):
        st.badge(f"Researched: {research_date}", color="blue")
        st.badge(mode_label, color="green" if has_resume else "gray")

    st.subheader("Research summary")
    with st.container(border=True):
        st.markdown(
            _clean_text(
                research_data.get("research_summary"),
                fallback="No research summary provided.",
            )
        )

    # Opportunities
    st.subheader("Discovered opportunities & hiring pages")
    opportunities = research_data.get("opportunities")
    opp_items = (
        [item for item in opportunities if isinstance(item, dict)]
        if isinstance(opportunities, list)
        else []
    )
    if not opp_items:
        st.info(
            "No verified job opportunities matched these criteria in the retrieved web results."
        )
    else:
        for idx, opp in enumerate(opp_items, start=1):
            title = _clean_text(opp.get("job_title"), fallback=f"Opportunity {idx}")
            company = _clean_text(opp.get("company"), fallback="Company not specified")
            listing_type = _clean_text(
                opp.get("listing_type"), fallback="General hiring info"
            )
            relevance = _clean_text(
                opp.get("candidate_relevance"), fallback="Not evaluated"
            )

            with st.expander(f"{title} — {company} ({listing_type})", expanded=(idx <= 2)):
                with st.container(horizontal=True, gap="small"):
                    type_color = (
                        "green"
                        if listing_type.lower() == "job listing"
                        else "blue"
                        if listing_type.lower() == "company career page"
                        else "gray"
                    )
                    st.badge(f"Type: {listing_type}", color=type_color)
                    if relevance.lower() in ("high", "medium", "low"):
                        rel_color = (
                            "green"
                            if relevance.lower() == "high"
                            else "orange"
                            if relevance.lower() == "medium"
                            else "red"
                        )
                        st.badge(f"Relevance: {relevance}", color=rel_color)
                    else:
                        st.badge("Relevance: Not evaluated", color="gray")

                info_col1, info_col2 = st.columns(2)
                with info_col1:
                    st.markdown(
                        f"**Location:** {_clean_text(opp.get('location'), fallback='Not specified')}"
                    )
                    st.markdown(
                        f"**Work mode:** {_clean_text(opp.get('work_mode'), fallback='Not specified')}"
                    )
                with info_col2:
                    st.markdown(
                        f"**Experience:** {_clean_text(opp.get('experience_requirements'), fallback='Not specified')}"
                    )
                    st.markdown(
                        f"**Status:** {_clean_text(opp.get('status_note'), fallback='Availability not verified — check source page.')}"
                    )

                st.markdown("**Job summary**")
                st.markdown(
                    _clean_text(
                        opp.get("job_summary"),
                        fallback="No summary available from the retrieved source.",
                    )
                )

                req_skills = _clean_list(opp.get("required_skills"))
                st.markdown("**Required skills**")
                if req_skills:
                    with st.container(horizontal=True, gap="small"):
                        for skill in req_skills:
                            st.badge(skill, color="blue")
                else:
                    st.caption("No specific technical skills listed in the source snippet.")

                if has_resume:
                    reason = _clean_text(
                        opp.get("relevance_reason"),
                        fallback="No specific match explanation provided.",
                    )
                    st.markdown(f"**Why it fits (or doesn't):** {reason}")
                    r_col1, r_col2 = st.columns(2)
                    with r_col1:
                        _render_skill_group(
                            "Matching skills from your resume",
                            _clean_list(opp.get("matching_skills")),
                            color="green",
                            empty_message="None clearly matched.",
                        )
                    with r_col2:
                        _render_skill_group(
                            "Missing / unverified requirements",
                            _clean_list(opp.get("missing_requirements")),
                            color="red",
                            empty_message="None flagged.",
                        )

                unverified = _clean_list(opp.get("unverified_details"))
                if unverified:
                    st.markdown("**Unverified / unavailable details**")
                    _render_bullet_list(unverified, empty_message="")

                source_url = _clean_text(opp.get("source_url"), fallback="")
                app_url = _clean_text(opp.get("application_url"), fallback="")
                with st.container(horizontal=True, gap="small"):
                    if source_url.startswith(("http://", "https://")):
                        st.link_button("View source page", source_url)
                    else:
                        st.caption("Source URL unavailable or unverified.")

                    if app_url.startswith(("http://", "https://")):
                        st.link_button("Open application link", app_url, type="primary")
                    else:
                        st.caption("Direct application link not available in retrieved sources.")

    # Most relevant companies
    st.subheader("Most relevant companies")
    companies = research_data.get("most_relevant_companies")
    company_items = (
        [item for item in companies if isinstance(item, dict)]
        if isinstance(companies, list)
        else []
    )
    if not company_items:
        st.caption("No standout companies identified in the retrieved results.")
    else:
        for comp in company_items:
            c_name = _clean_text(comp.get("company"), fallback="Company")
            c_reason = _clean_text(comp.get("reason"), fallback="No reason provided.")
            c_url = _clean_text(comp.get("source_url"), fallback="")
            with st.container(border=True):
                if c_url.startswith(("http://", "https://")):
                    st.markdown(f"**[{c_name}]({c_url})**")
                else:
                    st.markdown(f"**{c_name}**")
                st.markdown(c_reason)

    # Commonly requested skills & skills to improve
    common_col, improve_col = st.columns(2)
    with common_col:
        st.subheader("Commonly requested technical skills")
        _render_skill_group(
            "Skills appearing across sources",
            _clean_list(research_data.get("commonly_requested_skills")),
            color="blue",
            empty_message="No recurring skills extracted.",
        )
    with improve_col:
        st.subheader("Skills to improve")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(research_data.get("skills_to_improve")),
                empty_message="No specific improvement areas flagged.",
            )

    # Limitations & transparency
    limitations = _clean_list(research_data.get("limitations"))
    if limitations:
        st.subheader("Data reliability notes")
        with st.container(border=True):
            _render_bullet_list(limitations, empty_message="")

    # Executed queries & raw verified sources (for transparency)
    executed_queries = _clean_list(research_data.get("executed_queries"))
    verified_sources = research_data.get("verified_sources")
    source_items = (
        [item for item in verified_sources if isinstance(item, dict)]
        if isinstance(verified_sources, list)
        else []
    )
    if executed_queries or source_items:
        with st.expander("View Tavily search queries and verified sources"):
            if executed_queries:
                st.markdown("**Search queries executed**")
                _render_bullet_list(executed_queries, empty_message="")
            if source_items:
                st.markdown("**Retrieved web sources**")
                for src in source_items:
                    s_title = _clean_text(src.get("title"), fallback="Source")
                    s_url = _clean_text(src.get("url"), fallback="")
                    if s_url.startswith(("http://", "https://")):
                        st.markdown(f"- [{s_title}]({s_url})")


def _render_learning_roadmap(roadmap_data: dict) -> None:
    """Display the personalized learning roadmap with interactive milestones."""
    st.header("Your personalized learning roadmap")

    duration_days = roadmap_data.get("duration_days", 60)
    daily_hours = roadmap_data.get("daily_hours", 2.0)
    total_hours = roadmap_data.get("total_planned_hours", 0)
    skill_level = _clean_text(roadmap_data.get("skill_level"), fallback="Beginner")
    sources_used = _clean_list(roadmap_data.get("context_sources_used"))

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Duration", f"{duration_days} days")
    m2.metric("Daily study", f"{daily_hours} hrs/day")
    m3.metric("Total planned", f"{total_hours} hrs")
    m4.metric("Skill level", skill_level)

    if sources_used:
        with st.container(horizontal=True, gap="small"):
            for source in sources_used:
                st.badge(f"Source: {source}", color="blue")

    overview = _clean_text(
        roadmap_data.get("overview"),
        fallback="Structured roadmap tailored to your target role and timeline.",
    )
    with st.container(border=True):
        st.markdown(overview)

    # 1. Skill-gap overview
    st.subheader("Skill-gap overview")
    gap_data = roadmap_data.get("skill_gap_overview")
    gap_data = gap_data if isinstance(gap_data, dict) else {}

    g_col1, g_col2 = st.columns(2)
    with g_col1:
        _render_skill_group(
            "Demonstrated skills (evidence in resume)",
            _clean_list(gap_data.get("demonstrated_skills")),
            color="green",
            empty_message="No demonstrated skills confirmed from resume evidence.",
        )
        _render_skill_group(
            "Target role skills",
            _clean_list(gap_data.get("target_role_skills")),
            color="blue",
            empty_message="No target skills listed.",
        )
    with g_col2:
        _render_skill_group(
            "Mentioned only (verify hands-on strength)",
            _clean_list(gap_data.get("mentioned_only_skills")),
            color="gray",
            empty_message="No standalone mentioned-only skills flagged.",
        )
        _render_skill_group(
            "Missing or weak skills to prioritize",
            _clean_list(gap_data.get("missing_or_weak_skills")),
            color="red",
            empty_message="No major missing or weak skills identified.",
        )

    # 2. Priority skills table
    st.subheader("Priority skills")
    raw_priorities = roadmap_data.get("priority_skills")
    priority_rows = []
    if isinstance(raw_priorities, list):
        for item in raw_priorities:
            if isinstance(item, dict):
                priority_rows.append(
                    {
                        "Skill": _clean_text(item.get("skill"), fallback="—"),
                        "Priority": _clean_text(item.get("priority"), fallback="Medium"),
                        "Current status": _clean_text(item.get("current_status"), fallback="—"),
                        "Reason": _clean_text(item.get("reason"), fallback="—"),
                    }
                )
    if priority_rows:
        st.table(priority_rows)
    else:
        st.caption("No priority skill table generated.")

    # 3. Learning roadmap phases (strictly matched to 30 / 60 / 90 days)
    st.subheader("Learning roadmap by phase")
    raw_phases = roadmap_data.get("roadmap_phases")
    phases = [p for p in raw_phases if isinstance(p, dict)] if isinstance(raw_phases, list) else []
    if not phases:
        st.caption("No roadmap phases available.")
    else:
        for idx, phase in enumerate(phases, start=1):
            phase_title = _clean_text(phase.get("phase_title"), fallback=f"Phase {idx}")
            focus = _clean_text(phase.get("focus"), fallback="No focus summary provided.")
            with st.expander(f"{phase_title} — {focus}", expanded=(idx == 1)):
                p_col1, p_col2 = st.columns(2)
                with p_col1:
                    st.markdown("**Strengthen fundamentals**")
                    _render_bullet_list(
                        _clean_list(phase.get("strengthen_fundamentals")),
                        empty_message="None listed.",
                    )
                    st.markdown("**Practical exercises**")
                    _render_bullet_list(
                        _clean_list(phase.get("practical_exercises")),
                        empty_message="None listed.",
                    )
                with p_col2:
                    st.markdown("**Target skills**")
                    target_skills = _clean_list(phase.get("target_skills"))
                    if target_skills:
                        with st.container(horizontal=True, gap="small"):
                            for skill in target_skills:
                                st.badge(skill, color="blue")
                    else:
                        st.caption("None listed.")
                    st.markdown("**Mini-projects / deliverables**")
                    _render_bullet_list(
                        _clean_list(phase.get("mini_projects_or_deliverables")),
                        empty_message="None listed.",
                    )

    # 4. Weekly learning schedule
    st.subheader("Weekly learning schedule")
    raw_weeks = roadmap_data.get("weekly_schedule")
    weeks = [w for w in raw_weeks if isinstance(w, dict)] if isinstance(raw_weeks, list) else []
    if not weeks:
        st.caption("No weekly schedule generated.")
    else:
        week_table_rows = [
            {
                "Week": f"Week {_clean_text(w.get('week'), fallback=str(i))}",
                "Topic": _clean_text(w.get("topic"), fallback="—"),
                "Milestone": _clean_text(w.get("project_milestone"), fallback="—"),
                "Hours": _clean_text(w.get("estimated_hours"), fallback="—"),
            }
            for i, w in enumerate(weeks, start=1)
        ]
        st.table(week_table_rows)

        for idx, week in enumerate(weeks, start=1):
            w_num = _clean_text(week.get("week"), fallback=str(idx))
            w_topic = _clean_text(week.get("topic"), fallback="Study block")
            w_hours = _clean_text(week.get("estimated_hours"), fallback="—")
            with st.expander(f"Week {w_num}: {w_topic} ({w_hours} hrs)", expanded=False):
                w_col1, w_col2 = st.columns(2)
                with w_col1:
                    st.markdown("**Learning objectives**")
                    _render_bullet_list(
                        _clean_list(week.get("learning_objectives")),
                        empty_message="None listed.",
                    )
                    st.markdown(
                        f"**Revision day:** {_clean_text(week.get('revision_day'), fallback='Review notes & exercises')}"
                    )
                with w_col2:
                    st.markdown("**Practical assignments**")
                    _render_bullet_list(
                        _clean_list(week.get("practical_assignments")),
                        empty_message="None listed.",
                    )
                    st.markdown(
                        f"**Project milestone:** {_clean_text(week.get('project_milestone'), fallback='—')}"
                    )
                st.markdown(
                    f"**Expected outcome:** {_clean_text(week.get('expected_outcome'), fallback='—')}"
                )

    # 5. Project recommendations
    st.subheader("Portfolio project recommendations")
    raw_projects = roadmap_data.get("project_recommendations")
    projects = (
        [p for p in raw_projects if isinstance(p, dict)]
        if isinstance(raw_projects, list)
        else []
    )
    if not projects:
        st.caption("No project recommendations generated.")
    else:
        for idx, proj in enumerate(projects, start=1):
            p_title = _clean_text(proj.get("title"), fallback=f"Project {idx}")
            with st.expander(f"{idx}. {p_title}", expanded=(idx == 1)):
                st.markdown(
                    f"**Problem statement:** {_clean_text(proj.get('problem_statement'), fallback='Not specified.')}"
                )
                techs = _clean_list(proj.get("technologies_required"))
                st.markdown("**Technologies required**")
                if techs:
                    with st.container(horizontal=True, gap="small"):
                        for tech in techs:
                            st.badge(tech, color="gray")
                else:
                    st.caption("Not specified.")

                st.markdown("**Main features**")
                _render_bullet_list(
                    _clean_list(proj.get("main_features")),
                    empty_message="Not specified.",
                )

                demo_skills = _clean_list(proj.get("skills_demonstrated"))
                st.markdown("**Skills demonstrated**")
                if demo_skills:
                    with st.container(horizontal=True, gap="small"):
                        for skill in demo_skills:
                            st.badge(skill, color="green")
                else:
                    st.caption("Not specified.")

                st.markdown(
                    f"**Expected deliverable:** {_clean_text(proj.get('expected_deliverable'), fallback='GitHub repository with documentation.')}"
                )

    # 6. Learning resources
    st.subheader("Recommended learning resources")
    raw_resources = roadmap_data.get("learning_resources")
    resources = (
        [r for r in raw_resources if isinstance(r, dict)]
        if isinstance(raw_resources, list)
        else []
    )
    if not resources:
        st.caption("No learning resources recommended.")
    else:
        for res in resources:
            r_title = _clean_text(res.get("title"), fallback="Resource")
            r_type = _clean_text(res.get("resource_type"), fallback="Documentation")
            r_skill = _clean_text(res.get("skill_covered"), fallback="General")
            r_why = _clean_text(res.get("why_recommended"), fallback="—")
            r_url = _clean_text(res.get("url"), fallback="")

            with st.container(border=True):
                with st.container(horizontal=True, gap="small"):
                    st.badge(r_type, color="blue")
                    st.badge(r_skill, color="gray")
                st.markdown(f"**{r_title}**")
                st.markdown(r_why)
                if r_url.startswith(("http://", "https://")):
                    st.link_button("Open resource", r_url)
                else:
                    st.caption("Search by title (no direct URL verified).")

    # 7. Interactive progress milestones
    st.subheader("Progress milestones")
    raw_milestones = roadmap_data.get("progress_milestones")
    milestones = (
        [m for m in raw_milestones if isinstance(m, dict)]
        if isinstance(raw_milestones, list)
        else []
    )
    if not milestones:
        st.caption("No milestones generated.")
    else:
        completed_set = st.session_state["roadmap_completed_milestones"]
        total_ms = len(milestones)

        completed_count = 0
        for idx, ms in enumerate(milestones, start=1):
            ms_id = _clean_text(ms.get("id"), fallback=f"ms_{idx}")
            ms_phase = _clean_text(ms.get("phase"), fallback="Plan")
            ms_text = _clean_text(ms.get("milestone"), fallback=f"Milestone {idx}")
            ms_criteria = _clean_text(
                ms.get("verification_criteria"),
                fallback="Verify by completing the associated exercise.",
            )
            checked = st.checkbox(
                f"[{ms_phase}] {ms_text}",
                value=(ms_id in completed_set),
                key=f"roadmap_ms_{ms_id}",
                help=f"How to verify: {ms_criteria}",
            )
            if checked:
                completed_set.add(ms_id)
                completed_count += 1
            else:
                completed_set.discard(ms_id)

        st.progress(completed_count / total_ms)
        st.caption(f"Completed {completed_count} of {total_ms} milestones.")

    # Disclaimers
    disclaimers = _clean_list(roadmap_data.get("disclaimer_notes"))
    if disclaimers:
        st.subheader("Important notes")
        with st.container(border=True):
            _render_bullet_list(disclaimers, empty_message="")


def _render_interview_evaluation(eval_data: dict) -> None:
    """Display the structured Gemini evaluation for a single interview answer."""
    raw_score = eval_data.get("score_out_of_10", 0)
    try:
        score = max(0, min(10, round(float(raw_score))))
    except (TypeError, ValueError):
        score = 0

    with st.container(border=True):
        s_col, bar_col = st.columns([1, 2])
        with s_col:
            st.metric("Answer score", f"{score} / 10")
        with bar_col:
            st.space("small")
            st.progress(score / 10)

        criteria = eval_data.get("criteria")
        criteria = criteria if isinstance(criteria, dict) else {}
        st.markdown("**Rubric breakdown**")
        c_col1, c_col2 = st.columns(2)
        with c_col1:
            st.markdown(
                f"- **Technical correctness:** {_clean_text(criteria.get('technical_correctness'), fallback='Not assessed.')}"
            )
            st.markdown(
                f"- **Relevance:** {_clean_text(criteria.get('relevance'), fallback='Not assessed.')}"
            )
            st.markdown(
                f"- **Clarity:** {_clean_text(criteria.get('clarity'), fallback='Not assessed.')}"
            )
        with c_col2:
            st.markdown(
                f"- **Completeness:** {_clean_text(criteria.get('completeness'), fallback='Not assessed.')}"
            )
            st.markdown(
                f"- **Practical understanding:** {_clean_text(criteria.get('practical_understanding'), fallback='Not assessed.')}"
            )

        fb1, fb2, fb3 = st.columns(3)
        with fb1:
            st.markdown("**What was good**")
            _render_bullet_list(
                _clean_list(eval_data.get("what_was_good")),
                empty_message="No specific strengths noted.",
            )
        with fb2:
            st.markdown("**What was missing**")
            _render_bullet_list(
                _clean_list(eval_data.get("what_was_missing")),
                empty_message="No major gaps flagged.",
            )
        with fb3:
            st.markdown("**How to improve**")
            _render_bullet_list(
                _clean_list(eval_data.get("how_to_improve")),
                empty_message="No extra suggestions.",
            )

        stronger = _clean_text(eval_data.get("stronger_answer_example"), fallback="")
        if stronger:
            with st.expander("View example of a stronger answer"):
                st.markdown(stronger)


def _render_interview_report(report: dict, questions: list, answers: dict, evaluations: dict) -> None:
    """Display the final mock interview performance report."""
    st.header("Final interview performance report")

    total_score = report.get("total_score", 0)
    max_possible = report.get("max_possible_score", 10) or 10
    avg_score = report.get("average_score", 0.0)
    answered_count = report.get("answered_count", 0)
    total_q = report.get("total_questions", len(questions))

    m1, m2, m3 = st.columns(3)
    m1.metric("Overall score", f"{total_score} / {max_possible}")
    m2.metric("Average score", f"{avg_score} / 10")
    m3.metric("Questions answered", f"{answered_count} / {total_q}")

    try:
        pct = max(0.0, min(1.0, float(total_score) / float(max_possible)))
    except (TypeError, ValueError, ZeroDivisionError):
        pct = 0.0
    st.progress(pct)

    summary = _clean_text(
        report.get("summary"),
        fallback="Summary unavailable.",
    )
    with st.container(border=True):
        st.markdown(summary)

    sw1, sw2 = st.columns(2)
    with sw1:
        st.subheader("Strong areas")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(report.get("strong_areas")),
                empty_message="No standout strengths identified yet.",
            )
    with sw2:
        st.subheader("Weak areas")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(report.get("weak_areas")),
                empty_message="No major weak areas flagged.",
            )

    a1, a2 = st.columns(2)
    with a1:
        st.subheader("Technical knowledge assessment")
        with st.container(border=True):
            st.markdown(
                _clean_text(
                    report.get("technical_knowledge_assessment"),
                    fallback="Not assessed.",
                )
            )
    with a2:
        st.subheader("Communication assessment")
        with st.container(border=True):
            st.markdown(
                _clean_text(
                    report.get("communication_assessment"),
                    fallback="Not assessed.",
                )
            )

    n1, n2 = st.columns(2)
    with n1:
        st.subheader("Recommended revision topics")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(report.get("recommended_revision_topics")),
                empty_message="No specific revision topics listed.",
            )
    with n2:
        st.subheader("Actionable next steps")
        with st.container(border=True):
            _render_bullet_list(
                _clean_list(report.get("actionable_next_steps")),
                empty_message="No next steps provided.",
            )

    if questions:
        with st.expander("Review full interview transcript & scores"):
            for idx, q in enumerate(questions):
                q_text = _clean_text(q.get("question"), fallback=f"Question {idx + 1}")
                ans_text = answers.get(idx, "")
                ev = evaluations.get(idx)
                score_label = f"{ev.get('score_out_of_10', 0)}/10" if isinstance(ev, dict) else "Skipped"
                st.markdown(f"**Q{idx + 1} ({score_label}):** {q_text}")
                st.caption(f"Your answer: {ans_text if ans_text else '(Not answered)'}")
                st.divider()

    disclaimer = _clean_text(
        report.get("disclaimer"),
        fallback=(
            "Practice scores are for self-assessment only and do not guarantee "
            "interview success or employment outcomes."
        ),
    )
    st.caption(disclaimer)


# Keep latest analysis in session state so results stay visible across UI interactions.
if "resume_file_id" not in st.session_state:
    st.session_state["resume_file_id"] = None
if "resume_text" not in st.session_state:
    st.session_state["resume_text"] = None
if "resume_data" not in st.session_state:
    st.session_state["resume_data"] = None
if "job_match_data" not in st.session_state:
    st.session_state["job_match_data"] = None
if "job_research_data" not in st.session_state:
    st.session_state["job_research_data"] = None
if "roadmap_data" not in st.session_state:
    st.session_state["roadmap_data"] = None
if "roadmap_completed_milestones" not in st.session_state:
    st.session_state["roadmap_completed_milestones"] = set()
if "interview_config" not in st.session_state:
    st.session_state["interview_config"] = None
if "interview_questions" not in st.session_state:
    st.session_state["interview_questions"] = []
if "interview_current_index" not in st.session_state:
    st.session_state["interview_current_index"] = 0
if "interview_answers" not in st.session_state:
    st.session_state["interview_answers"] = {}
if "interview_evaluations" not in st.session_state:
    st.session_state["interview_evaluations"] = {}
if "interview_report" not in st.session_state:
    st.session_state["interview_report"] = None

st.title("🚀 AI Career Research Assistant")

st.write(
    "Upload your resume to analyse your skills, "
    "experience and career opportunities."
)

st.subheader("📄 Resume Analysis")

uploaded_file = st.file_uploader(
    "Upload your resume (PDF)",
    type=["pdf"],
)

if uploaded_file is None:
    st.session_state["resume_file_id"] = None
    st.session_state["resume_text"] = None
    st.session_state["resume_data"] = None
    st.session_state["job_match_data"] = None
else:
    current_file_id = (uploaded_file.name, uploaded_file.size)
    if st.session_state["resume_file_id"] != current_file_id:
        st.session_state["resume_file_id"] = current_file_id
        st.session_state["resume_text"] = None
        st.session_state["resume_data"] = None
        st.session_state["job_match_data"] = None

    st.success(f"Uploaded: {uploaded_file.name}")

    if st.button("Analyse My Resume", type="primary"):
        try:
            resume_bytes = uploaded_file.getvalue()

            with st.spinner("Extracting text from your PDF resume..."):
                resume_text = extract_resume_text(resume_bytes)

            with st.spinner("Analysing your resume with Gemini..."):
                resume_data = analyze_resume(resume_text)

            if not isinstance(resume_data, dict):
                raise ValueError(
                    "Unexpected resume analysis format returned by Gemini. Please try again."
                )

            st.session_state["resume_text"] = resume_text
            st.session_state["resume_data"] = resume_data
            st.session_state["job_match_data"] = None

            st.success("Resume analysed successfully!")

        except ValueError as error:
            st.session_state["resume_data"] = None
            st.error(str(error))
        except EnvironmentError as error:
            st.session_state["resume_data"] = None
            st.error(str(error))
        except RuntimeError as error:
            st.session_state["resume_data"] = None
            st.error(str(error))
        except Exception as error:
            st.session_state["resume_data"] = None
            st.error(
                f"Unable to analyse your resume right now ({type(error).__name__}). "
                "Please verify your API key configuration, internet connection, "
                "and try again."
            )

    if st.session_state["resume_data"] is not None:
        st.divider()
        _render_resume_analysis(st.session_state["resume_data"])

    if st.session_state["resume_text"] is not None:
        st.divider()
        with st.expander("View extracted resume text"):
            st.text(st.session_state["resume_text"])

# --- Phase 3: Job Description Matching ---
st.divider()
st.subheader("Job Description Matching")
st.write(
    "Paste a job description below to compare it against your analysed resume "
    "and get a transparent match score, skill gaps, and study recommendations."
)

if st.session_state["resume_text"] is None:
    st.info(
        "Upload and analyse a PDF resume above to enable job description matching."
    )

job_description = st.text_area(
    "Paste the complete job description",
    height=220,
    placeholder=(
        "Paste the role responsibilities, required skills, preferred qualifications, "
        "and experience details here..."
    ),
    key="job_description_input",
)

if st.button("Analyse Job Match", type="primary"):
    if not st.session_state["resume_text"]:
        st.warning("Please upload and analyse your resume first before matching.")
    elif not job_description.strip():
        st.warning("Please paste a job description before clicking Analyse Job Match.")
    else:
        try:
            with st.spinner("Comparing your resume with the job description..."):
                match_data = match_resume_to_job(
                    st.session_state["resume_text"],
                    job_description,
                )

            st.session_state["job_match_data"] = match_data
            st.success("Job description match analysis completed!")

        except ValueError as error:
            st.session_state["job_match_data"] = None
            st.error(str(error))
        except EnvironmentError as error:
            st.session_state["job_match_data"] = None
            st.error(str(error))
        except RuntimeError as error:
            st.session_state["job_match_data"] = None
            st.error(str(error))
        except Exception as error:
            st.session_state["job_match_data"] = None
            st.error(
                f"Unable to complete job matching right now ({type(error).__name__}). "
                "Please verify your API configuration and internet connection, "
                "then try again."
            )

if st.session_state["job_match_data"] is not None:
    st.divider()
    _render_job_match(st.session_state["job_match_data"])

# --- Phase 4: Live Job Research ---
st.divider()
st.subheader("Live Job Research")
st.write(
    "Search live web sources with Tavily and Gemini to discover relevant roles, "
    "company career pages, and skill expectations. Works with or without an uploaded resume."
)

if st.session_state["resume_data"] is not None:
    st.success(
        "Your analysed resume will be used to evaluate relevance and highlight skill gaps."
    )
else:
    st.info(
        "No resume uploaded yet. Live job research will run independently "
        "(upload and analyse a PDF above to personalize relevance)."
    )

with st.form("live_job_research_form"):
    form_col1, form_col2 = st.columns(2)
    with form_col1:
        target_role = st.text_input(
            "Job role",
            value="Data Scientist",
            placeholder="e.g., Data Scientist, AI Engineer, ML Intern",
        )
        experience_level = st.selectbox(
            "Experience level",
            options=[
                "Fresher / Entry-level (0-1 years)",
                "Junior (1-2 years)",
                "Mid-level (2-5 years)",
                "Senior (5+ years)",
            ],
            index=0,
        )
    with form_col2:
        preferred_location = st.text_input(
            "Preferred location",
            value="Bangalore",
            placeholder="e.g., Bangalore, Hyderabad, Pune, India",
        )
        preferred_work_mode = st.segmented_control(
            "Preferred work mode",
            options=list(ALLOWED_WORK_MODES),
            default="Any",
        )

    search_submitted = st.form_submit_button("Search Jobs", type="primary")

if search_submitted:
    selected_mode = preferred_work_mode or "Any"
    if not target_role.strip():
        st.warning("Please enter a target job role.")
    elif not preferred_location.strip():
        st.warning("Please enter a preferred location.")
    else:
        try:
            with st.spinner(
                "Researching live job opportunities with Gemini and Tavily..."
            ):
                research_result = research_live_jobs(
                    role=target_role,
                    location=preferred_location,
                    experience_level=experience_level,
                    work_mode=selected_mode,
                    candidate_profile=st.session_state["resume_data"],
                )

            st.session_state["job_research_data"] = research_result
            st.success("Live job research completed!")

        except ValueError as error:
            st.session_state["job_research_data"] = None
            st.error(str(error))
        except EnvironmentError as error:
            st.session_state["job_research_data"] = None
            st.error(str(error))
        except RuntimeError as error:
            st.session_state["job_research_data"] = None
            st.error(str(error))
        except Exception as error:
            st.session_state["job_research_data"] = None
            st.error(
                f"Unable to complete live job research right now ({type(error).__name__}). "
                "Please verify your API configuration and internet connection, "
                "then try again."
            )

if st.session_state["job_research_data"] is not None:
    st.divider()
    _render_job_research(st.session_state["job_research_data"])

# --- Phase 5: Personalized Learning Roadmap ---
st.divider()
st.subheader("Personalized Learning Roadmap")
st.write(
    "Turn your skill gaps into an actionable 30-, 60-, or 90-day study plan "
    "with weekly tasks, portfolio projects, resources, and trackable milestones."
)

detected_sources = []
if st.session_state["resume_data"] is not None:
    detected_sources.append("Resume analysis")
if st.session_state["job_match_data"] is not None:
    detected_sources.append("Job description match")
if st.session_state["job_research_data"] is not None:
    detected_sources.append("Live job research")

if detected_sources:
    st.success(
        f"Using available context: {', '.join(detected_sources)}. "
        "You can also add extra notes below."
    )
else:
    st.info(
        "No resume or prior analysis detected yet. Enter your current skills "
        "below to generate a personalized roadmap manually."
    )

with st.form("learning_roadmap_form"):
    rm_col1, rm_col2 = st.columns(2)
    with rm_col1:
        roadmap_role = st.text_input(
            "Target job role",
            value="Data Scientist",
            placeholder="e.g., Data Scientist, AI Engineer, ML Engineer",
            key="roadmap_target_role",
        )
        roadmap_daily_hours = st.number_input(
            "Daily available learning hours",
            min_value=MIN_DAILY_HOURS,
            max_value=MAX_DAILY_HOURS,
            value=2.0,
            step=0.5,
            key="roadmap_daily_hours",
        )
    with rm_col2:
        roadmap_skill_level = st.segmented_control(
            "Current skill level",
            options=list(ALLOWED_SKILL_LEVELS),
            default="Beginner",
            key="roadmap_skill_level",
        )
        roadmap_duration = st.segmented_control(
            "Learning duration",
            options=list(ALLOWED_DURATIONS),
            default=60,
            format_func=lambda d: f"{d} days",
            key="roadmap_duration",
        )

    manual_skills = st.text_area(
        "Current skills / background (optional — used if no resume or to supplement)",
        height=100,
        placeholder="e.g., Python basics, SQL queries, NumPy/Pandas coursework, looking to break into fresher DS roles...",
        key="roadmap_manual_skills",
    )

    roadmap_submitted = st.form_submit_button(
        "Generate Learning Roadmap", type="primary"
    )

if roadmap_submitted:
    selected_level = roadmap_skill_level or "Beginner"
    selected_duration = roadmap_duration or 60
    if not roadmap_role.strip():
        st.warning("Please enter a target job role.")
    else:
        try:
            with st.spinner("Generating your personalized learning roadmap with Gemini..."):
                roadmap_result = generate_learning_roadmap(
                    target_role=roadmap_role,
                    skill_level=selected_level,
                    daily_hours=roadmap_daily_hours,
                    duration_days=selected_duration,
                    resume_data=st.session_state["resume_data"],
                    job_match_data=st.session_state["job_match_data"],
                    job_research_data=st.session_state["job_research_data"],
                    manual_skills=manual_skills,
                )

            st.session_state["roadmap_data"] = roadmap_result
            st.session_state["roadmap_completed_milestones"] = set()
            st.success("Personalized learning roadmap generated successfully!")

        except ValueError as error:
            st.session_state["roadmap_data"] = None
            st.error(str(error))
        except EnvironmentError as error:
            st.session_state["roadmap_data"] = None
            st.error(str(error))
        except RuntimeError as error:
            st.session_state["roadmap_data"] = None
            st.error(str(error))
        except Exception as error:
            st.session_state["roadmap_data"] = None
            st.error(
                f"Unable to generate your learning roadmap right now ({type(error).__name__}). "
                "Please verify your API configuration and internet connection, "
                "then try again."
            )

if st.session_state["roadmap_data"] is not None:
    st.divider()
    _render_learning_roadmap(st.session_state["roadmap_data"])

# --- Phase 6: AI Interview Preparation & Mock Interview ---
st.divider()
st.subheader("AI Interview Preparation")
st.write(
    "Practice realistic, one-question-at-a-time mock interviews tailored to your "
    "resume, target role, and job requirements—with instant rubric-based feedback "
    "and a final performance report."
)

interview_sources = []
if st.session_state["resume_data"] is not None:
    interview_sources.append("Resume analysis")
if st.session_state["job_match_data"] is not None:
    interview_sources.append("Job description match")
if st.session_state["job_research_data"] is not None:
    interview_sources.append("Live job research")

if interview_sources:
    st.success(
        f"Questions will draw from: {', '.join(interview_sources)}."
    )
else:
    st.info(
        "No resume uploaded yet. Questions will be generated based on your selected "
        "role, experience level, category, and difficulty."
    )

with st.form("interview_setup_form"):
    iv_col1, iv_col2 = st.columns(2)
    with iv_col1:
        iv_role = st.text_input(
            "Target job role",
            value="Data Scientist",
            placeholder="e.g., Data Scientist, AI Engineer, ML Intern",
            key="iv_target_role",
        )
        iv_category = st.selectbox(
            "Interview category",
            options=list(ALLOWED_INTERVIEW_CATEGORIES),
            index=5,
            key="iv_category",
        )
        iv_num_questions = st.segmented_control(
            "Number of questions",
            options=list(ALLOWED_QUESTION_COUNTS),
            default=5,
            format_func=lambda n: f"{n} questions",
            key="iv_num_questions",
        )
    with iv_col2:
        iv_experience = st.selectbox(
            "Experience level",
            options=list(ALLOWED_EXPERIENCE_LEVELS),
            index=0,
            key="iv_experience",
        )
        iv_difficulty = st.segmented_control(
            "Difficulty level",
            options=list(ALLOWED_DIFFICULTY_LEVELS),
            default="Medium",
            key="iv_difficulty",
        )

    generate_iv_submitted = st.form_submit_button(
        "Generate Interview Questions", type="primary"
    )

if generate_iv_submitted:
    chosen_difficulty = iv_difficulty or "Medium"
    chosen_count = iv_num_questions or 5
    if not iv_role.strip():
        st.warning("Please enter a target job role.")
    else:
        try:
            with st.spinner("Generating tailored interview questions with Gemini..."):
                questions, ctx_summary, sources_used = generate_interview_questions(
                    target_role=iv_role,
                    experience_level=iv_experience,
                    category=iv_category,
                    difficulty=chosen_difficulty,
                    num_questions=chosen_count,
                    resume_data=st.session_state["resume_data"],
                    job_match_data=st.session_state["job_match_data"],
                    job_research_data=st.session_state["job_research_data"],
                )

            st.session_state["interview_config"] = {
                "target_role": iv_role.strip(),
                "experience_level": iv_experience,
                "category": iv_category,
                "difficulty": chosen_difficulty,
                "num_questions": len(questions),
                "context_summary": ctx_summary,
                "sources_used": sources_used,
            }
            st.session_state["interview_questions"] = questions
            st.session_state["interview_current_index"] = 0
            st.session_state["interview_answers"] = {}
            st.session_state["interview_evaluations"] = {}
            st.session_state["interview_report"] = None
            st.success(f"Generated {len(questions)} interview questions. Good luck!")

        except ValueError as error:
            st.error(str(error))
        except EnvironmentError as error:
            st.error(str(error))
        except RuntimeError as error:
            st.error(str(error))
        except Exception as error:
            st.error(
                f"Unable to generate interview questions right now ({type(error).__name__}). "
                "Please verify your API configuration and internet connection, "
                "then try again."
            )

iv_questions = st.session_state["interview_questions"]
iv_cfg = st.session_state["interview_config"]

if iv_questions and isinstance(iv_cfg, dict):
    st.divider()
    total_q = len(iv_questions)
    current_idx = max(0, min(total_q - 1, st.session_state["interview_current_index"]))
    st.session_state["interview_current_index"] = current_idx
    answered_total = len(st.session_state["interview_evaluations"])

    hdr_col1, hdr_col2 = st.columns([2, 1])
    with hdr_col1:
        st.markdown(f"**Question {current_idx + 1} of {total_q}**")
        st.progress((current_idx + 1) / total_q)
    with hdr_col2:
        st.metric("Evaluated", f"{answered_total} / {total_q}")

    current_q = iv_questions[current_idx]
    with st.container(border=True):
        with st.container(horizontal=True, gap="small"):
            st.badge(_clean_text(current_q.get("category"), fallback=iv_cfg["category"]), color="blue")
            st.badge(_clean_text(current_q.get("difficulty"), fallback=iv_cfg["difficulty"]), color="orange")
            st.badge(_clean_text(current_q.get("topic"), fallback=iv_cfg["target_role"]), color="gray")
        st.markdown(f"#### {_clean_text(current_q.get('question'))}")

        hint = _clean_text(current_q.get("focus_hint"), fallback="")
        if hint:
            with st.expander("Show focus hint"):
                st.caption(hint)

    saved_answer = st.session_state["interview_answers"].get(current_idx, "")
    candidate_answer = st.text_area(
        "Your answer",
        value=saved_answer,
        height=180,
        placeholder="Type your response clearly and concisely—focus on real reasoning and examples...",
        key=f"interview_answer_input_{current_idx}",
    )

    with st.container(horizontal=True, gap="small"):
        submit_clicked = st.button(
            "Submit Answer", type="primary", key=f"iv_submit_{current_idx}"
        )
        if current_idx > 0:
            if st.button("Previous Question", key=f"iv_prev_{current_idx}"):
                st.session_state["interview_current_index"] = current_idx - 1
                st.rerun()
        if current_idx < total_q - 1:
            if st.button("Next Question", key=f"iv_next_{current_idx}"):
                st.session_state["interview_current_index"] = current_idx + 1
                st.rerun()
        else:
            report_btn_clicked = st.button(
                "Generate Final Report",
                type="secondary",
                key="iv_generate_report_last",
            )
            if report_btn_clicked:
                if not st.session_state["interview_evaluations"]:
                    st.warning("Please submit at least one answer before generating the final report.")
                else:
                    qa_history = [
                        {
                            "question": q.get("question", ""),
                            "category": q.get("category", iv_cfg["category"]),
                            "topic": q.get("topic", ""),
                            "answer": st.session_state["interview_answers"].get(i, ""),
                            "evaluation": st.session_state["interview_evaluations"].get(i),
                        }
                        for i, q in enumerate(iv_questions)
                    ]
                    try:
                        with st.spinner("Generating your final interview performance report..."):
                            report = generate_interview_report(
                                target_role=iv_cfg["target_role"],
                                experience_level=iv_cfg["experience_level"],
                                category=iv_cfg["category"],
                                difficulty=iv_cfg["difficulty"],
                                qa_history=qa_history,
                            )
                        st.session_state["interview_report"] = report
                        st.success("Final interview report generated!")
                    except (ValueError, EnvironmentError, RuntimeError) as error:
                        st.error(str(error))
                    except Exception as error:
                        st.error(
                            f"Unable to generate the final report right now ({type(error).__name__})."
                        )

        if st.button("Reset Interview", key="iv_reset_btn"):
            st.session_state["interview_config"] = None
            st.session_state["interview_questions"] = []
            st.session_state["interview_current_index"] = 0
            st.session_state["interview_answers"] = {}
            st.session_state["interview_evaluations"] = {}
            st.session_state["interview_report"] = None
            st.rerun()

    if submit_clicked:
        if not candidate_answer.strip():
            st.warning("Please type your answer before clicking Submit Answer.")
        else:
            try:
                with st.spinner("Evaluating your answer with Gemini..."):
                    evaluation = evaluate_interview_answer(
                        question=current_q.get("question", ""),
                        candidate_answer=candidate_answer,
                        target_role=iv_cfg["target_role"],
                        experience_level=iv_cfg["experience_level"],
                        difficulty=iv_cfg["difficulty"],
                        candidate_context=iv_cfg.get("context_summary", ""),
                    )
                st.session_state["interview_answers"][current_idx] = candidate_answer.strip()
                st.session_state["interview_evaluations"][current_idx] = evaluation
                st.session_state["interview_report"] = None
                st.rerun()
            except (ValueError, EnvironmentError, RuntimeError) as error:
                st.error(str(error))
            except Exception as error:
                st.error(
                    f"Unable to evaluate your answer right now ({type(error).__name__})."
                )

    current_eval = st.session_state["interview_evaluations"].get(current_idx)
    if isinstance(current_eval, dict):
        st.markdown("##### Feedback for this answer")
        _render_interview_evaluation(current_eval)

    # Also show report button once all questions are answered even if viewing an earlier question
    if (
        current_idx < total_q - 1
        and answered_total == total_q
        and st.session_state["interview_report"] is None
    ):
        if st.button("Generate Final Report", key="iv_generate_report_any"):
            qa_history = [
                {
                    "question": q.get("question", ""),
                    "category": q.get("category", iv_cfg["category"]),
                    "topic": q.get("topic", ""),
                    "answer": st.session_state["interview_answers"].get(i, ""),
                    "evaluation": st.session_state["interview_evaluations"].get(i),
                }
                for i, q in enumerate(iv_questions)
            ]
            try:
                with st.spinner("Generating your final interview performance report..."):
                    report = generate_interview_report(
                        target_role=iv_cfg["target_role"],
                        experience_level=iv_cfg["experience_level"],
                        category=iv_cfg["category"],
                        difficulty=iv_cfg["difficulty"],
                        qa_history=qa_history,
                    )
                st.session_state["interview_report"] = report
                st.success("Final interview report generated!")
            except (ValueError, EnvironmentError, RuntimeError) as error:
                st.error(str(error))
            except Exception as error:
                st.error(
                    f"Unable to generate the final report right now ({type(error).__name__})."
                )

    if st.session_state["interview_report"] is not None:
        st.divider()
        _render_interview_report(
            st.session_state["interview_report"],
            iv_questions,
            st.session_state["interview_answers"],
            st.session_state["interview_evaluations"],
        )


