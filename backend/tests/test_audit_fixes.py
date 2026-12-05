"""Regression & integration verification tests for P0-P2 codebase audit fixes."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import auth_store
import career_intelligence
import firebase_service
import main


def _minimal_pdf_bytes() -> bytes:
    """Create a tiny valid multi-line PDF using fpdf2 for upload tests."""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    lines = [
        "Rohan Kulkarni",
        "Email: rohan.kulkarni@example.com | Phone: +91 9876543210",
        "SUMMARY: Backend Software Engineer with 3 years experience in Python FastAPI Docker SQL.",
        "SKILLS: Python, FastAPI, PostgreSQL, Docker, Redis, React, Git, AWS",
        "PROJECTS: LedgerAPI - Built high throughput REST service using FastAPI and PostgreSQL.",
        "EDUCATION: B.Tech Computer Science, 2021",
    ]
    for line in lines:
        pdf.cell(0, 10, text=line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


@pytest.fixture
def clean_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(auth_store, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(auth_store, "_USERS_FILE", tmp_path / "users_data.json")
    monkeypatch.setattr(auth_store, "_sessions", {})
    monkeypatch.setattr(main, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(main, "_APPLICATIONS_FILE", tmp_path / "applications_data.json")
    monkeypatch.setattr(career_intelligence, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(career_intelligence, "_VERSIONS_FILE", tmp_path / "resume_versions.json")
    monkeypatch.setattr(firebase_service, "is_firebase_configured", lambda: False)
    return tmp_path


def test_auth_sessions_survive_worker_cache_clear(clean_env):
    """Fallback JSON sessions must persist on disk across process/worker restarts."""
    auth_store.register_user("Worker Test", "worker@example.com", "Pass1234!")
    login_res = auth_store.login_user("worker@example.com", "Pass1234!")
    token = login_res["token"]

    # Simulate another Gunicorn worker or server restart by clearing RAM cache
    auth_store._sessions.clear()

    loaded = auth_store.get_user_by_token(token)
    assert loaded is not None
    assert loaded["email"] == "worker@example.com"

    # Logout clears both RAM and disk
    auth_store.logout(token)
    auth_store._sessions.clear()
    assert auth_store.get_user_by_token(token) is None


def test_api_health_alias_and_smtp_honest_apply_response(clean_env):
    client = TestClient(main.app)

    h1 = client.get("/health")
    h2 = client.get("/api/health")
    assert h1.status_code == 200
    assert h2.status_code == 200
    assert h1.json()["status"] == "ok"
    assert h2.json()["status"] == "ok"

    apply_res = client.post(
        "/api/jobs/apply",
        json={
            "candidate_name": "Test User",
            "candidate_email": "test.apply@example.com",
            "job_title": "Backend Engineer",
            "company_name": "Nimbus Corp",
        },
    )
    assert apply_res.status_code == 200
    body = apply_res.json()
    assert body["email_sent"] is False
    assert body["email_delivery"] == "dispatched"


def test_ownership_enforcement_on_applications_and_resume_versions(clean_env):
    client = TestClient(main.app)

    # Register & login User A and User B
    for email in ("alice@example.com", "bob@example.com"):
        client.post("/api/auth/register", json={"name": email.split("@")[0], "email": email, "password": "Password123!"})
    tok_a = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Password123!"}).json()["token"]
    tok_b = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "Password123!"}).json()["token"]

    headers_a = {"Authorization": f"Bearer {tok_a}"}
    headers_b = {"Authorization": f"Bearer {tok_b}"}

    # Invalid bearer token must be rejected with 401
    assert client.get("/api/jobs/applications", headers={"Authorization": "Bearer bad-token"}).status_code == 401
    assert client.get("/api/resume-versions", headers={"Authorization": "Bearer bad-token"}).status_code == 401

    # Alice applies for a job
    applied = client.post(
        "/api/jobs/apply",
        headers=headers_a,
        json={
            "candidate_name": "Alice",
            "candidate_email": "spoof@example.com",  # overridden by Bearer identity
            "job_title": "Python Developer",
            "company_name": "Acme Tech",
        },
    ).json()
    app_id = applied["application_id"]

    # Bob trying to query Alice's ?email= with Bob's token still only gets Bob's empty list
    bob_apps = client.get("/api/jobs/applications?email=alice@example.com", headers=headers_b).json()
    assert bob_apps["count"] == 0

    # Bob trying to reply/modify Alice's application receives 403
    reply_attempt = client.post(
        f"/api/jobs/applications/{app_id}/reply",
        headers=headers_b,
        json={"reply_message": "Unauthorized update", "new_status": "rejected"},
    )
    assert reply_attempt.status_code == 403

    # Alice saves a resume version -> Bob cannot delete it (403)
    rv = client.post(
        "/api/resume-versions",
        headers=headers_a,
        json={"version_name": "Alice Backend", "target_role": "Backend Developer", "ats_score": 85},
    ).json()["version"]
    assert client.delete(f"/api/resume-versions/{rv['id']}", headers=headers_b).status_code == 403
    assert client.delete(f"/api/resume-versions/{rv['id']}", headers=headers_a).status_code == 200


def test_firebase_cloud_storage_upload_and_signed_download_url(clean_env, monkeypatch):
    """When Firebase Storage is enabled, /analyze uploads the PDF and exposes signed URL to owner only."""
    uploaded_objects: dict[str, bytes] = {}
    monkeypatch.setattr(firebase_service, "is_storage_enabled", lambda: True)
    monkeypatch.setattr(
        firebase_service,
        "upload_resume_or_report",
        lambda data, key, content_type="application/pdf", metadata=None: uploaded_objects.__setitem__(key, data) or key,
    )
    monkeypatch.setattr(
        firebase_service,
        "generate_presigned_download_url",
        lambda key, expiration_sec=900: f"https://storage.googleapis.com/signed/{key}?exp={expiration_sec}",
    )

    client = TestClient(main.app)
    client.post("/api/auth/register", json={"name": "Owner", "email": "owner@example.com", "password": "Password123!"})
    client.post("/api/auth/register", json={"name": "Other", "email": "other@example.com", "password": "Password123!"})
    tok_owner = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "Password123!"}).json()["token"]
    tok_other = client.post("/api/auth/login", json={"email": "other@example.com", "password": "Password123!"}).json()["token"]

    pdf_bytes = _minimal_pdf_bytes()
    res = client.post(
        "/analyze",
        headers={"Authorization": f"Bearer {tok_owner}"},
        files={"file": ("rohan_resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    obj_key = body.get("storage_object_key")
    assert obj_key and obj_key in uploaded_objects

    rid = body["resume_id"]
    dl_owner = client.get(f"/api/resumes/{rid}/download-url", headers={"Authorization": f"Bearer {tok_owner}"})
    assert dl_owner.status_code == 200
    assert obj_key in dl_owner.json()["download_url"]

    # Another user cannot fetch owner's resume download URL
    dl_other = client.get(f"/api/resumes/{rid}/download-url", headers={"Authorization": f"Bearer {tok_other}"})
    assert dl_other.status_code == 404
