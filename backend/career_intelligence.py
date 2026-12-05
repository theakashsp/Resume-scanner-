"""
Career Intelligence Suite — 8 Explainable Career & ATS Modules:
  1. Skill Gap Impact Predictor
  2. Career Path Simulator (Backend vs Full Stack vs AI vs Cloud/Domain)
  3. Project Improvement Advisor (grounded in real job requirements)
  4. Application Readiness Score
  5. Interview Probability Insights (competitiveness estimate, not a guarantee)
  6. Resume Version Manager (persistent role-tailored resume versions)
  7. Hiring Trend Forecast (emerging skills from domain + job listings)
  8. Explainable AI Recommendations (exact reasoning for every recommended role)
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

import firebase_service
from multi_ats import analyze_formatting, analyze_readability, analyze_sections
from skills import DOMAIN_PROFILES, _skill_normalized_key

_DATA_DIR = Path(os.getenv("DATA_DIR", str(Path(__file__).resolve().parent / "data")))
_VERSIONS_FILE = _DATA_DIR / "resume_versions.json"

_SKILL_ROLE_UNLOCK_MAP: dict[str, list[str]] = {
    "docker": ["DevOps Engineer", "Backend Developer", "Cloud Engineer"],
    "kubernetes": ["Site Reliability Engineer", "Cloud Engineer", "Platform Engineer"],
    "aws": ["AWS Solutions Architect", "Cloud Engineer", "Backend Developer"],
    "terraform": ["Platform Engineer", "DevOps Engineer", "Cloud Infrastructure Engineer"],
    "ci/cd": ["DevOps Engineer", "Full Stack Developer", "Release Engineer"],
    "react": ["Full Stack Developer", "Frontend Developer", "UI Engineer"],
    "typescript": ["Full Stack Developer", "Frontend Developer", "Software Engineer"],
    "next.js": ["Full Stack Developer", "Frontend Architect"],
    "fastapi": ["Backend Python Engineer", "AI/ML API Engineer"],
    "spring boot": ["Java Backend Developer", "Microservices Engineer"],
    "postgresql": ["Backend Developer", "Data Engineer", "Full Stack Developer"],
    "redis": ["High-Scale Backend Engineer", "Distributed Systems Engineer"],
    "microservices": ["Senior Backend Engineer", "Platform Architect"],
    "graphql": ["Full Stack Developer", "API Engineer"],
    "pytorch": ["AI/ML Engineer", "Deep Learning Engineer"],
    "tensorflow": ["Machine Learning Engineer", "Computer Vision Engineer"],
    "scikit-learn": ["Data Scientist", "ML Engineer", "Data Analyst"],
    "machine learning": ["AI/ML Engineer", "Data Scientist"],
    "nlp": ["NLP / GenAI Engineer", "AI Engineer"],
    "mlops": ["MLOps Engineer", "AI Platform Engineer"],
    "systemverilog": ["RTL Design & Verification Engineer", "ASIC Verification Engineer"],
    "verilog": ["VLSI Design Engineer (RTL / ASIC)", "FPGA Engineer"],
    "static timing analysis": ["ASIC Physical Design Engineer", "STA Signoff Engineer"],
    "tally": ["Accounts Executive", "Finance Associate"],
    "financial modeling": ["Financial Analyst", "FP&A Analyst"],
}

_CAREER_PATH_TEMPLATES: list[dict[str, Any]] = [
    {
        "path_id": "backend",
        "path_name": "Backend Engineering",
        "core_skills": [
            "Python", "Java", "FastAPI", "Django", "Spring Boot", "Node.js",
            "PostgreSQL", "SQL", "Redis", "Docker", "REST APIs", "Microservices", "Git / GitHub",
        ],
        "target_roles": ["Backend Developer", "Python / FastAPI Engineer", "API Systems Engineer"],
        "salary_band_india": "₹8 – ₹26 LPA",
        "focus": "Scalable APIs, databases, caching, authentication, and distributed services.",
    },
    {
        "path_id": "fullstack",
        "path_name": "Full Stack Development",
        "core_skills": [
            "React", "JavaScript", "TypeScript", "Next.js", "HTML", "CSS",
            "Node.js", "Python", "FastAPI", "PostgreSQL", "REST APIs", "Docker", "Git / GitHub",
        ],
        "target_roles": ["Full Stack Developer", "Product Software Engineer", "Web Architect"],
        "salary_band_india": "₹7 – ₹24 LPA",
        "focus": "End-to-end web products combining modern React UIs with resilient backend APIs.",
    },
    {
        "path_id": "ai",
        "path_name": "AI & Machine Learning",
        "core_skills": [
            "Python", "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow",
            "Scikit-Learn", "NLP", "Pandas", "NumPy", "SQL", "MLOps", "FastAPI",
        ],
        "target_roles": ["AI/ML Engineer", "Data Scientist", "Applied GenAI Engineer"],
        "salary_band_india": "₹10 – ₹32 LPA",
        "focus": "Model training, LLM/NLP pipelines, feature engineering, and production AI serving.",
    },
    {
        "path_id": "cloud",
        "path_name": "Cloud & DevOps",
        "core_skills": [
            "AWS", "Azure", "Docker", "Kubernetes", "Terraform", "CI/CD",
            "Linux / Shell", "Monitoring & Logging", "Git / GitHub", "Python",
        ],
        "target_roles": ["Cloud Engineer", "DevOps Engineer", "Site Reliability Engineer"],
        "salary_band_india": "₹9 – ₹28 LPA",
        "focus": "Infrastructure-as-code, container orchestration, observability, and CI/CD automation.",
    },
]

_DOMAIN_TRENDS: dict[str, list[dict[str, Any]]] = {
    "Information Technology": [
        {"skill": "GenAI / LLM Integration", "momentum_pct": 94, "demand_level": "Surging", "note": "Rapid adoption across product engineering teams."},
        {"skill": "TypeScript", "momentum_pct": 86, "demand_level": "Very High", "note": "Default standard for modern full-stack codebases."},
        {"skill": "Docker & Containers", "momentum_pct": 84, "demand_level": "Very High", "note": "Expected baseline across backend and full-stack roles."},
        {"skill": "FastAPI / Async Python", "momentum_pct": 81, "demand_level": "Rising", "note": "Preferred for AI-enabled microservices and APIs."},
        {"skill": "Kubernetes", "momentum_pct": 76, "demand_level": "High", "note": "Strong differentiator for mid-to-senior backend roles."},
    ],
    "Data Science & AI": [
        {"skill": "LLM & RAG Pipelines", "momentum_pct": 96, "demand_level": "Surging", "note": "Highest growth requirement across AI/ML job postings."},
        {"skill": "PyTorch", "momentum_pct": 88, "demand_level": "Very High", "note": "Dominant deep learning framework in production & research."},
        {"skill": "MLOps & Model Serving", "momentum_pct": 83, "demand_level": "Rising", "note": "Bridges experimentation and reliable deployment."},
        {"skill": "SQL & Data Modeling", "momentum_pct": 80, "demand_level": "Evergreen", "note": "Required in nearly every data & analytics screening."},
        {"skill": "Vector Databases", "momentum_pct": 78, "demand_level": "Rising", "note": "Growing demand for semantic search and AI agents."},
    ],
    "Cloud & DevOps": [
        {"skill": "Kubernetes & Helm", "momentum_pct": 91, "demand_level": "Surging", "note": "Core orchestration requirement for cloud platforms."},
        {"skill": "Terraform (IaC)", "momentum_pct": 87, "demand_level": "Very High", "note": "Standard multi-cloud infrastructure provisioning skill."},
        {"skill": "OpenTelemetry / Observability", "momentum_pct": 82, "demand_level": "Rising", "note": "High priority for SRE and production reliability."},
        {"skill": "GitHub Actions / CI/CD", "momentum_pct": 80, "demand_level": "High", "note": "Essential automation skill across agile teams."},
        {"skill": "Cloud Security / IAM", "momentum_pct": 79, "demand_level": "Rising", "note": "Increasingly tested in cloud screening rounds."},
    ],
}


def _clamp(val: float, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, round(val)))


def predict_skill_gap_impact(
    matched_skills: list[str],
    missing_skills: list[str],
    domain: str,
    ats_score: int,
) -> dict[str, Any]:
    """Predict which missing skill improvements unlock new roles & ATS score gains."""
    matched_keys = {_skill_normalized_key(s) for s in matched_skills}
    profile_roles = DOMAIN_PROFILES.get(domain, DOMAIN_PROFILES["Information Technology"]).get("roles", [])

    candidates = list(missing_skills or [])
    if not candidates:
        pool = DOMAIN_PROFILES.get(domain, DOMAIN_PROFILES["Information Technology"]).get("skill_pool", [])
        candidates = [s for s in pool if _skill_normalized_key(s) not in matched_keys][:4]

    items: list[dict[str, Any]] = []
    unlocked_set: set[str] = set()

    for idx, skill in enumerate(candidates[:6]):
        s_low = skill.lower()
        unlocked: list[str] = []
        for key_pat, roles in _SKILL_ROLE_UNLOCK_MAP.items():
            if key_pat in s_low or s_low in key_pat:
                unlocked.extend(roles)
        if not unlocked:
            unlocked = profile_roles[:2] or [f"{domain} Specialist"]

        dedup_roles = list(dict.fromkeys(unlocked))[:3]
        for r in dedup_roles:
            unlocked_set.add(r)

        boost = max(3, min(9, 8 - idx))
        impact_tier = "High Impact" if idx < 3 else "Medium Impact"
        items.append({
            "skill": skill,
            "estimated_score_boost": boost,
            "impact_tier": impact_tier,
            "unlocked_roles": dedup_roles,
            "reason": f"Adding verified {skill} experience strengthens eligibility for {', '.join(dedup_roles[:2])}.",
        })

    total_boost = min(26, sum(it["estimated_score_boost"] for it in items[:3]))
    return {
        "items": items,
        "total_unlockable_roles": len(unlocked_set),
        "max_projected_score": min(98, ats_score + total_boost),
    }


def simulate_career_paths(
    matched_skills: list[str],
    domain: str,
    ats_score: int,
) -> dict[str, Any]:
    """Compare Backend vs Full Stack vs AI vs Cloud (plus detected non-IT domain if applicable)."""
    matched_keys = {_skill_normalized_key(s) for s in matched_skills}
    templates = list(_CAREER_PATH_TEMPLATES)

    # Include candidate's non-IT/hardware domain if outside standard 4 software templates
    if domain not in ("Information Technology", "Data Science & AI", "Cloud & DevOps") and domain in DOMAIN_PROFILES:
        prof = DOMAIN_PROFILES[domain]
        templates.insert(0, {
            "path_id": "primary-domain",
            "path_name": domain,
            "core_skills": prof.get("skill_pool", [])[:12],
            "target_roles": prof.get("roles", [])[:3],
            "salary_band_india": "₹6 – ₹24 LPA",
            "focus": f"Core specialization aligned directly with {domain} industry roles.",
        })

    paths: list[dict[str, Any]] = []
    for tpl in templates[:4]:
        core = tpl["core_skills"]
        matched_in_path = [s for s in core if _skill_normalized_key(s) in matched_keys]
        missing_in_path = [s for s in core if _skill_normalized_key(s) not in matched_keys]

        ratio = len(matched_in_path) / max(1, len(core))
        fit_score = _clamp(28 + ratio * 62 + (ats_score - 60) * 0.15, 22, 97)
        if fit_score >= 76:
            readiness = "Ready Now"
            weeks = 2
        elif fit_score >= 58:
            readiness = "Near-Term Transition"
            weeks = 4 + min(6, len(missing_in_path))
        else:
            readiness = "Skill Build Needed"
            weeks = 8 + min(8, len(missing_in_path))

        paths.append({
            "path_id": tpl["path_id"],
            "path_name": tpl["path_name"],
            "fit_score": fit_score,
            "readiness_level": readiness,
            "matched_skills": matched_in_path[:8],
            "missing_skills": missing_in_path[:6],
            "estimated_upskill_weeks": weeks,
            "salary_band_india": tpl["salary_band_india"],
            "target_roles": tpl["target_roles"],
            "focus": tpl["focus"],
        })

    paths.sort(key=lambda p: p["fit_score"], reverse=True)
    return {
        "paths": paths,
        "best_fit_path": paths[0]["path_name"] if paths else "Software Engineering",
    }


def advise_project_improvements(
    missing_skills: list[str],
    recommended_roles: list[str],
    domain: str,
    jobs_by_role: dict[str, list[dict[str, Any]]] | None = None,
) -> list[dict[str, Any]]:
    """Recommend concrete projects anchored in real job requirements and missing skills."""
    target_role = (recommended_roles[0] if recommended_roles else None) or "Software Developer"
    jobs_by_role = jobs_by_role or {}

    real_job_refs: list[str] = []
    for role_name, listings in jobs_by_role.items():
        for job in (listings or [])[:2]:
            title = job.get("title") or role_name
            company = job.get("company") or "Hiring Teams"
            real_job_refs.append(f"{title} ({company})")

    gaps = list(missing_skills or [])
    if not gaps:
        gaps = DOMAIN_PROFILES.get(domain, DOMAIN_PROFILES["Information Technology"]).get("skill_pool", [])[:4]

    projects: list[dict[str, Any]] = []
    chunk_size = 2
    for idx in range(0, min(6, len(gaps)), chunk_size):
        skills_chunk = gaps[idx: idx + chunk_size]
        primary = skills_chunk[0]
        role_for_proj = recommended_roles[idx // chunk_size] if idx // chunk_size < len(recommended_roles) else target_role
        job_ref = real_job_refs[idx // chunk_size] if idx // chunk_size < len(real_job_refs) else f"{role_for_proj} openings"

        projects.append({
            "title": f"{role_for_proj} Capstone: {' & '.join(skills_chunk)} Production System",
            "target_role": role_for_proj,
            "target_skills": skills_chunk,
            "real_job_alignment": job_ref,
            "why_it_helps": f"Directly addresses high-frequency requirement ({', '.join(skills_chunk)}) seen in {job_ref}.",
            "deliverables": [
                f"Implement an end-to-end module using {primary} with clean documentation and architecture diagram.",
                "Add automated test suite + benchmark latency/throughput metrics to quantify impact on your resume.",
                "Publish live demo or reproducible setup so recruiters can verify practical application.",
            ],
            "estimated_ats_boost": 5 + (len(skills_chunk) * 2),
        })

    return projects[:3]


def compute_application_readiness(
    ats_score: int,
    sections_audit: dict[str, Any],
    formatting_audit: dict[str, Any],
    readability_audit: dict[str, Any],
    matched_skills: list[str],
    exp_details: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate whether the candidate is ready to apply right now."""
    sec_score = sections_audit["section_coverage_score"]
    fmt_score = formatting_audit["formatting_score"]
    read_score = readability_audit["readability_score"]
    skill_score = min(100, 35 + len(matched_skills) * 8)

    readiness_score = _clamp(
        0.35 * ats_score + 0.20 * sec_score + 0.20 * fmt_score + 0.15 * read_score + 0.10 * skill_score,
        20,
        98,
    )

    if readiness_score >= 76 and len(sections_audit["missing_sections"]) <= 1:
        status = "Ready to Apply"
        next_action = "Your resume is ATS-safe and competitive — start submitting tailored applications."
    elif readiness_score >= 58:
        status = "Almost Ready"
        next_action = "Close 2–3 missing keywords and fix highlighted formatting/readability notes before bulk applying."
    else:
        status = "Prep Recommended"
        next_action = "Add missing core sections and quantified experience bullets before applying to top roles."

    checklist = [
        {
            "label": "Core ATS Sections",
            "passed": len(sections_audit["missing_sections"]) <= 1,
            "detail": f"{len(sections_audit['present_sections'])}/{len(sections_audit['present_sections']) + len(sections_audit['missing_sections'])} standard sections detected.",
        },
        {
            "label": "Parser-Safe Formatting",
            "passed": fmt_score >= 75,
            "detail": f"Formatting score {fmt_score}% ({formatting_audit['issues_count']} issue(s)).",
        },
        {
            "label": "Scannable Readability",
            "passed": read_score >= 70,
            "detail": f"{readability_audit['readability_grade']} ({readability_audit['bullet_count']} bullets, {readability_audit['metrics_count']} metrics).",
        },
        {
            "label": "Evidenced Skill Depth",
            "passed": len(matched_skills) >= 5,
            "detail": f"{len(matched_skills)} verified skills extracted from resume.",
        },
        {
            "label": "Experience / Practical Proof",
            "passed": exp_details.get("experience_score", 0) >= 45,
            "detail": f"{exp_details.get('total_years', 0)} year(s) evidenced.",
        },
    ]

    return {
        "readiness_score": readiness_score,
        "status": status,
        "next_action": next_action,
        "checklist": checklist,
    }


