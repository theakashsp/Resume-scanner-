"""Interview state machine helpers: difficulty scaling, topic planning, duration & follow-up bounds."""
from __future__ import annotations

from typing import Any

DURATION_TO_MAX_QUESTIONS: dict[int, int] = {
    15: 5,
    30: 8,
    45: 12,
    60: 15,
}

MAX_FOLLOWUPS_PER_TOPIC = 2
DIFFICULTY_LADDER = ["Beginner", "Intermediate", "Advanced"]

ROLE_DEFAULT_TOPICS: dict[str, list[str]] = {
    "Backend Developer": ["REST APIs", "Databases & SQL", "Authentication & Security", "Caching & Scalability", "System Design"],
    "MERN Stack Developer": ["MongoDB", "Express.js", "React", "Node.js", "Authentication & JWT", "REST APIs"],
    "Full Stack Developer": ["Frontend Architecture", "Backend APIs", "Databases & SQL", "Authentication", "Deployment & Docker"],
    "Python Developer": ["Python Internals", "FastAPI / Django", "SQL & ORM", "Async Programming", "Testing & Debugging"],
    "Software Engineer": ["Data Structures & Algorithms", "OOP & Design Patterns", "DBMS & SQL", "Operating Systems", "System Design"],
    "AI Application Developer": ["LLM Prompting & Structured Output", "RAG & Vector Search", "Python & FastAPI", "Evaluation & Guardrails", "Model Serving"],
}


def resolve_initial_difficulty(configured: str, experience_years: float = 0.0) -> str:
    if configured in DIFFICULTY_LADDER:
        return configured
    if experience_years >= 3:
        return "Intermediate"
    return "Beginner"


def step_difficulty(current: str, score: int, configured_mode: str) -> str:
    """Adapt difficulty dynamically only when configured mode is Adaptive."""
    if configured_mode in DIFFICULTY_LADDER:
        return configured_mode
    idx = DIFFICULTY_LADDER.index(current) if current in DIFFICULTY_LADDER else 1
    if score >= 78 and idx < len(DIFFICULTY_LADDER) - 1:
        return DIFFICULTY_LADDER[idx + 1]
    if score < 50 and idx > 0:
        return DIFFICULTY_LADDER[idx - 1]
    return DIFFICULTY_LADDER[idx]


def build_topic_plan(
    *,
    target_role: str,
    interview_type: str,
    resume_context: dict[str, Any],
    job_description: str = "",
) -> list[str]:
    """Build an ordered, deduplicated interview topic queue grounded in resume & JD."""
    topics: list[str] = []
    seen: set[str] = set()

    def _add(t: str) -> None:
        clean = " ".join(str(t).split()).strip()
        low = clean.lower()
        if clean and low not in seen:
            seen.add(low)
            topics.append(clean)

    # Project-focused interviews prioritize actual resume projects first
    projects = resume_context.get("projects") or []
    if interview_type in ("Project-Based Interview", "Complete Mock Interview") and projects:
        _add("Project Architecture & Implementation")

    # HR / Behavioral interview topics
    if interview_type == "HR Interview":
        for hr_topic in (
            "Background & Motivation",
            "Team Collaboration & Conflict Resolution",
            "Ownership & Problem Solving",
            "Project Challenges & Trade-offs",
            "Career Goals & Role Alignment",
        ):
            _add(hr_topic)
        return topics

    # Resume-evidenced skills first
    for skill in (resume_context.get("matched_skills") or [])[:8]:
        _add(skill)

    # JD-derived keywords if provided
    if job_description:
        from skills import extract_comprehensive_skills
        jd_skills = extract_comprehensive_skills(job_description).get("all_skills") or []
        for s in jd_skills[:5]:
            _add(s)

    # Role baseline topics to ensure comprehensive coverage
    role_defaults = ROLE_DEFAULT_TOPICS.get(target_role, ROLE_DEFAULT_TOPICS["Software Engineer"])
    for rt in role_defaults:
        _add(rt)

    if interview_type == "Complete Mock Interview":
        _add("Behavioral & Ownership")
        _add("System Design")

    if projects and "Project Explanation" not in seen:
        _add("Project Explanation")

    return topics or ["Problem Solving", "Core Programming", "Databases", "System Design"]


def pick_next_topic(
    topic_plan: list[str],
    topics_covered: list[str],
    current_topic: str | None = None,
) -> str:
    covered_low = {t.lower() for t in topics_covered}
    for t in topic_plan:
        if t.lower() not in covered_low and (not current_topic or t.lower() != current_topic.lower()):
            return t
    # Cycle through least-recently covered topic if all have been visited
    for t in topic_plan:
        if not current_topic or t.lower() != current_topic.lower():
            return t
    return topic_plan[0] if topic_plan else "Software Engineering"
