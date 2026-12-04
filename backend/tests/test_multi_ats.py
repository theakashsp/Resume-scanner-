from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient

from main import app
from multi_ats import (
    analyze_formatting,
    analyze_readability,
    analyze_sections,
    simulate_multi_ats,
)


@pytest.fixture
def client():
    return TestClient(app)


SAMPLE_RESUME = (
    "Rohan Verma\n"
    "Email: rohan.verma@example.com | Phone: 9876543210 | Bengaluru\n\n"
    "PROFESSIONAL SUMMARY\n"
    "Backend Engineer with 3 years of experience building scalable Python APIs and cloud services.\n\n"
    "SKILLS\n"
    "Python, FastAPI, PostgreSQL, Docker, AWS, Git, REST APIs, Redis\n\n"
    "EXPERIENCE\n"
    "Software Engineer | FinStack (2022 - Present)\n"
    "- Architected FastAPI microservices handling 50k daily requests and reduced latency by 35%.\n"
    "- Automated Docker deployments on AWS ECS, cutting release time by 40%.\n"
    "- Optimized PostgreSQL queries and Redis caching across 12 production endpoints.\n\n"
    "EDUCATION\n"
    "B.Tech in Computer Science | NIT Surathkal (2018 - 2022)\n\n"
    "PROJECTS\n"
    "Distributed Rate Limiter: Built Redis-backed sliding window limiter in Python.\n"
)


def test_section_readability_and_formatting_audits():
    sections = analyze_sections(SAMPLE_RESUME)
    assert sections["section_coverage_score"] == 100
    assert sections["missing_sections"] == []

    readability = analyze_readability(SAMPLE_RESUME)
    assert 60 <= readability["readability_score"] <= 98
    assert readability["bullet_count"] >= 3
    assert readability["metrics_count"] >= 2

    formatting = analyze_formatting(SAMPLE_RESUME, page_count=1)
    assert formatting["formatting_score"] >= 80


def test_detects_missing_sections_and_formatting_issues():
    poor_resume = (
        "Developer working on python code | java | sql | aws\n"
        "Line | Col2 | Col3 | Col4\n"
        "Item | Val1 | Val2 | Val3\n"
        "Row | Data1 | Data2 | Data3\n"
        "A very long narrative paragraph without any breaks or bullets " * 8
        + "\ufffd\ufffd"
    )
    sections = analyze_sections(poor_resume)
    missing_keys = {s["key"] for s in sections["missing_sections"]}
    assert "contact_info" in missing_keys
    assert "education" in missing_keys
    assert sections["section_coverage_score"] < 60

    formatting = analyze_formatting(poor_resume, page_count=5)
    issue_ids = {i["id"] for i in formatting["issues"]}
    assert "garbled-glyphs" in issue_ids
    assert "multicolumn-artifacts" in issue_ids
    assert "contact-parse" in issue_ids
    assert "page-length" in issue_ids
    assert formatting["formatting_score"] < 60


def test_simulate_multi_ats_scores_differ_by_job_description():
    jds = [
        {
            "id": "backend",
            "title": "Backend Python Engineer",
            "company": "Razorpay",
            "description": "Seeking Backend Engineer with Python, FastAPI, PostgreSQL, Docker, AWS, and Redis.",
        },
        {
            "id": "frontend",
            "title": "Senior React Frontend Engineer",
            "company": "Flipkart",
            "description": "Looking for React, TypeScript, Next.js, GraphQL, Tailwind CSS, and Jest testing expertise.",
        },
    ]

    result = simulate_multi_ats(SAMPLE_RESUME, jds, page_count=1)
    assert result["summary"]["total_jobs_simulated"] == 2
    assert len(result["job_results"]) == 2

    backend_res = result["job_results"][0]
    frontend_res = result["job_results"][1]

    assert backend_res["overall_ats_score"] > frontend_res["overall_ats_score"]
    assert backend_res["keyword_match_score"] > frontend_res["keyword_match_score"]
    assert len(backend_res["ats_engines"]) == 4
    assert len(frontend_res["missing_keywords"]) > 0
    assert len(result["charts"]["score_trends"]) == 2
    assert len(result["charts"]["top_required_skills"]) > 0


def test_multi_ats_endpoint_accepts_resume_text_and_multiple_jds(client: TestClient):
    jds = [
        {
            "id": "1",
            "title": "Python FastAPI Developer",
            "company": "Zoho",
            "description": "Python, FastAPI, PostgreSQL, Docker, REST APIs, Git.",
        },
        {
            "id": "2",
            "title": "Kubernetes SRE",
            "company": "Atlassian",
            "description": "Kubernetes, Terraform, Prometheus, Grafana, Go, AWS.",
        },
    ]
    response = client.post(
        "/api/multi-ats/simulate",
        data={
            "resume_text": SAMPLE_RESUME,
            "job_descriptions_json": json.dumps(jds),
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["total_jobs_simulated"] == 2
    assert payload["candidate_name"] == "Rohan Verma"
    assert payload["job_results"][0]["overall_ats_score"] > payload["job_results"][1]["overall_ats_score"]


def test_multi_ats_endpoint_rejects_empty_jds(client: TestClient):
    response = client.post(
        "/api/multi-ats/simulate",
        data={
            "resume_text": SAMPLE_RESUME,
            "job_descriptions_json": "[]",
        },
    )
    assert response.status_code == 400