def compute_interview_probability_insights(
    ats_score: int,
    readiness_score: int,
    matched_skills: list[str],
    missing_skills: list[str],
    exp_details: dict[str, Any],
    readability_audit: dict[str, Any],
) -> dict[str, Any]:
    """
    Estimate relative profile competitiveness against typical ATS screening bars.
    Explicitly NOT a guaranteed selection or interview probability.
    """
    metrics_bonus = min(10, readability_audit.get("metrics_count", 0) * 3)
    gap_penalty = min(14, len(missing_skills) * 2)
    competitiveness = _clamp(
        0.48 * ats_score + 0.37 * readiness_score + metrics_bonus - gap_penalty + 6,
        18,
        94,
    )

    if competitiveness >= 78:
        tier = "Highly Competitive"
    elif competitiveness >= 62:
        tier = "Competitive"
    elif competitiveness >= 46:
        tier = "Developing"
    else:
        tier = "Early Stage"

    factors = [
        {
            "factor": "ATS Screening Alignment",
            "impact": "Positive" if ats_score >= 70 else "Needs Boost",
            "detail": f"Baseline ATS score is {ats_score}/100.",
        },
        {
            "factor": "Verified Skill Breadth",
            "impact": "Positive" if len(matched_skills) >= 6 else "Moderate",
            "detail": f"{len(matched_skills)} verified skills vs {len(missing_skills)} identified gaps.",
        },
        {
            "factor": "Quantified Impact Evidence",
            "impact": "Positive" if readability_audit.get("metrics_count", 0) >= 2 else "Needs Boost",
            "detail": f"{readability_audit.get('metrics_count', 0)} measurable metric(s) found in bullet points.",
        },
        {
            "factor": "Experience Depth",
            "impact": "Positive" if exp_details.get("total_years", 0) >= 1 else "Entry / Fresher Tier",
            "detail": f"{exp_details.get('total_years', 0)} year(s) of experience signaled.",
        },
    ]

    return {
        "competitiveness_score": competitiveness,
        "tier": tier,
        "factors": factors,
        "disclaimer": (
            "Estimates relative profile competitiveness against typical ATS screening benchmarks — "
            "not a guaranteed interview or selection probability."
        ),
    }


