"""Comprehensive unit and API integration tests for the Adaptive AI Interview System."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import auth_store
import career_intelligence
import firebase_service
import main
from interview_engine import question_generator, voice_gateway
from interview_engine.interview_state import step_difficulty
from interview_engine.question_generator import _is_duplicate_question


class FakeDocSnapshot:
    def __init__(self, doc_id: str, data: dict | None):
        self.id = doc_id
        self._data = dict(data) if data is not None else None
        self.exists = data is not None

    def to_dict(self) -> dict | None:
        return dict(self._data) if self._data is not None else None


class FakeQuery:
    def __init__(self, docs: dict[str, dict], filters: list[tuple[str, str, object]] | None = None):
        self._docs = docs
        self._filters = filters or []

    def where(self, field: str, op: str, value: object) -> "FakeQuery":
        return FakeQuery(self._docs, [*self._filters, (field, op, value)])

    def stream(self):
        out = []
        for doc_id, payload in list(self._docs.items()):
            match = True
            for field, op, value in self._filters:
                if op == "==" and payload.get(field) != value:
                    match = False
                    break
            if match:
                out.append(FakeDocSnapshot(doc_id, payload))
        return out


class FakeDocRef:
    def __init__(self, docs: dict[str, dict], doc_id: str):
        self._docs = docs
        self._doc_id = doc_id

    def set(self, data: dict, merge: bool = False) -> None:
        if merge and self._doc_id in self._docs:
            merged = dict(self._docs[self._doc_id])
            merged.update(dict(data))
            self._docs[self._doc_id] = merged
        else:
            self._docs[self._doc_id] = dict(data)

    def get(self) -> FakeDocSnapshot:
        return FakeDocSnapshot(self._doc_id, self._docs.get(self._doc_id))

    def delete(self) -> None:
        self._docs.pop(self._doc_id, None)


class FakeFirestoreCollection:
    def __init__(self):
        self.docs: dict[str, dict] = {}

    def document(self, doc_id: str) -> FakeDocRef:
        return FakeDocRef(self.docs, doc_id)

    def add(self, data: dict) -> FakeDocRef:
        doc_id = f"auto_{len(self.docs) + 1}"
        self.docs[doc_id] = dict(data)
        return FakeDocRef(self.docs, doc_id)

    def where(self, field: str, op: str, value: object) -> FakeQuery:
        return FakeQuery(self.docs, [(field, op, value)])

    def stream(self):
        return [FakeDocSnapshot(k, v) for k, v in list(self.docs.items())]


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    """Isolate auth store, local interview JSON store, and fake Firestore collections."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(auth_store, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(auth_store, "_USERS_FILE", tmp_path / "users_data.json")
    monkeypatch.setattr(auth_store, "_sessions", {})
    monkeypatch.setattr(main, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(main, "_APPLICATIONS_FILE", tmp_path / "applications_data.json")
    monkeypatch.setattr(career_intelligence, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(career_intelligence, "_VERSIONS_FILE", tmp_path / "resume_versions.json")

    cols = {
        "analyses": FakeFirestoreCollection(),
        "sessions": FakeFirestoreCollection(),
        "questions": FakeFirestoreCollection(),
        "answers": FakeFirestoreCollection(),
        "evaluations": FakeFirestoreCollection(),
        "profiles": FakeFirestoreCollection(),
        "auth_users": FakeFirestoreCollection(),
        "auth_tokens": FakeFirestoreCollection(),
        "applications": FakeFirestoreCollection(),
        "resume_versions": FakeFirestoreCollection(),
        "multi_ats": FakeFirestoreCollection(),
    }

    monkeypatch.setattr(firebase_service, "is_firebase_configured", lambda: True)
    monkeypatch.setattr(firebase_service, "get_analyses_col", lambda: cols["analyses"])
    monkeypatch.setattr(firebase_service, "get_interview_sessions_col", lambda: cols["sessions"])
    monkeypatch.setattr(firebase_service, "get_interview_questions_col", lambda: cols["questions"])
    monkeypatch.setattr(firebase_service, "get_interview_answers_col", lambda: cols["answers"])
    monkeypatch.setattr(firebase_service, "get_interview_evaluations_col", lambda: cols["evaluations"])
    monkeypatch.setattr(firebase_service, "get_candidate_interview_profiles_col", lambda: cols["profiles"])
    monkeypatch.setattr(firebase_service, "get_users_col", lambda: cols["auth_users"])
    monkeypatch.setattr(firebase_service, "get_sessions_col", lambda: cols["auth_tokens"])
    monkeypatch.setattr(firebase_service, "get_applications_col", lambda: cols["applications"])
    monkeypatch.setattr(firebase_service, "get_resume_versions_col", lambda: cols["resume_versions"])
    monkeypatch.setattr(firebase_service, "get_multi_ats_col", lambda: cols["multi_ats"])

    # Disable real Gemini network calls by default unless specifically mocked in a test
    monkeypatch.setattr(question_generator, "_get_shared_genai_client", lambda: None)
    monkeypatch.setattr(voice_gateway, "_get_shared_genai_client", lambda: None)

    return cols


@pytest.fixture
def client(isolated_env):
    return TestClient(main.app)


def _register_and_login(client: TestClient, email: str, name: str = "Candidate") -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "Password123!", "phone": "+919999999999"},
    )
    assert reg.status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert login.status_code == 200
    token = login.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def _sample_resume_context() -> dict:
    return {
        "candidate_name": "Aarav Mehta",
        "detected_domain": "Full Stack & Backend Engineering",
        "predicted_role": "Backend Developer",
        "ats_score": 82,
        "matched_skills": ["Node.js", "Express", "MongoDB", "JWT", "Python", "FastAPI"],
        "missing_skills": ["Redis", "Kubernetes"],
        "projects": [
            "FinLedger API: Built REST API with Node.js, Express, MongoDB and JWT authentication",
            "SmartQueue Worker: Async task processor in Python and FastAPI",
        ],
        "experience_years": 2.0,
        "seniority": "Mid-Level",
    }


