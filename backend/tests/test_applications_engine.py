"""Comprehensive tests for Company Application Confirmation, ATS Integrations, Webhooks, Notifications & PDF Reports."""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import auth_store
import firebase_service
import main
from applications_engine import ats_integrations, email_notifier


class FakeSnap:
    def __init__(self, doc_id: str, data: dict | None):
        self.id = doc_id
        self._data = dict(data) if data is not None else None
        self.exists = data is not None

    def to_dict(self):
        return dict(self._data) if self._data is not None else None


class FakeDocRef:
    def __init__(self, bucket: dict[str, dict], doc_id: str):
        self._bucket = bucket
        self._doc_id = doc_id

    def set(self, data: dict, merge: bool = False):
        self._bucket[self._doc_id] = dict(data)

    def get(self):
        return FakeSnap(self._doc_id, self._bucket.get(self._doc_id))


class FakeUserAppsCol:
    def __init__(self, bucket: dict[str, dict]):
        self._bucket = bucket

    def document(self, doc_id: str):
        return FakeDocRef(self._bucket, doc_id)

    def stream(self):
        return [FakeSnap(k, v) for k, v in self._bucket.items()]


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(auth_store, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(auth_store, "_USERS_FILE", tmp_path / "users_data.json")
    monkeypatch.setattr(auth_store, "_sessions", {})
    monkeypatch.setattr(main, "_DATA_DIR", tmp_path)

    user_apps: dict[str, dict[str, dict]] = {}
    audit_logs: dict[str, dict] = {}
    auth_users: dict[str, dict] = {}
    auth_tokens: dict[str, dict] = {}

    monkeypatch.setattr(firebase_service, "is_firebase_configured", lambda: True)
    monkeypatch.setattr(
        firebase_service,
        "get_user_applications_col",
        lambda uid: FakeUserAppsCol(user_apps.setdefault(uid, {})),
    )
    monkeypatch.setattr(firebase_service, "get_application_audit_logs_col", lambda: FakeUserAppsCol(audit_logs))
    monkeypatch.setattr(firebase_service, "get_users_col", lambda: FakeUserAppsCol(auth_users))
    monkeypatch.setattr(firebase_service, "get_sessions_col", lambda: FakeUserAppsCol(auth_tokens))

    return {"user_apps": user_apps, "audit_logs": audit_logs}


def _login(client: TestClient, email: str, name: str = "Candidate") -> dict[str, str]:
    client.post("/api/auth/register", json={"name": name, "email": email, "password": "Password123!"})
    res = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_authentication_and_provider_capabilities(app_env):
    client = TestClient(main.app)
    assert client.get("/api/applications").status_code == 401
    assert client.post("/api/applications/submit", json={"company": "Acme", "job_title": "SDE", "candidate_name": "A"}).status_code == 401

    caps = client.get("/api/applications/providers")
    assert caps.status_code == 200
    body = caps.json()
    assert len(body["job_search_providers"]) == 4
    assert {p["id"] for p in body["ats_submission_providers"]} == {"greenhouse", "lever"}


def test_external_portal_submission_never_fabricates_company_confirmation(app_env):
    client = TestClient(main.app)
    headers = _login(client, "riya@example.com", "Riya Sen")

    # 1. Open external portal link (not yet marked submitted)
    open_res = client.post(
        "/api/applications/submit",
        headers=headers,
        json={
            "company": "JobsForce India",
            "job_title": "Full Stack Developer",
            "apply_url": "https://jobsforce.in/jobs/123",
            "application_method": "external_portal",
            "candidate_name": "Riya Sen",
            "ats_score": 84,
            "resume_reference": "Riya_FullStack_2025.pdf",
            "candidate_marked_submitted": False,
        },
    )
    assert open_res.status_code == 200
    rec = open_res.json()["application"]
    assert rec["applicationStatus"] == "Pending External Completion"
    assert rec["confirmationStatus"] == "Pending External Confirmation"
    assert rec["providerApplicationId"] is None
    assert rec["confirmationTimestamp"] is None
    assert rec["emailNotificationStatus"] == "not_configured"

    # 2. Duplicate prevention rejects second apply for same role
    dup = client.post(
        "/api/applications/submit",
        headers=headers,
        json={
            "company": "JobsForce India",
            "job_title": "Full Stack Developer",
            "application_method": "external_portal",
            "candidate_name": "Riya Sen",
        },
    )
    assert dup.status_code == 409

    # 3. Candidate marks as submitted -> Confirmation must state "Confirmation unavailable"
    marked = client.post(
        f"/api/applications/{rec['id']}/mark-submitted",
        headers=headers,
        json={"notes": "Uploaded resume on official company form"},
    )
    assert marked.status_code == 200
    m_rec = marked.json()["application"]
    assert m_rec["applicationStatus"] == "Submitted"
    assert m_rec["confirmationStatus"] == "Confirmation unavailable"
    assert m_rec["providerApplicationId"] is None
    assert m_rec["companyAcknowledgement"] is None

    # 4. Cross-user isolation & PDF export verification
    other_headers = _login(client, "attacker@example.com", "Attacker")
    assert client.get(f"/api/applications/{rec['id']}", headers=other_headers).status_code == 403
    assert client.post(f"/api/applications/{rec['id']}/mark-submitted", headers=other_headers, json={}).status_code == 403

    pdf_res = client.get(f"/api/applications/{rec['id']}/report/pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"


def test_greenhouse_authorized_submission_webhook_and_resend_email(app_env, monkeypatch):
    client = TestClient(main.app)
    headers = _login(client, "aarav@example.com", "Aarav Mehta")

    monkeypatch.setenv("GREENHOUSE_API_KEY", "gh_live_test_key_123")
    monkeypatch.setenv("GREENHOUSE_WEBHOOK_SECRET", "gh_webhook_secret_xyz")
    monkeypatch.setenv("RESEND_API_KEY", "re_live_test_key_123")

    def fake_post(url, **kwargs):
        if "boards-api.greenhouse.io" in url:
            return SimpleNamespace(
                status_code=201,
                content=b'{"id": 987654321, "status": "Application received"}',
                json=lambda: {"id": 987654321, "status": "Application received"},
            )
        if "api.resend.com" in url:
            return SimpleNamespace(
                status_code=200,
                content=b'{"id": "email_abc_123"}',
                json=lambda: {"id": "email_abc_123"},
            )
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(ats_integrations.requests, "post", fake_post)
    monkeypatch.setattr(email_notifier.requests, "post", fake_post)

    sub = client.post(
        "/api/applications/submit",
        headers=headers,
        json={
            "company": "Stripe",
            "job_title": "Backend Engineer",
            "application_method": "greenhouse_api",
            "greenhouse_board_token": "stripe",
            "greenhouse_job_id": "551234",
            "candidate_name": "Aarav Mehta",
            "ats_score": 91,
            "resume_reference": "Aarav_Backend_v2.pdf",
        },
    )
    assert sub.status_code == 200
    rec = sub.json()["application"]
    assert rec["confirmationStatus"] == "Company Confirmed"
    assert rec["applicationStatus"] == "Company Acknowledged"
    assert rec["providerApplicationId"] == "987654321"
    assert rec["confirmationSource"] == "Greenhouse Job Board API"
    assert rec["confirmationTimestamp"] is not None
    assert rec["emailNotificationStatus"] == "sent_resend"

    # Tampered webhook signature must be rejected (401)
    wh_body = json.dumps({
        "action": "candidate_stage_change_interview",
        "payload": {"application": {"id": 987654321}},
    }).encode("utf-8")
    bad_wh = client.post(
        "/api/applications/webhooks/greenhouse",
        content=wh_body,
        headers={"Signature": "sha256 deadbeef"},
    )
    assert bad_wh.status_code == 401

    # Valid signed webhook updates status to Interview Scheduled
    valid_hex = hmac.new(b"gh_webhook_secret_xyz", wh_body, hashlib.sha256).hexdigest()
    good_wh = client.post(
        "/api/applications/webhooks/greenhouse",
        content=wh_body,
        headers={"Signature": f"sha256 {valid_hex}"},
    )
    assert good_wh.status_code == 200
    assert good_wh.json()["status"] == "Interview Scheduled"

    # Filter & search in Application Reports list
    listed = client.get("/api/applications?search=Stripe&status=Interview%20Scheduled", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["count"] == 1
    assert listed.json()["summary"]["interviews_scheduled"] == 1
