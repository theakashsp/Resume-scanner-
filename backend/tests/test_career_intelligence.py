from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture
def client():
    return TestClient(app)


SAMPLE_RESUME = (
    "Ananya Nair\n"
    "Email: ananya.nair@example.com | Phone: 9876543210 | Bengaluru, India\n\n"
    "PROFESSIONAL SUMMARY\n"
    "Software Engineer with 2 years of experience building Python FastAPI services and React UIs.\n\n"
    "SKILLS\n"
    "Python, FastAPI, React, JavaScript, SQL, PostgreSQL, Docker, Git, REST APIs\n\n"
    "EXPERIENCE\n"
    "Backend Engineer | PayGrid (2023 - Present)\n"
    "- Built FastAPI endpoints handling 30k daily requests with 99.9% uptime.\n"
    "- Optimized PostgreSQL queries reducing latency by 28%.\n\n"
    "EDUCATION\n"
    "B.Tech in Computer Science | PES University (2019 - 2023)\n\n"
    "PROJECTS\n"
    "API Gateway: Built rate-limited REST gateway with Docker and Redis.\n"
)


def test_career_intelligence_analyze_returns_all_8_modules(client: TestClient):
    res = client.post(
        "/api/career-intelligence/analyze",
        data={"resume_text": SAMPLE_RESUME},
    )
    assert res.status_code == 200
    payload = res.json()
    ci = payload["career_intelligence"]

    # 1. Skill Gap Impact Predictor
    assert len(ci["skill_gap_impact"]["items"]) > 0
    assert ci["skill_gap_impact"]["max_projected_score"] >= payload["ats_score"]

    # 2. Career Path Simulator (Backend vs Full Stack vs AI vs Cloud)
    path_names = {p["path_name"] for p in ci["career_path_simulator"]["paths"]}
    assert "Backend Engineering" in path_names
    assert "Full Stack Development" in path_names
    assert "AI & Machine Learning" in path_names

    # 3. Project Improvement Advisor
    assert len(ci["project_advisor"]) > 0
    assert len(ci["project_advisor"][0]["deliverables"]) >= 2

    # 4. Application Readiness Score
    assert 0 <= ci["application_readiness"]["readiness_score"] <= 100
    assert ci["application_readiness"]["status"] in ("Ready to Apply", "Almost Ready", "Prep Recommended")
    assert len(ci["application_readiness"]["checklist"]) == 5

    # 5. Interview Probability Insights (explicit non-guarantee disclaimer)
    assert 0 <= ci["interview_insights"]["competitiveness_score"] <= 100
    assert "not a guaranteed" in ci["interview_insights"]["disclaimer"].lower()

    # 6. Hiring Trend Forecast
    assert len(ci["hiring_trend_forecast"]["emerging_skills"]) > 0

    # 7. Explainable AI Recommendations
    assert len(ci["explainable_recommendations"]) > 0
    assert len(ci["explainable_recommendations"][0]["why_recommended"]) >= 2


def test_resume_version_manager_crud(client: TestClient, tmp_path, monkeypatch):
    import career_intelligence
    monkeypatch.setattr(career_intelligence, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(career_intelligence, "_VERSIONS_FILE", tmp_path / "versions.json")

    create_res = client.post(
        "/api/resume-versions",
        json={
            "version_name": "Backend Python v1",
            "target_role": "Backend Developer",
            "domain": "Information Technology",
            "ats_score": 84,
            "readiness_score": 86,
            "matched_skills": ["Python", "FastAPI", "PostgreSQL"],
            "missing_skills": ["Kubernetes"],
            "notes": "Tailored for fintech API roles",
        },
    )
    assert create_res.status_code == 200
    created = create_res.json()["version"]
    vid = created["id"]
    assert created["version_name"] == "Backend Python v1"

    list_res = client.get("/api/resume-versions")
    assert list_res.status_code == 200
    assert any(v["id"] == vid for v in list_res.json()["versions"])

    del_res = client.delete(f"/api/resume-versions/{vid}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    list_after = client.get("/api/resume-versions")
    assert all(v["id"] != vid for v in list_after.json()["versions"])