def test_authentication_required_for_interview_endpoints(client: TestClient):
    """Unauthenticated requests must receive HTTP 401."""
    assert client.post("/api/interview/create", json={"target_role": "Backend Developer"}).status_code == 401
    assert client.get("/api/interview/history").status_code == 401
    assert client.get("/api/interview/profile").status_code == 401
    assert client.get("/api/interview/progress").status_code == 401
    assert client.get("/api/interview/resumes").status_code == 401


def test_create_session_and_resume_project_grounded_generation(client: TestClient, isolated_env):
    """Creating a session builds a resume/project-grounded question without inventing details and persists to Firestore."""
    headers = _register_and_login(client, "aarav@example.com", "Aarav")

    resp = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "interview_type": "Project-Based Interview",
            "difficulty": "Intermediate",
            "duration_minutes": 30,
            "job_description": "Looking for Node.js, Express, MongoDB and JWT backend experience.",
            "resume_context": _sample_resume_context(),
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    session = data["session"]
    question = data["current_question"]

    assert session["target_role"] == "Backend Developer"
    assert session["interview_type"] == "Project-Based Interview"
    assert session["status"] == "active"
    assert session["duration"] == 30
    assert question["question_number"] == 1
    assert "FinLedger API" in question["question_text"] or "JWT" in question["question_text"]
    # Verify non-invention: unrelated company/project names must not appear
    assert "HyperFakeBlockchain" not in question["question_text"]

    # Verify Firestore persistence
    assert session["session_id"] in isolated_env["sessions"].docs
    assert question["question_id"] in isolated_env["questions"].docs


def test_empty_and_whitespace_answer_rejected(client: TestClient):
    """Empty or whitespace-only answers must be rejected with 422."""
    headers = _register_and_login(client, "empty@example.com", "EmptyTester")
    created = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Beginner",
            "duration_minutes": 15,
            "resume_context": _sample_resume_context(),
        },
    ).json()

    sid = created["session"]["session_id"]
    qid = created["current_question"]["question_id"]

    res_empty = client.post(
        f"/api/interview/{sid}/submit-answer",
        headers=headers,
        json={"question_id": qid, "answer_text": "   \n\t  "},
    )
    assert res_empty.status_code == 422


