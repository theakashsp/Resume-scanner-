"""
Firestore + Local JSON Fallback Repository for the AI Interview System.

Collections used (via existing firebase_service.py):
  - interview_sessions
  - interview_questions
  - interview_answers
  - interview_evaluations
  - candidate_interview_profiles
  - analysis_records (reused for user-scoped resume context reuse)
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

import firebase_service
from logger import logger

_LOCK = threading.Lock()
_DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _store_path() -> Path:
    data_dir = Path(os.getenv("DATA_DIR", str(_DEFAULT_DATA_DIR)))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "interview_store.json"


def _empty_store() -> dict[str, Any]:
    return {
        "interview_sessions": {},
        "interview_questions": {},
        "interview_answers": {},
        "interview_evaluations": {},
        "candidate_interview_profiles": {},
        "resume_contexts": {},
    }


def _load_local_store() -> dict[str, Any]:
    path = _store_path()
    if not path.is_file():
        return _empty_store()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            base = _empty_store()
            for key in base:
                if isinstance(data.get(key), dict):
                    base[key] = data[key]
            return base
    except Exception as exc:
        logger.warning(f"[InterviewRepo] Could not read local store: {exc}")
    return _empty_store()


def _save_local_store(store: dict[str, Any]) -> None:
    path = _store_path()
    path.write_text(json.dumps(store, indent=2, default=str), encoding="utf-8")


def _firestore_col(col_getter_name: str) -> Any | None:
    if not firebase_service.is_firebase_configured():
        return None
    getter = getattr(firebase_service, col_getter_name, None)
    return getter() if callable(getter) else None


class InterviewRepository:
    """Thread-safe repository persisting to Firestore with local JSON fallback."""

    # ------------------------------------------------------------------
    # Resume Contexts (Reuse analyzed resumes without re-uploading)
    # ------------------------------------------------------------------
    def save_resume_context(self, user_id: str, record: dict[str, Any]) -> dict[str, Any]:
        doc = {**record, "user_id": user_id}
        rid = str(doc["resume_id"])

        col = _firestore_col("get_analyses_col")
        if col is not None:
            try:
                col.document(rid).set(doc)
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore resume context write error: {exc}")

        with _LOCK:
            store = _load_local_store()
            store["resume_contexts"][rid] = doc
            _save_local_store(store)
        return doc

    def list_resume_contexts(self, user_id: str) -> list[dict[str, Any]]:
        results: dict[str, dict[str, Any]] = {}
        col = _firestore_col("get_analyses_col")
        if col is not None:
            try:
                for snap in col.where("user_id", "==", user_id).stream():
                    d = snap.to_dict() or {}
                    if d.get("resume_id"):
                        results[str(d["resume_id"])] = d
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore resume query error: {exc}")

        with _LOCK:
            store = _load_local_store()
            for rid, d in store["resume_contexts"].items():
                if d.get("user_id") == user_id and rid not in results:
                    results[rid] = d

        return sorted(results.values(), key=lambda r: float(r.get("created_at") or 0), reverse=True)

    def get_resume_context(self, resume_id: str, user_id: str) -> dict[str, Any] | None:
        col = _firestore_col("get_analyses_col")
        if col is not None:
            try:
                snap = col.document(resume_id).get()
                if snap.exists:
                    data = snap.to_dict() or {}
                    if data.get("user_id") == user_id:
                        return data
                    return None
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore resume fetch error: {exc}")

        with _LOCK:
            store = _load_local_store()
            data = store["resume_contexts"].get(resume_id)
            if data and data.get("user_id") == user_id:
                return data
        return None

    # ------------------------------------------------------------------
    # Interview Sessions
    # ------------------------------------------------------------------
    def save_session(self, session_data: dict[str, Any]) -> dict[str, Any]:
        sid = str(session_data["session_id"])
        col = _firestore_col("get_interview_sessions_col")
        if col is not None:
            try:
                col.document(sid).set(session_data)
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore save_session error: {exc}")

        with _LOCK:
            store = _load_local_store()
            store["interview_sessions"][sid] = session_data
            _save_local_store(store)
        return session_data

    def get_session(self, session_id: str, user_id: str) -> dict[str, Any] | None:
        col = _firestore_col("get_interview_sessions_col")
        if col is not None:
            try:
                snap = col.document(session_id).get()
                if snap.exists:
                    data = snap.to_dict() or {}
                    return data if data.get("user_id") == user_id else None
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore get_session error: {exc}")

        with _LOCK:
            store = _load_local_store()
            data = store["interview_sessions"].get(session_id)
            if data and data.get("user_id") == user_id:
                return data
        return None

    def get_raw_session(self, session_id: str) -> dict[str, Any] | None:
        """Used internally to distinguish 404 (not found) from 403 (not owner)."""
        col = _firestore_col("get_interview_sessions_col")
        if col is not None:
            try:
                snap = col.document(session_id).get()
                if snap.exists:
                    return snap.to_dict() or {}
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore get_raw_session error: {exc}")

        with _LOCK:
            store = _load_local_store()
            return store["interview_sessions"].get(session_id)

    def list_sessions(self, user_id: str) -> list[dict[str, Any]]:
        sessions_map: dict[str, dict[str, Any]] = {}
        col = _firestore_col("get_interview_sessions_col")
        if col is not None:
            try:
                for snap in col.where("user_id", "==", user_id).stream():
                    d = snap.to_dict() or {}
                    sid = str(d.get("session_id") or snap.id)
                    sessions_map[sid] = d
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore list_sessions error: {exc}")

        with _LOCK:
            store = _load_local_store()
            for sid, d in store["interview_sessions"].items():
                if d.get("user_id") == user_id and sid not in sessions_map:
                    sessions_map[sid] = d

        return sorted(sessions_map.values(), key=lambda s: float(s.get("created_at") or 0), reverse=True)

    # ------------------------------------------------------------------
    # Interview Questions, Answers & Evaluations
    # ------------------------------------------------------------------
    def save_question(self, question_data: dict[str, Any]) -> dict[str, Any]:
        qid = str(question_data["question_id"])
        col = _firestore_col("get_interview_questions_col")
        if col is not None:
            try:
                col.document(qid).set(question_data)
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore save_question error: {exc}")

        with _LOCK:
            store = _load_local_store()
            store["interview_questions"][qid] = question_data
            _save_local_store(store)
        return question_data

    def list_questions(self, session_id: str, user_id: str) -> list[dict[str, Any]]:
        items: dict[str, dict[str, Any]] = {}
        col = _firestore_col("get_interview_questions_col")
        if col is not None:
            try:
                for snap in col.where("session_id", "==", session_id).stream():
                    d = snap.to_dict() or {}
                    if d.get("user_id", user_id) == user_id:
                        items[str(d.get("question_id") or snap.id)] = d
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore list_questions error: {exc}")

        with _LOCK:
            store = _load_local_store()
            for qid, d in store["interview_questions"].items():
                if d.get("session_id") == session_id and d.get("user_id", user_id) == user_id and qid not in items:
                    items[qid] = d

        return sorted(items.values(), key=lambda q: (int(q.get("question_number") or 0), float(q.get("created_at") or 0)))

    def save_answer(self, answer_data: dict[str, Any]) -> dict[str, Any]:
        aid = str(answer_data["answer_id"])
        col = _firestore_col("get_interview_answers_col")
        if col is not None:
            try:
                col.document(aid).set(answer_data)
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore save_answer error: {exc}")

        with _LOCK:
            store = _load_local_store()
            store["interview_answers"][aid] = answer_data
            _save_local_store(store)
        return answer_data

    def list_answers(self, session_id: str, user_id: str) -> list[dict[str, Any]]:
        items: dict[str, dict[str, Any]] = {}
        col = _firestore_col("get_interview_answers_col")
        if col is not None:
            try:
                for snap in col.where("session_id", "==", session_id).stream():
                    d = snap.to_dict() or {}
                    if d.get("user_id", user_id) == user_id:
                        items[str(d.get("answer_id") or snap.id)] = d
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore list_answers error: {exc}")

        with _LOCK:
            store = _load_local_store()
            for aid, d in store["interview_answers"].items():
                if d.get("session_id") == session_id and d.get("user_id", user_id) == user_id and aid not in items:
                    items[aid] = d

        return sorted(items.values(), key=lambda a: float(a.get("submitted_at") or 0))

    def save_evaluation(self, eval_data: dict[str, Any]) -> dict[str, Any]:
        eid = str(eval_data["evaluation_id"])
        col = _firestore_col("get_interview_evaluations_col")
        if col is not None:
            try:
                col.document(eid).set(eval_data)
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore save_evaluation error: {exc}")

        with _LOCK:
            store = _load_local_store()
            store["interview_evaluations"][eid] = eval_data
            _save_local_store(store)
        return eval_data

    def list_evaluations_for_session(self, session_id: str, user_id: str) -> list[dict[str, Any]]:
        items: dict[str, dict[str, Any]] = {}
        col = _firestore_col("get_interview_evaluations_col")
        if col is not None:
            try:
                for snap in col.where("session_id", "==", session_id).stream():
                    d = snap.to_dict() or {}
                    if d.get("user_id", user_id) == user_id:
                        items[str(d.get("evaluation_id") or snap.id)] = d
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore list_evaluations error: {exc}")

        with _LOCK:
            store = _load_local_store()
            for eid, d in store["interview_evaluations"].items():
                if d.get("session_id") == session_id and d.get("user_id", user_id) == user_id and eid not in items:
                    items[eid] = d

        return sorted(items.values(), key=lambda e: float(e.get("created_at") or 0))

    def list_evaluations_for_user(self, user_id: str) -> list[dict[str, Any]]:
        items: dict[str, dict[str, Any]] = {}
        col = _firestore_col("get_interview_evaluations_col")
        if col is not None:
            try:
                for snap in col.where("user_id", "==", user_id).stream():
                    d = snap.to_dict() or {}
                    items[str(d.get("evaluation_id") or snap.id)] = d
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore list_user_evaluations error: {exc}")

        with _LOCK:
            store = _load_local_store()
            for eid, d in store["interview_evaluations"].items():
                if d.get("user_id") == user_id and eid not in items:
                    items[eid] = d

        return sorted(items.values(), key=lambda e: float(e.get("created_at") or 0))

    # ------------------------------------------------------------------
    # Candidate Interview Profiles
    # ------------------------------------------------------------------
    def save_profile(self, user_id: str, profile_data: dict[str, Any]) -> dict[str, Any]:
        doc = {**profile_data, "user_id": user_id}
        col = _firestore_col("get_candidate_interview_profiles_col")
        if col is not None:
            try:
                col.document(user_id).set(doc)
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore save_profile error: {exc}")

        with _LOCK:
            store = _load_local_store()
            store["candidate_interview_profiles"][user_id] = doc
            _save_local_store(store)
        return doc

    def get_profile(self, user_id: str) -> dict[str, Any] | None:
        col = _firestore_col("get_candidate_interview_profiles_col")
        if col is not None:
            try:
                snap = col.document(user_id).get()
                if snap.exists:
                    return snap.to_dict() or {}
            except Exception as exc:
                logger.warning(f"[InterviewRepo] Firestore get_profile error: {exc}")

        with _LOCK:
            store = _load_local_store()
            return store["candidate_interview_profiles"].get(user_id)


repository = InterviewRepository()