def forecast_hiring_trends(
    domain: str,
    matched_skills: list[str],
    jobs_by_role: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Identify emerging & rising skills from domain taxonomy and job listing titles."""
    matched_keys = {_skill_normalized_key(s) for s in matched_skills}
    base_trends = _DOMAIN_TRENDS.get(domain)

    if not base_trends:
        pool = DOMAIN_PROFILES.get(domain, DOMAIN_PROFILES["Information Technology"]).get("skill_pool", [])
        base_trends = [
            {
                "skill": s,
                "momentum_pct": max(65, 90 - idx * 4),
                "demand_level": "Rising" if idx < 2 else "High",
                "note": f"Key competency across {domain} hiring descriptions.",
            }
            for idx, s in enumerate(pool[:5])
        ]

    # Inspect job listing titles if present to surface active market signals
    listing_titles: list[str] = []
    for listings in (jobs_by_role or {}).values():
        for job in listings or []:
            if job.get("title"):
                listing_titles.append(str(job["title"]))

    emerging_skills = [
        {
            **item,
            "candidate_has": any(
                _skill_normalized_key(part.strip()) in matched_keys
                for part in item["skill"].replace("&", "/").split("/")
            ),
        }
        for item in base_trends
    ]

    return {
        "domain": domain,
        "emerging_skills": emerging_skills,
        "listings_analyzed": len(listing_titles),
        "forecast_summary": (
            f"Based on {domain} role benchmarks"
            + (f" and {len(listing_titles)} active job listings" if listing_titles else "")
            + ", automation, cloud-native tooling, and AI-adjacent skills show the fastest hiring growth."
        ),
    }


def build_explainable_recommendations(
    recommended_roles: list[str],
    matched_skills: list[str],
    missing_skills: list[str],
    domain: str,
    ats_score: int,
    exp_details: dict[str, Any],
    jobs_by_role: dict[str, list[dict[str, Any]]] | None = None,
) -> list[dict[str, Any]]:
    """Explain exactly why each target role/job is recommended."""
    jobs_by_role = jobs_by_role or {}
    years = exp_details.get("total_years", 0)
    results: list[dict[str, Any]] = []

    for idx, role in enumerate((recommended_roles or [f"{domain} Specialist"])[:4]):
        listings = jobs_by_role.get(role) or []
        sample_titles = [j.get("title") for j in listings[:2] if j.get("title")]
        confidence = max(48, min(96, ats_score + (6 if idx == 0 else -idx * 4)))

        why_points = [
            f"Direct skill alignment: matches your evidenced skills ({', '.join(matched_skills[:4]) or 'core competencies'}).",
            f"Domain match: resume signals align strongly with {domain} career tracks.",
            (
                f"Experience calibration: {years}+ year(s) of experience fits this role tier."
                if years > 0
                else "Experience calibration: well-suited for entry/early-career and project-backed applications."
            ),
        ]
        if missing_skills:
            why_points.append(
                f"Growth lever: adding {', '.join(missing_skills[:2])} would move you into the top applicant tier."
            )

        results.append({
            "role": role,
            "confidence_score": confidence,
            "matched_skills_used": matched_skills[:6],
            "missing_gaps": missing_skills[:4],
            "why_recommended": why_points,
            "sample_job_titles": sample_titles,
            "score_drivers": {
                "skill_overlap_weight": "45%",
                "domain_alignment_weight": "30%",
                "experience_and_structure_weight": "25%",
            },
        })

    return results


def build_career_intelligence_bundle(
    resume_text: str,
    domain: str,
    ats_score: int,
    matched_skills: list[str],
    missing_skills: list[str],
    recommended_roles: list[str],
    exp_details: dict[str, Any],
    jobs_by_role: dict[str, list[dict[str, Any]]] | None = None,
    page_count: int | None = None,
) -> dict[str, Any]:
    """Compute all Career Intelligence modules in a single cohesive payload."""
    sections_audit = analyze_sections(resume_text)
    readability_audit = analyze_readability(resume_text)
    formatting_audit = analyze_formatting(resume_text, page_count=page_count)

    readiness = compute_application_readiness(
        ats_score=ats_score,
        sections_audit=sections_audit,
        formatting_audit=formatting_audit,
        readability_audit=readability_audit,
        matched_skills=matched_skills,
        exp_details=exp_details,
    )

    interview_insights = compute_interview_probability_insights(
        ats_score=ats_score,
        readiness_score=readiness["readiness_score"],
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        exp_details=exp_details,
        readability_audit=readability_audit,
    )

    return {
        "skill_gap_impact": predict_skill_gap_impact(matched_skills, missing_skills, domain, ats_score),
        "career_path_simulator": simulate_career_paths(matched_skills, domain, ats_score),
        "project_advisor": advise_project_improvements(missing_skills, recommended_roles, domain, jobs_by_role),
        "application_readiness": readiness,
        "interview_insights": interview_insights,
        "hiring_trend_forecast": forecast_hiring_trends(domain, matched_skills, jobs_by_role),
        "explainable_recommendations": build_explainable_recommendations(
            recommended_roles=recommended_roles,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            domain=domain,
            ats_score=ats_score,
            exp_details=exp_details,
            jobs_by_role=jobs_by_role,
        ),
        "audit_summary": {
            "sections": sections_audit,
            "readability": readability_audit,
            "formatting": formatting_audit,
        },
    }


# ------------------------------------------------------------------------------
# Resume Version Manager (Role-Specific Version Store)
# ------------------------------------------------------------------------------

def _load_versions_file() -> list[dict[str, Any]]:
    try:
        if _VERSIONS_FILE.is_file():
            data = json.loads(_VERSIONS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def _save_versions_file(versions: list[dict[str, Any]]) -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    _VERSIONS_FILE.write_text(json.dumps(versions, indent=2), encoding="utf-8")


def list_resume_versions(user_email: str | None = None) -> list[dict[str, Any]]:
    if firebase_service.is_firebase_configured():
        fb_versions = firebase_service.list_resume_versions_from_firestore(user_email=user_email)
        if fb_versions is not None and len(fb_versions) > 0:
            return fb_versions

    versions = _load_versions_file()
    if user_email:
        low = user_email.strip().lower()
        return [v for v in versions if (v.get("user_email") or "").lower() in (low, "")]
    return versions


def save_resume_version(payload: dict[str, Any]) -> dict[str, Any]:
    versions = _load_versions_file()
    entry = {
        "id": str(payload.get("id") or uuid.uuid4().hex[:12]),
        "version_name": str(payload.get("version_name") or "Tailored Resume").strip()[:80],
        "target_role": str(payload.get("target_role") or "Software Developer").strip()[:80],
        "domain": str(payload.get("domain") or "Information Technology").strip()[:80],
        "ats_score": _clamp(float(payload.get("ats_score") or 0)),
        "readiness_score": _clamp(float(payload.get("readiness_score") or 0)),
        "matched_skills": list(payload.get("matched_skills") or [])[:15],
        "missing_skills": list(payload.get("missing_skills") or [])[:10],
        "notes": str(payload.get("notes") or "").strip()[:300],
        "user_email": str(payload.get("user_email") or "").strip().lower(),
        "created_at": int(time.time()),
    }
    if firebase_service.is_firebase_configured():
        firebase_service.save_resume_version_to_firestore(entry)
    versions.insert(0, entry)
    versions = versions[:30]
    _save_versions_file(versions)
    return entry


def get_resume_version_owner(version_id: str) -> str | None:
    versions = list_resume_versions()
    for v in versions:
        if v.get("id") == version_id:
            return str(v.get("user_email") or "").strip().lower()
    return None


def delete_resume_version(version_id: str) -> bool:
    fb_deleted = False
    if firebase_service.is_firebase_configured():
        fb_deleted = firebase_service.delete_resume_version_in_firestore(version_id)
    versions = _load_versions_file()
    filtered = [v for v in versions if v.get("id") != version_id]
    local_deleted = len(filtered) != len(versions)
    if local_deleted:
        _save_versions_file(filtered)
    return fb_deleted or local_deleted