def test_correct_answer_vs_confident_misconception_evaluation(client: TestClient, isolated_env):
    """Strong technical answers score well; confidently wrong misconceptions are penalized."""
    headers = _register_and_login(client, "eval@example.com", "EvalUser")

    # Session 1: Strong answer on JWT / Node / Project
    s1 = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Beginner",
            "duration_minutes": 15,
            "resume_context": _sample_resume_context(),
        },
    ).json()
    q1 = s1["current_question"]
    concepts_hint = ", ".join(q1.get("expected_concepts") or ["stateless verification", "signature"])
    strong_answer = (
        f"In my production backend implementation, we handle {q1['topic']} using {concepts_hint}. "
        "For example, in FinLedger API we validated payloads, enforced short-lived tokens, verified signatures "
        "in Express middleware, returned 401 on invalid requests, and measured latency trade-offs under load."
    )
    eval_good = client.post(
        f"/api/interview/{s1['session']['session_id']}/submit-answer",
        headers=headers,
        json={"question_id": q1["question_id"], "answer_text": strong_answer},
    )
    assert eval_good.status_code == 200
    good_ev = eval_good.json()["evaluation"]
    assert good_ev["overall_score"] >= 70
    assert good_ev["technical_correctness"] >= 70
    assert len(good_ev["correct_concepts"]) >= 1
    assert good_ev["feedback"]
    assert good_ev["evaluation_id"] in isolated_env["evaluations"].docs

    # Session 2: Confidently wrong misconception
    s2 = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Beginner",
            "duration_minutes": 15,
            "resume_context": _sample_resume_context(),
        },
    ).json()
    q2 = s2["current_question"]
    wrong_answer = (
        "JWT is encrypted by default with SHA-256 so nobody can read the payload, HTTP is stateful by design, "
        "and MongoDB cannot support ACID transactions ever."
    )
    eval_bad = client.post(
        f"/api/interview/{s2['session']['session_id']}/submit-answer",
        headers=headers,
        json={"question_id": q2["question_id"], "answer_text": wrong_answer},
    )
    assert eval_bad.status_code == 200
    bad_ev = eval_bad.json()["evaluation"]
    assert bad_ev["technical_correctness"] <= 40
    assert bad_ev["overall_score"] < good_ev["overall_score"]
    assert len(bad_ev["incorrect_statements"]) >= 2


def test_adaptive_followup_difficulty_stepping_and_no_duplicates(client: TestClient):
    """Submitting strong answers triggers adaptive follow-ups/difficulty steps and never duplicates questions."""
    assert step_difficulty("Beginner", 85, "Adaptive") == "Intermediate"
    assert step_difficulty("Intermediate", 85, "Adaptive") == "Advanced"
    assert step_difficulty("Advanced", 40, "Adaptive") == "Intermediate"
    assert _is_duplicate_question("Explain JWT auth in Node?", ["Explain JWT auth in Node?"]) is True

    headers = _register_and_login(client, "adapt@example.com", "AdaptUser")
    created = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Adaptive",
            "duration_minutes": 30,
            "resume_context": _sample_resume_context(),
        },
    ).json()

    sid = created["session"]["session_id"]
    seen_questions: list[str] = [created["current_question"]["question_text"]]
    current_q = created["current_question"]

    for _ in range(4):
        concepts = ", ".join(current_q.get("expected_concepts") or ["architecture", "validation"])
        ans = (
            f"In production we implement {current_q['topic']} using {concepts}. "
            "For example in FinLedger API I benchmarked edge cases, handled 401 and error paths, "
            "and weighed consistency versus latency trade-offs."
        )
        sub = client.post(
            f"/api/interview/{sid}/submit-answer",
            headers=headers,
            json={"question_id": current_q["question_id"], "answer_text": ans},
        )
        assert sub.status_code == 200
        sub_data = sub.json()
        assert sub_data["session_completed"] is False
        current_q = sub_data["next_question"]
        assert current_q is not None
        assert current_q["question_text"] not in seen_questions
        seen_questions.append(current_q["question_text"])

    assert len(seen_questions) == 5


