"""
Multi-ATS Score Simulator Engine.

Evaluates a candidate's resume against multiple job descriptions simultaneously,
simulating how major ATS engines (Workday, Greenhouse, Lever, Taleo) score:
  1. Keyword & Skill Matching
  2. Section Completeness & Missing Sections
  3. Readability & Scannability
  4. Formatting & Parseability Issues
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from skills import (
    _RELATED_SKILL_GROUPS,
    _skill_normalized_key,
    detect_domain,
    evaluate_ats_score,
    extract_comprehensive_skills,
    extract_experience_details,
)

MAX_SIMULATION_JOBS = 10

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can",
    "could", "do", "does", "for", "from", "good", "great", "had", "has", "have",
    "he", "her", "here", "high", "his", "if", "in", "into", "is", "it", "its",
    "job", "join", "knowledge", "looking", "may", "more", "must", "need", "new",
    "nice", "not", "of", "on", "one", "or", "other", "our", "out", "over",
    "plus", "preferred", "required", "requirements", "responsibilities", "role",
    "same", "should", "skills", "some", "strong", "such", "team", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "this", "those",
    "through", "to", "under", "up", "use", "using", "very", "we", "well", "what",
    "when", "where", "which", "while", "who", "will", "with", "within", "work",
    "working", "would", "years", "year", "you", "your", "ability", "able",
    "across", "also", "build", "building", "candidate", "candidates", "collaborate",
    "company", "degree", "deliver", "design", "develop", "developing", "development",
    "drive", "end", "ensure", "environment", "etc", "excellent", "experience",
    "experienced", "fast", "hands", "help", "ideal", "including", "industry",
    "least", "like", "maintain", "make", "manage", "minimum", "modern", "paced",
    "part", "people", "position", "problems", "process", "product", "projects",
    "proven", "related", "responsibilities", "seeking", "solutions", "someone",
    "support", "systems", "take", "technical", "technology", "tools", "understanding",
    "written", "verbal", "communication", "bachelor", "master",
}

_SECTION_SPECS: list[dict[str, Any]] = [
    {
        "key": "contact_info",
        "label": "Contact Information",
        "importance": "Critical",
        "pattern": re.compile(r"@|\b(?:\+?\d{1,3}[\-\s]?)?\d{9,12}\b|linkedin\.com|github\.com", re.I),
        "recommendation": "Include a clear email address, phone number, and LinkedIn/GitHub link in the top header (not inside an image or header/footer box).",
    },
    {
        "key": "summary_objective",
        "label": "Professional Summary",
        "importance": "High",
        "pattern": re.compile(r"\b(professional\s+summary|executive\s+summary|summary|career\s+objective|objective|profile|about\s+me)\b", re.I),
        "recommendation": "Add a concise 2-4 line Professional Summary targeting the role and highlighting core domain keywords.",
    },
    {
        "key": "experience",
        "label": "Work Experience",
        "importance": "Critical",
        "pattern": re.compile(r"\b(work\s+experience|professional\s+experience|experience|work\s+history|employment|internships?)\b", re.I),
        "recommendation": "Include a dedicated 'Work Experience' or 'Internships' section with reverse-chronological dates and quantified bullet points.",
    },
    {
        "key": "skills",
        "label": "Technical / Core Skills",
        "importance": "Critical",
        "pattern": re.compile(r"\b(technical\s+skills|core\s+competencies|skills|technologies|tech\s+stack|tools\s*&\s*technologies)\b", re.I),
        "recommendation": "Add a clearly labeled 'Skills' section grouped by category so ATS keyword parsers index your stack accurately.",
    },
    {
        "key": "education",
        "label": "Education",
        "importance": "High",
        "pattern": re.compile(r"\b(education|academic\s+background|academics|b\.tech|b\.e\.?|m\.tech|b\.sc|m\.sc|mba|bachelor|master|university|college)\b", re.I),
        "recommendation": "Include an 'Education' section listing degree, institution, graduation year, and GPA/percentage if strong.",
    },
    {
        "key": "projects_certs",
        "label": "Projects & Certifications",
        "importance": "Medium",
        "pattern": re.compile(r"\b(projects?|certifications?|certificates?|licenses?|achievements?|publications?)\b", re.I),
        "recommendation": "Add a 'Projects' or 'Certifications' section to provide concrete proof of applied skills.",
    },
]


def _clamp(value: float, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, round(value)))


def analyze_sections(resume_text: str) -> dict[str, Any]:
    """Detect standard ATS resume sections and identify missing ones."""
    present: list[dict[str, str]] = []
    missing: list[dict[str, str]] = []

    for spec in _SECTION_SPECS:
        if spec["pattern"].search(resume_text):
            present.append({
                "key": spec["key"],
                "label": spec["label"],
                "importance": spec["importance"],
            })
        else:
            missing.append({
                "key": spec["key"],
                "label": spec["label"],
                "importance": spec["importance"],
                "recommendation": spec["recommendation"],
            })

    section_score = _clamp((len(present) / len(_SECTION_SPECS)) * 100)
    return {
        "present_sections": present,
        "missing_sections": missing,
        "section_coverage_score": section_score,
    }


def analyze_readability(resume_text: str) -> dict[str, Any]:
    """Evaluate scannability, bullet usage, sentence length, and impact density."""
    lines = [ln.strip() for ln in resume_text.splitlines() if ln.strip()]
    words = re.findall(r"\b[\w+#.-]+\b", resume_text)
    word_count = len(words)

    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+|\n+", resume_text)
        if len(s.strip().split()) >= 3
    ]
    sentence_count = max(1, len(sentences))
    avg_words_per_sentence = round(word_count / sentence_count, 1)

    bullet_lines = [
        ln for ln in lines
        if re.match(r"^(?:[\u2022\-\*\u25cf\u25aa\u25e6>]|\d+[.)])\s+", ln)
    ]
    bullet_count = len(bullet_lines)

    long_blocks = [ln for ln in lines if len(ln.split()) > 55]
    long_paragraphs_count = len(long_blocks)

    lower = resume_text.lower()
    action_verbs = (
        "led", "designed", "developed", "architected", "deployed", "scaled",
        "optimized", "managed", "implemented", "built", "spearheaded",
        "engineered", "collaborated", "created", "achieved", "reduced",
        "increased", "delivered", "resolved", "automated", "launched",
    )
    action_hits = sum(1 for v in action_verbs if re.search(rf"\b{v}\b", lower))

    metric_matches = re.findall(
        r"\b\d+(?:\.\d+)?%|\b\d+\s*(?:k|m|million|users|clients|requests|transactions|ms|s)\b|\b\d+\+?\s*(?:years?|months?)\b",
        lower,
    )
    metrics_count = len(metric_matches)

    issues: list[dict[str, str]] = []
    score = 88.0

    if word_count < 140:
        score -= 22
        issues.append({
            "severity": "high",
            "title": "Resume content is too brief",
            "detail": f"Only {word_count} words detected. Most ATS engines expect 280–750 words for strong context.",
            "fix": "Expand project descriptions and work bullets with concrete technologies and outcomes.",
        })
    elif word_count > 1350:
        score -= 12
        issues.append({
            "severity": "medium",
            "title": "Resume is overly verbose",
            "detail": f"{word_count} words detected. Recruiters and legacy ATS parsers favor concise 1–2 page resumes.",
            "fix": "Trim older or redundant bullets so each role highlights 3–5 high-impact achievements.",
        })

    if avg_words_per_sentence > 26:
        score -= 12
        issues.append({
            "severity": "medium",
            "title": "Long sentence / line length reduces scannability",
            "detail": f"Average segment length is {avg_words_per_sentence} words (target: 12–22 words).",
            "fix": "Split multi-clause statements into crisp single-idea bullet points.",
        })

    if long_paragraphs_count > 0:
        score -= min(18, long_paragraphs_count * 7)
        issues.append({
            "severity": "high",
            "title": f"{long_paragraphs_count} dense paragraph block(s) detected",
            "detail": "Paragraphs exceeding 55 words are harder for recruiters and ATS NLP extractors to scan quickly.",
            "fix": "Convert dense narrative paragraphs into concise bullet points starting with action verbs.",
        })

    if bullet_count < 3 and word_count > 100:
        score -= 12
        issues.append({
            "severity": "medium",
            "title": "Low bullet-point structure",
            "detail": f"Only {bullet_count} bulleted line(s) detected.",
            "fix": "Use standard '-' or '•' bullet points for experience and project achievements.",
        })

    if action_hits < 3:
        score -= 10
        issues.append({
            "severity": "medium",
            "title": "Limited action-verb variety",
            "detail": f"Detected {action_hits} strong action verb(s).",
            "fix": "Start bullets with strong verbs like 'Architected', 'Optimized', 'Automated', or 'Delivered'.",
        })

    if metrics_count < 2:
        score -= 10
        issues.append({
            "severity": "medium",
            "title": "Few quantified achievements",
            "detail": f"Detected {metrics_count} measurable metric(s) (%, scale, latency, users).",
            "fix": "Add numbers (e.g., 'reduced API latency by 35%' or 'served 10k+ daily users').",
        })

    readability_score = _clamp(score, 25, 98)
    if readability_score >= 82:
        grade = "Crisp & Scannable"
    elif readability_score >= 66:
        grade = "Good Readability"
    elif readability_score >= 50:
        grade = "Moderate Density"
    else:
        grade = "Needs Restructuring"

    return {
        "readability_score": readability_score,
        "readability_grade": grade,
        "word_count": word_count,
        "sentence_count": sentence_count,
        "avg_words_per_sentence": avg_words_per_sentence,
        "bullet_count": bullet_count,
        "action_verbs_count": action_hits,
        "metrics_count": metrics_count,
        "long_paragraphs_count": long_paragraphs_count,
        "issues": issues,
    }


def analyze_formatting(resume_text: str, page_count: int | None = None) -> dict[str, Any]:
    """Audit ATS parsing safety and formatting anomalies."""
    issues: list[dict[str, str]] = []
    score = 94.0

    # 1. Garbled characters / broken font encodings
    garbled_count = resume_text.count("\ufffd") + len(re.findall(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", resume_text))
    if garbled_count > 0:
        score -= min(28, 12 + garbled_count * 2)
        issues.append({
            "id": "garbled-glyphs",
            "severity": "high",
            "category": "Encoding",
            "title": "Unreadable / garbled font glyphs detected",
            "detail": f"Found {garbled_count} unreadable character(s) from PDF font extraction.",
            "fix": "Export your PDF using standard fonts (Calibri, Arial, Inter, Roboto) from Word or Google Docs.",
        })

    # 2. Decorative emojis / icon fonts that break legacy ATS parsers
    decorative_icons = re.findall(r"[\u2600-\u27bf\U0001f300-\U0001faff]", resume_text)
    if len(decorative_icons) > 2:
        score -= 10
        issues.append({
            "id": "decorative-icons",
            "severity": "medium",
            "category": "Symbols",
            "title": "Decorative icons or emojis in text",
            "detail": f"Detected {len(decorative_icons)} decorative symbols/emojis that legacy ATS parsers (Taleo/Workday) may misread.",
            "fix": "Replace icon glyphs with plain text labels like 'Email:', 'Phone:', and 'GitHub:'.",
        })

    # 3. Multi-column / table layout signals (frequent pipe separators or wide internal gaps)
    lines = [ln for ln in resume_text.splitlines() if ln.strip()]
    pipe_heavy_lines = sum(1 for ln in lines if ln.count("|") >= 3)
    short_fragment_ratio = (
        sum(1 for ln in lines if len(ln.split()) <= 2) / max(1, len(lines))
    )
    if pipe_heavy_lines >= 3 or (len(lines) >= 15 and short_fragment_ratio > 0.45):
        score -= 16
        issues.append({
            "id": "multicolumn-artifacts",
            "severity": "high",
            "category": "Layout",
            "title": "Multi-column or table layout risk",
            "detail": "Extracted text shows fragmented short lines or table-style separators that can scramble reading order in older ATS systems.",
            "fix": "Use a clean single-column layout without sidebars, text boxes, or nested tables.",
        })

    # 4. Missing machine-readable contact details
    has_email = bool(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", resume_text))
    has_phone = bool(re.search(r"\b(?:\+?\d{1,3}[\-\s]?)?\d{9,12}\b", resume_text))
    if not has_email or not has_phone:
        score -= 12 if not has_email else 7
        missing_parts = [p for p, ok in (("email", has_email), ("phone number", has_phone)) if not ok]
        issues.append({
            "id": "contact-parse",
            "severity": "high" if not has_email else "medium",
            "category": "Header",
            "title": f"Missing extractable {' and '.join(missing_parts)}",
            "detail": "ATS contact extractors could not find standard contact details in the body text.",
            "fix": "Place email and phone in plain text inside the main document body rather than a graphic header.",
        })

    # 5. Page count & length calibration
    if page_count is not None and page_count > 3:
        score -= 12
        issues.append({
            "id": "page-length",
            "severity": "medium",
            "category": "Length",
            "title": f"Resume spans {page_count} pages",
            "detail": "Resumes longer than 2–3 pages often get truncated or lower-ranked in recruiter workflows.",
            "fix": "Condense experience and projects to fit cleanly within 1–2 pages.",
        })

    # 6. Check for clear uppercase/standard headings
    heading_matches = re.findall(
        r"(?im)^(?:summary|objective|experience|work\s+experience|education|skills|technical\s+skills|projects|certifications)\b",
        resume_text,
    )
    if len(heading_matches) < 2:
        score -= 10
        issues.append({
            "id": "heading-clarity",
            "severity": "medium",
            "category": "Structure",
            "title": "Weak standalone section headings",
            "detail": "Standard standalone section titles (e.g., EXPERIENCE, SKILLS, EDUCATION) were rarely detected on their own lines.",
            "fix": "Use standard, plain-text section headings on separate lines so ATS parsers segment sections cleanly.",
        })

    # 7. Excessive URL clutter
    urls = re.findall(r"https?://\S+", resume_text)
    if len(urls) > 8:
        score -= 5
        issues.append({
            "id": "url-clutter",
            "severity": "low",
            "category": "Links",
            "title": "High number of raw URLs",
            "detail": f"Found {len(urls)} raw URLs in the extracted text.",
            "fix": "Keep only essential profile links (LinkedIn, GitHub, Portfolio) to reduce parser noise.",
        })

    formatting_score = _clamp(score, 30, 99)
    return {
        "formatting_score": formatting_score,
        "page_count": page_count,
        "issues_count": len(issues),
        "issues": issues,
    }


def _extract_jd_keywords(jd_text: str, domain: str) -> list[str]:
    """Combine canonical domain skills with high-signal JD keywords."""
    skills_data = extract_comprehensive_skills(jd_text, domain=domain)
    keywords: list[str] = list(skills_data.get("all_skills") or [])
    seen_keys = {_skill_normalized_key(k) for k in keywords}

    # Add high-signal technical/domain tokens from JD not already captured
    tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9+#./-]{1,24}\b", jd_text)
    freq: Counter[str] = Counter()
    display_map: dict[str, str] = {}
    for tok in tokens:
        clean = tok.strip(".,;:/-")
        low = clean.lower()
        if len(low) < 3 or low in _STOPWORDS or low.isdigit():
            continue
        freq[low] += 1
        if low not in display_map:
            display_map[low] = clean

    for low, _ in freq.most_common(18):
        key = _skill_normalized_key(low)
        if key not in seen_keys and (
            any(ch.isupper() for ch in display_map[low])
            or any(ch in low for ch in ("+", "#", ".", "/"))
            or freq[low] >= 2
        ):
            seen_keys.add(key)
            keywords.append(display_map[low])
        if len(keywords) >= 18:
            break

    return keywords


def _simulate_ats_engines(
    keyword_score: int,
    section_score: int,
    readability_score: int,
    formatting_score: int,
    job_compat_score: int,
) -> list[dict[str, Any]]:
    """Simulate scores across 4 major real-world ATS architectures."""
    specs = [
        (
            "Workday ATS",
            0.35 * keyword_score + 0.25 * section_score + 0.25 * formatting_score + 0.15 * readability_score,
            "Prioritizes clean section segmentation, exact keyword matches, and single-column formatting.",
        ),
        (
            "Greenhouse ATS",
            0.32 * job_compat_score + 0.28 * keyword_score + 0.22 * readability_score + 0.18 * section_score,
            "Balances holistic role alignment, readable impact bullets, and skill breadth.",
        ),
        (
            "Lever ATS",
            0.38 * keyword_score + 0.30 * job_compat_score + 0.18 * readability_score + 0.14 * formatting_score,
            "Weights keyword density, related technical terminology, and context overlap.",
        ),
        (
            "Taleo Legacy ATS",
            0.30 * formatting_score + 0.30 * section_score + 0.30 * keyword_score + 0.10 * readability_score,
            "Strictly penalizes missing standard headings, table layouts, or encoding anomalies.",
        ),
    ]

    results: list[dict[str, Any]] = []
    for name, raw_score, note in specs:
        score = _clamp(raw_score, 20, 98)
        status = "Pass" if score >= 75 else "Borderline" if score >= 58 else "At Risk"
        results.append({
            "engine": name,
            "score": score,
            "status": status,
            "note": note,
        })
    return results


def simulate_multi_ats(
    resume_text: str,
    job_descriptions: list[dict[str, Any]],
    page_count: int | None = None,
) -> dict[str, Any]:
    """
    Evaluate a resume against 1..MAX_SIMULATION_JOBS job descriptions and return
    per-job ATS simulation results, missing sections, readability, formatting audit,
    and aggregated dashboard analytics.
    """
    cleaned_resume = (resume_text or "").strip()
    if len(cleaned_resume) < 30:
        raise ValueError("Resume text is too short to run Multi-ATS simulation (minimum 30 characters).")

    valid_jds = [
        jd for jd in (job_descriptions or [])
        if str(jd.get("description") or "").strip()
    ][:MAX_SIMULATION_JOBS]
    if not valid_jds:
        raise ValueError("Please provide at least one non-empty job description.")

    domain = detect_domain(cleaned_resume)
    resume_skills_data = extract_comprehensive_skills(cleaned_resume, domain=domain)
    resume_skills = resume_skills_data["all_skills"]
    resume_keys = {_skill_normalized_key(s) for s in resume_skills}
    resume_lower = cleaned_resume.lower()
    exp_details = extract_experience_details(cleaned_resume)

    sections_audit = analyze_sections(cleaned_resume)
    readability_audit = analyze_readability(cleaned_resume)
    formatting_audit = analyze_formatting(cleaned_resume, page_count=page_count)

    # Pre-compute base ATS evaluation without JD once
    base_eval = evaluate_ats_score(cleaned_resume, domain=domain, job_description=None)

    job_results: list[dict[str, Any]] = []
    skill_demand_counter: Counter[str] = Counter()
    skill_matched_counter: Counter[str] = Counter()
    missing_keyword_counter: Counter[str] = Counter()

    for idx, jd in enumerate(valid_jds):
        jd_id = str(jd.get("id") or f"jd-{idx + 1}")
        jd_title = str(jd.get("title") or f"Target Role #{idx + 1}").strip()
        jd_company = str(jd.get("company") or "Target Company").strip()
        jd_text = str(jd.get("description") or "").strip()

        jd_domain = detect_domain(jd_text) if len(jd_text) > 40 else domain
        ats_eval = evaluate_ats_score(cleaned_resume, domain=jd_domain, job_description=jd_text)
        jd_keywords = _extract_jd_keywords(jd_text, domain=jd_domain)

        matched_keywords: list[str] = []
        related_keywords: list[str] = []
        missing_keywords: list[str] = []

        for kw in jd_keywords:
            kw_key = _skill_normalized_key(kw)
            kw_low = kw.lower()
            skill_demand_counter[kw] += 1

            is_exact = (
                kw_key in resume_keys
                or bool(re.search(rf"(?<![a-z0-9]){re.escape(kw_low)}(?![a-z0-9])", resume_lower))
            )
            if is_exact:
                matched_keywords.append(kw)
                skill_matched_counter[kw] += 1
            else:
                is_related = any(
                    kw_low in grp and any(rs.lower() in grp for rs in resume_skills)
                    for grp in _RELATED_SKILL_GROUPS
                )
                if is_related:
                    related_keywords.append(kw)
                else:
                    missing_keywords.append(kw)
                    missing_keyword_counter[kw] += 1

        total_kw = max(1, len(jd_keywords))
        kw_ratio = (len(matched_keywords) + 0.5 * len(related_keywords)) / total_kw
        keyword_match_score = _clamp(22 + kw_ratio * 76, 20, 98)

        job_compat = int(ats_eval.get("job_compatibility_score") or keyword_match_score)
        section_score = sections_audit["section_coverage_score"]
        readability_score = readability_audit["readability_score"]
        formatting_score = formatting_audit["formatting_score"]

        # Weighted Multi-ATS simulation score for this specific JD
        overall_job_score = _clamp(
            0.38 * keyword_match_score
            + 0.22 * job_compat
            + 0.16 * section_score
            + 0.12 * readability_score
            + 0.12 * formatting_score,
            20,
            98,
        )

        ats_engines = _simulate_ats_engines(
            keyword_score=keyword_match_score,
            section_score=section_score,
            readability_score=readability_score,
            formatting_score=formatting_score,
            job_compat_score=job_compat,
        )

        if overall_job_score >= 78:
            verdict = "Strong Match"
        elif overall_job_score >= 62:
            verdict = "Moderate Fit"
        elif overall_job_score >= 48:
            verdict = "Needs Tuning"
        else:
            verdict = "Low Fit"

        # Tailored top fixes for this JD
        top_fixes: list[str] = []
        if missing_keywords:
            top_fixes.append(
                f"Incorporate missing high-impact keywords: {', '.join(missing_keywords[:5])}."
            )
        if sections_audit["missing_sections"]:
            top_fixes.append(
                f"Add missing standard section(s): {', '.join(s['label'] for s in sections_audit['missing_sections'][:3])}."
            )
        if formatting_audit["issues"]:
            top_fixes.append(formatting_audit["issues"][0]["fix"])
        if readability_audit["issues"]:
            top_fixes.append(readability_audit["issues"][0]["fix"])

        job_results.append({
            "id": jd_id,
            "title": jd_title,
            "company": jd_company,
            "detected_domain": jd_domain,
            "overall_ats_score": overall_job_score,
            "keyword_match_score": keyword_match_score,
            "section_coverage_score": section_score,
            "readability_score": readability_score,
            "formatting_score": formatting_score,
            "job_fit_score": job_compat,
            "verdict": verdict,
            "matched_keywords": matched_keywords,
            "related_keywords": related_keywords,
            "missing_keywords": missing_keywords,
            "total_keywords_checked": len(jd_keywords),
            "ats_engines": ats_engines,
            "top_fixes": top_fixes[:4],
            "experience_note": (
                ats_eval.get("job_specific_analysis", {}).get("experience_requirement")
                or "Not specified"
            ),
            "candidate_experience": f"{exp_details.get('total_years', 0)} yrs evidenced",
        })

    n_jobs = len(job_results)
    avg_overall = _clamp(sum(j["overall_ats_score"] for j in job_results) / n_jobs)
    avg_kw = _clamp(sum(j["keyword_match_score"] for j in job_results) / n_jobs)
    avg_fit = _clamp(sum(j["job_fit_score"] for j in job_results) / n_jobs)
    best_job = max(job_results, key=lambda j: j["overall_ats_score"])
    lowest_job = min(job_results, key=lambda j: j["overall_ats_score"])

    score_trends = [
        {
            "label": j["title"][:16] + ("…" if len(j["title"]) > 16 else ""),
            "full_title": j["title"],
            "overall_score": j["overall_ats_score"],
            "keyword_score": j["keyword_match_score"],
            "job_fit_score": j["job_fit_score"],
        }
        for j in job_results
    ]

    top_required_skills = [
        {
            "skill": skill,
            "demand_count": count,
            "matched_count": skill_matched_counter.get(skill, 0),
            "coverage_pct": _clamp((skill_matched_counter.get(skill, 0) / max(1, count)) * 100),
        }
        for skill, count in skill_demand_counter.most_common(6)
    ]

    missing_keywords_chart = [
        {
            "keyword": kw,
            "missing_in_jobs": count,
            "impact_pct": _clamp((count / n_jobs) * 100),
        }
        for kw, count in missing_keyword_counter.most_common(5)
    ]

    # Build diagnostic feed for the right-hand sidebar
    recent_diagnostics: list[dict[str, str]] = []
    for sec in sections_audit["missing_sections"]:
        recent_diagnostics.append({
            "type": "section",
            "severity": "high" if sec["importance"] == "Critical" else "medium",
            "title": f"Missing section: {sec['label']}",
            "subtitle": sec["recommendation"],
        })
    for issue in formatting_audit["issues"]:
        recent_diagnostics.append({
            "type": "formatting",
            "severity": issue["severity"],
            "title": issue["title"],
            "subtitle": issue["fix"],
        })
    for issue in readability_audit["issues"]:
        recent_diagnostics.append({
            "type": "readability",
            "severity": issue["severity"],
            "title": issue["title"],
            "subtitle": issue["fix"],
        })
    if not recent_diagnostics:
        recent_diagnostics.append({
            "type": "success",
            "severity": "low",
            "title": "Clean ATS structure & formatting",
            "subtitle": "All core sections, readability, and formatting checks passed.",
        })

    return {
        "resume_domain": domain,
        "base_ats_score": int(base_eval["overall_ats_score"]),
        "resume_skills": resume_skills,
        "summary": {
            "overall_score": avg_overall,
            "best_score": best_job["overall_ats_score"],
            "best_job_title": best_job["title"],
            "lowest_score": lowest_job["overall_ats_score"],
            "lowest_job_title": lowest_job["title"],
            "avg_keyword_match": avg_kw,
            "section_coverage_score": sections_audit["section_coverage_score"],
            "readability_score": readability_audit["readability_score"],
            "formatting_score": formatting_audit["formatting_score"],
            "avg_job_fit": avg_fit,
            "total_jobs_simulated": n_jobs,
            "missing_sections_count": len(sections_audit["missing_sections"]),
            "formatting_issues_count": formatting_audit["issues_count"],
            "readability_issues_count": len(readability_audit["issues"]),
        },
        "sections_analysis": sections_audit,
        "readability": readability_audit,
        "formatting": formatting_audit,
        "job_results": job_results,
        "charts": {
            "score_trends": score_trends,
            "top_required_skills": top_required_skills,
            "missing_keywords": missing_keywords_chart,
        },
        "recent_diagnostics": recent_diagnostics[:8],
    }