def test_session_completion_report_and_cross_session_profile(client: TestClient, isolated_env):
    """Completing a session produces a report, updates candidate profile, and populates history & progress."""
    headers = _register_and_login(client, "progress@example.com", "ProgressUser")
    created = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Full Stack Developer",
            "interview_type": "Complete Mock Interview",
            "difficulty": "Intermediate",
            "duration_minutes": 15,
            "resume_context": _sample_resume_context(),
        },
    ).json()
    sid = created["session"]["session_id"]
    q1 = created["current_question"]

    client.post(
        f"/api/interview/{sid}/submit-answer",
        headers=headers,
        json={
            "question_id": q1["question_id"],
            "answer_text": (
                f"Using {', '.join(q1.get('expected_concepts') or ['JWT'])} in my FinLedger API project "
                "for secure stateless verification and role-based access control."
            ),
        },
    )

    comp = client.post(f"/api/interview/{sid}/complete", headers=headers)
    assert comp.status_code == 200
    report = comp.json()
    assert report["session"]["status"] == "completed"
    assert isinstance(report["overall_score"], (float, int))
    assert len(report["transcript"]) >= 1
    assert any(item.get("answer_text") for item in report["transcript"])

    # Profile persisted in Firestore
    assert len(isolated_env["profiles"].docs) == 1

    # Fetch report, history, profile, and progress
    rep_get = client.get(f"/api/interview/{sid}/report", headers=headers)
    assert rep_get.status_code == 200
    assert rep_get.json()["session"]["session_id"] == sid

    hist = client.get("/api/interview/history", headers=headers)
    assert hist.status_code == 200
    assert hist.json()["count"] == 1

    prof = client.get("/api/interview/profile", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["completed_sessions"] == 1

    prog = client.get("/api/interview/progress", headers=headers)
    assert prog.status_code == 200
    assert len(prog.json()["improvement_history"]) == 1
    assert len(prog.json()["practice_recommendations"]) >= 1


def test_cross_user_authorization_isolation(client: TestClient):
    """User B must get HTTP 403 when attempting to view, answer, next-question, or complete User A's session."""
    headers_a = _register_and_login(client, "usera@example.com", "UserA")
    headers_b = _register_and_login(client, "userb@example.com", "UserB")

    created = client.post(
        "/api/interview/create",
        headers=headers_a,
        json={
            "target_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Intermediate",
            "duration_minutes": 15,
            "resume_context": _sample_resume_context(),
        },
    ).json()
    sid = created["session"]["session_id"]
    qid = created["current_question"]["question_id"]

    assert client.get(f"/api/interview/{sid}", headers=headers_b).status_code == 403
    assert client.post(
        f"/api/interview/{sid}/submit-answer",
        headers=headers_b,
        json={"question_id": qid, "answer_text": "Unauthorized attempt"},
    ).status_code == 403
    assert client.post(f"/api/interview/{sid}/next-question", headers=headers_b, json={}).status_code == 403
    assert client.post(f"/api/interview/{sid}/complete", headers=headers_b).status_code == 403
    assert client.get(f"/api/interview/{sid}/report", headers=headers_b).status_code == 403


def test_mocked_gemini_structured_generation_and_failure_fallback(client: TestClient, monkeypatch):
    """Gemini structured output works when available and gracefully falls back when Gemini raises."""
    headers = _register_and_login(client, "gemini@example.com", "GeminiUser")

    # 1. Mock Gemini returning valid structured JSON for question & evaluation
    mock_client = MagicMock()
    q_json = json.dumps({
        "question_text": "How did you enforce JWT signature verification and expiry checks in FinLedger API?",
        "topic": "JWT",
        "difficulty": "Intermediate",
        "question_type": "technical",
        "expected_concepts": ["signature verification", "exp claim", "401 response"],
        "related_resume_evidence": "FinLedger API project + JWT skill",
    })
    e_json = json.dumps({
        "overall_score": 86,
        "technical_correctness": 90,
        "concept_coverage": 85,
        "practical_understanding": 85,
        "clarity": 80,
        "correct_concepts": ["signature verification", "exp claim"],
        "missing_concepts": ["refresh rotation"],
        "incorrect_statements": [],
        "feedback": "Strong explanation grounded in Express middleware.",
        "improved_answer": "Include short-lived access tokens paired with rotating refresh tokens.",
        "next_question_direction": "Ask about refresh token rotation.",
        "confidence": 0.9,
    })
    mock_client.models.generate_content.side_effect = [
        SimpleNamespace(text=q_json),
        SimpleNamespace(text=e_json),
    ]
    monkeypatch.setattr(question_generator, "_get_shared_genai_client", lambda: mock_client)
    from interview_engine import answer_evaluator
    monkeypatch.setattr(answer_evaluator, "_get_shared_genai_client", lambda: mock_client)

    created = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Intermediate",
            "duration_minutes": 15,
            "resume_context": _sample_resume_context(),
        },
    )
    assert created.status_code == 200
    assert "FinLedger API" in created.json()["current_question"]["question_text"]

    sid = created.json()["session"]["session_id"]
    qid = created.json()["current_question"]["question_id"]
    ev = client.post(
        f"/api/interview/{sid}/submit-answer",
        headers=headers,
        json={"question_id": qid, "answer_text": "We verify the HMAC signature and check the exp claim in Express middleware."},
    )
    assert ev.status_code == 200
    assert ev.json()["evaluation"]["evaluation_source"] == "gemini"
    assert ev.json()["evaluation"]["overall_score"] >= 80

    # 2. Mock Gemini failure -> graceful deterministic fallback
    failing_client = MagicMock()
    failing_client.models.generate_content.side_effect = RuntimeError("Gemini quota exceeded")
    monkeypatch.setattr(question_generator, "_get_shared_genai_client", lambda: failing_client)
    monkeypatch.setattr(answer_evaluator, "_get_shared_genai_client", lambda: failing_client)

    nxt = client.post(f"/api/interview/{sid}/next-question", headers=headers, json={})
    assert nxt.status_code == 200
    assert nxt.json()["question"]["question_text"]


def test_analyzed_resume_auto_reuse_from_career_intelligence(client: TestClient):
    """Analyzing a resume while signed in automatically stores resume_context for interview reuse."""
    headers = _register_and_login(client, "reuse@example.com", "ReuseUser")
    sample_resume_text = (
        "Riya Sharma\nEmail: reuse@example.com\n"
        "Skills: Python, FastAPI, React, PostgreSQL, Docker, JWT\n"
        "Projects:\n"
        "PulseTrack: Built real-time analytics dashboard using React and FastAPI with PostgreSQL.\n"
        "Experience: 2 years as Software Engineer delivering REST APIs and CI/CD pipelines."
    )
    ci_res = client.post(
        "/api/career-intelligence/analyze",
        headers=headers,
        data={"resume_text": sample_resume_text},
    )
    assert ci_res.status_code == 200
    body = ci_res.json()
    assert body.get("resume_id")
    assert body.get("resume_context")

    resumes_resp = client.get("/api/interview/resumes", headers=headers)
    assert resumes_resp.status_code == 200
    assert resumes_resp.json()["count"] >= 1

    # Create interview without uploading/passing resume_context -> auto-reuses analyzed resume
    created = client.post(
        "/api/interview/create",
        headers=headers,
        json={
            "target_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Intermediate",
            "duration_minutes": 15,
        },
    )
    assert created.status_code == 200
    assert created.json()["session"]["resume_id"] == body["resume_id"]


def test_voice_interview_websocket_lifecycle_and_auth_isolation(client: TestClient, isolated_env):
    """Voice interview session supports authenticated WebSocket turns, adaptive scoring, and cross-user isolation."""
    from starlette.websockets import WebSocketDisconnect

    headers_a = _register_and_login(client, "voicea@example.com", "VoiceA")
    headers_b = _register_and_login(client, "voiceb@example.com", "VoiceB")
    token_a = headers_a["Authorization"].split(" ", 1)[1]
    token_b = headers_b["Authorization"].split(" ", 1)[1]

    created = client.post(
        "/api/interview/create",
        headers=headers_a,
        json={
            "target_role": "Backend Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Adaptive",
            "duration_minutes": 15,
            "mode": "voice",
            "resume_context": _sample_resume_context(),
        },
    )
    assert created.status_code == 200
    session = created.json()["session"]
    assert session["mode"] == "voice"
    sid = session["session_id"]
    q1 = created.json()["current_question"]

    # Unauthenticated WS must fail
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/interview/ws/voice/{sid}"):
            pass

    # Cross-user WS must fail
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/interview/ws/voice/{sid}?token={token_b}"):
            pass

    # Owner connects and completes spoken Q&A turn + completion
    with client.websocket_connect(f"/api/interview/ws/voice/{sid}?token={token_a}") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "session_ready"
        assert ready["live_provider"] == "adaptive_voice_bridge"
        assert ready["current_question"]["question_id"] == q1["question_id"]

        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"

        ws.send_json({
            "type": "candidate_transcript",
            "question_id": q1["question_id"],
            "text": (
                f"In my FinLedger API backend, we implemented {q1['topic']} using "
                f"{', '.join(q1.get('expected_concepts') or ['JWT signature verification'])} with stateless checks."
            ),
            "response_duration_seconds": 18,
        })
        turn = ws.receive_json()
        assert turn["type"] == "interviewer_turn"
        assert turn["evaluation"]["overall_score"] >= 60
        assert turn["speak_text"]
        assert turn["next_question"] is not None

        ws.send_json({"type": "complete_interview"})
        done = ws.receive_json()
        assert done["type"] == "interview_completed"
        assert done["report"]["session"]["status"] == "completed"

    # Stored transcript & evaluation in Firestore
    assert len(isolated_env["answers"].docs) == 1
    assert len(isolated_env["evaluations"].docs) == 1


def test_firebase_full_project_data_persistence_and_sync(client: TestClient, isolated_env, monkeypatch):
    """Resume versions, Multi-ATS simulations, analyses, and /api/firebase/sync persist to Firebase Firestore."""
    monkeypatch.setattr(firebase_service, "is_firestore_connected", lambda: True)
    headers = _register_and_login(client, "fbuser@example.com", "FBUser")

    # 1. Resume Version Manager persisted to Firestore
    rv = client.post(
        "/api/resume-versions",
        headers=headers,
        json={
            "version_name": "Backend Node Role",
            "target_role": "Backend Developer",
            "domain": "Full Stack & Backend Engineering",
            "ats_score": 84,
            "readiness_score": 80,
            "matched_skills": ["Node.js", "Express", "MongoDB"],
            "user_email": "fbuser@example.com",
        },
    )
    assert rv.status_code == 200
    assert len(isolated_env["resume_versions"].docs) == 1

    # 2. Multi-ATS Simulation persisted to Firestore
    sim = client.post(
        "/api/multi-ats/simulate",
        data={
            "resume_text": "Alex Patel Backend Developer skills: Python FastAPI Node.js Docker SQL MongoDB AWS experience 2 years",
            "job_descriptions_json": json.dumps([
                {"title": "Backend Engineer", "description": "Python FastAPI Docker SQL backend services"}
            ]),
        },
    )
    assert sim.status_code == 200
    assert len(isolated_env["multi_ats"].docs) == 1

    # 3. Firebase status and sync endpoint
    st = client.get("/api/firebase/status")
    assert st.status_code == 200
    assert st.json()["configured"] is True
    assert st.json()["firestore_connected"] is True

    sync_res = client.post("/api/firebase/sync", headers=headers)
    assert sync_res.status_code == 200
    assert sync_res.json()["synced"] is True
    assert sync_res.json()["counts"]["resume_versions"] >= 1
