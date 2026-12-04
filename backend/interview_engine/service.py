"""Core service layer orchestrating adaptive AI interviews, ownership checks, rate limits, and persistence."""
from __future__ import annotations

import threading
import time
import uuid
from collections import deque
from typing import Any

from fastapi import HTTPException

from .adaptive_engine import decide_and_generate_next_question
from .answer_evaluator import evaluate_candidate_answer
from .firestore_repository import InterviewRepository, repository
from .interview_state import (
    DURATION_TO_MAX_QUESTIONS,
    build_topic_plan,
    resolve_initial_difficulty,
)
from .performance_analyzer import build_session_report, compute_candidate_profile
from .schemas import CreateInterviewRequest, RubricWeights, SubmitAnswerRequest

# Per-user sliding-window rate limiter for AI interview actions
_RATE_LOCK = threading.Lock()
_USER_REQUEST_TIMES: dict[str, deque[float]] = {}
_RATE_WINDOW_SEC = 60.0
_MAX_REQUESTS_PER_WINDOW = 45


def _enforce_rate_limit(user_id: str) -> None:
    now = time.time()
    with _RATE_LOCK:
        dq = _USER_REQUEST_TIMES.setdefault(user_id, deque())
        while dq and now - dq[0] > _RATE_WINDOW_SEC:
            dq.popleft()
        if len(dq) >= _MAX_REQUESTS_PER_WINDOW:
            raise HTTPException(
                status_code=429,
                detail="Too many interview AI requests. Please wait a moment and try again.",
            )
        dq.append(now)


class InterviewService:
    def __init__(self, repo: InterviewRepository = repository) -> None:
        self.repo = repo

    def _require_owned_session(self, session_id: str, user_id: str) -> dict[str, Any]:
        raw = self.repo.get_raw_session(session_id)
        if raw is None:
            raise HTTPException(status_code=404, detail="Interview session not found.")
        if raw.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="You do not have access to this interview session.")

        # Check expiration on active sessions
        now = time.time()
        if raw.get("status") == "active" and float(raw.get("expires_at") or 0) < now:
            raw["status"] = "expired"
            raw["completed_at"] = now
            self.repo.save_session(raw)
        return raw

    def _resolve_resume_context(self, user_id: str, req: CreateInterviewRequest) -> tuple[str | None, dict[str, Any]]:
        if req.resume_id:
            stored = self.repo.get_resume_context(req.resume_id, user_id)
            if stored is not None:
                return req.resume_id, stored

        if req.resume_context is not None:
            ctx = req.resume_context.model_dump()
            rid = ctx.get("resume_id") or req.resume_id or uuid.uuid4().hex[:12]
            ctx["resume_id"] = rid
            ctx["created_at"] = ctx.get("created_at") or time.time()
            self.repo.save_resume_context(user_id, ctx)
            return rid, ctx

        # Reuse user's most recently analyzed resume automatically if available
        existing = self.repo.list_resume_contexts(user_id)
        if existing:
            latest = existing[0]
            return latest.get("resume_id"), latest

        return None, {
            "candidate_name": "",
            "detected_domain": "Information Technology",
            "predicted_role": req.target_role,
            "matched_skills": [],
            "missing_skills": [],
            "projects": [],
            "experience_years": 0.0,
            "seniority": "Entry-Level / Fresher",
            "resume_excerpt": "",
        }

    def list_user_resumes(self, user_id: str) -> list[dict[str, Any]]:
        return self.repo.list_resume_contexts(user_id)

    def create_session(self, user_id: str, req: CreateInterviewRequest) -> dict[str, Any]:
        _enforce_rate_limit(user_id)
        now = time.time()
        resume_id, resume_context = self._resolve_resume_context(user_id, req)

        exp_years = float(resume_context.get("experience_years") or 0.0)
        initial_diff = resolve_initial_difficulty(req.difficulty, exp_years)
        max_questions = DURATION_TO_MAX_QUESTIONS.get(req.duration_minutes, 8)
        jd_text = (req.job_description or "").strip()

        topic_plan = build_topic_plan(
            target_role=req.target_role,
            interview_type=req.interview_type,
            resume_context=resume_context,
            job_description=jd_text,
        )

        # Allow generous session lifetime (duration + 30 min buffer)
        expires_at = now + (req.duration_minutes * 60) + 1800
        session_id = uuid.uuid4().hex[:16]

        session_doc: dict[str, Any] = {
            "session_id": session_id,
            "user_id": user_id,
            "resume_id": resume_id,
            "resume_context": resume_context,
            "target_role": req.target_role,
            "job_description": jd_text,
            "interview_type": req.interview_type,
            "difficulty": req.difficulty,
            "current_difficulty": initial_diff,
            "duration": req.duration_minutes,
            "mode": req.mode,
            "status": "active",
            "max_questions": max_questions,
            "topic_plan": topic_plan,
            "topics_covered": [],
            "followup_counts": {},
            "questions_asked_count": 0,
            "answers_submitted_count": 0,
            "created_at": now,
            "expires_at": expires_at,
            "completed_at": None,
        }

        # Generate first question immediately so session starts ready
        first_gen, first_diff, is_followup = decide_and_generate_next_question(
            session=session_doc,
            asked_questions=[],
            last_answer_eval=None,
        )
        first_q = {
            "question_id": uuid.uuid4().hex[:14],
            "session_id": session_id,
            "user_id": user_id,
            "question_number": 1,
            "question_text": first_gen.question_text,
            "topic": first_gen.topic,
            "difficulty": first_gen.difficulty,
            "question_type": first_gen.question_type,
            "expected_concepts": first_gen.expected_concepts,
            "related_resume_evidence": first_gen.related_resume_evidence,
            "is_followup": is_followup,
            "created_at": now,
        }

        session_doc["current_difficulty"] = first_diff
        session_doc["questions_asked_count"] = 1
        session_doc["topics_covered"] = [first_gen.topic]

        self.repo.save_session(session_doc)
        self.repo.save_question(first_q)

        return {
            "session": session_doc,
            "current_question": first_q,
            "questions": [first_q],
        }

    def get_session_detail(self, session_id: str, user_id: str) -> dict[str, Any]:
        session = self._require_owned_session(session_id, user_id)
        questions = self.repo.list_questions(session_id, user_id)
        answers = self.repo.list_answers(session_id, user_id)
        evaluations = self.repo.list_evaluations_for_session(session_id, user_id)

        answered_qids = {a["question_id"] for a in answers}
        pending_q = next((q for q in questions if q["question_id"] not in answered_qids), None)

        return {
            "session": session,
            "questions": questions,
            "answers": answers,
            "evaluations": evaluations,
            "current_question": pending_q or (questions[-1] if questions else None),
        }

    def generate_next_question(
        self,
        session_id: str,
        user_id: str,
        *,
        force_new_topic: bool = False,
    ) -> dict[str, Any]:
        _enforce_rate_limit(user_id)
        session = self._require_owned_session(session_id, user_id)
        if session["status"] != "active":
            raise HTTPException(
                status_code=400,
                detail=f"Interview session is already {session['status']}.",
            )

        questions = self.repo.list_questions(session_id, user_id)
        answers = self.repo.list_answers(session_id, user_id)
        evaluations = self.repo.list_evaluations_for_session(session_id, user_id)

        # If there is already an unanswered question, return it instead of skipping
        answered_qids = {a["question_id"] for a in answers}
        unanswered = next((q for q in questions if q["question_id"] not in answered_qids), None)
        if unanswered is not None:
            return {"session": session, "question": unanswered, "session_completed": False}

        if len(questions) >= int(session.get("max_questions") or 8):
            completed_session = self.complete_session(session_id, user_id)["session"]
            return {"session": completed_session, "question": None, "session_completed": True}

        last_eval_context: dict[str, Any] | None = None
        if evaluations and questions:
            last_q = questions[-1]
            last_a = next((a for a in reversed(answers) if a["question_id"] == last_q["question_id"]), None)
            last_e = evaluations[-1]
            last_eval_context = {
                **last_e,
                "question_text": last_q.get("question_text", ""),
                "topic": last_q.get("topic", ""),
                "answer_text": last_a.get("answer_text", "") if last_a else "",
            }

        gen_q, next_diff, is_followup = decide_and_generate_next_question(
            session=session,
            asked_questions=questions,
            last_answer_eval=last_eval_context,
            force_new_topic=force_new_topic,
        )

        q_num = len(questions) + 1
        new_q = {
            "question_id": uuid.uuid4().hex[:14],
            "session_id": session_id,
            "user_id": user_id,
            "question_number": q_num,
            "question_text": gen_q.question_text,
            "topic": gen_q.topic,
            "difficulty": gen_q.difficulty,
            "question_type": gen_q.question_type,
            "expected_concepts": gen_q.expected_concepts,
            "related_resume_evidence": gen_q.related_resume_evidence,
            "is_followup": is_followup,
            "created_at": time.time(),
        }

        topics_covered = list(session.get("topics_covered") or [])
        if gen_q.topic not in topics_covered:
            topics_covered.append(gen_q.topic)

        followup_counts = dict(session.get("followup_counts") or {})
        if is_followup:
            followup_counts[gen_q.topic] = int(followup_counts.get(gen_q.topic, 0)) + 1

        session["current_difficulty"] = next_diff
        session["questions_asked_count"] = q_num
        session["topics_covered"] = topics_covered
        session["followup_counts"] = followup_counts

        self.repo.save_question(new_q)
        self.repo.save_session(session)

        return {"session": session, "question": new_q, "session_completed": False}

    def submit_answer(self, session_id: str, user_id: str, req: SubmitAnswerRequest) -> dict[str, Any]:
        _enforce_rate_limit(user_id)
        session = self._require_owned_session(session_id, user_id)
        if session["status"] != "active":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot submit answer: interview session is {session['status']}.",
            )

        questions = self.repo.list_questions(session_id, user_id)
        question = next((q for q in questions if q["question_id"] == req.question_id), None)
        if question is None:
            raise HTTPException(status_code=404, detail="Question not found in this interview session.")

        existing_answers = self.repo.list_answers(session_id, user_id)
        if any(a["question_id"] == req.question_id for a in existing_answers):
            raise HTTPException(status_code=400, detail="An answer has already been submitted for this question.")

        now = time.time()
        answer_id = uuid.uuid4().hex[:14]
        answer_doc = {
            "answer_id": answer_id,
            "session_id": session_id,
            "user_id": user_id,
            "question_id": req.question_id,
            "answer_text": req.answer_text,
            "transcript": req.answer_text,
            "submitted_at": now,
            "response_duration": req.response_duration_seconds,
        }
        self.repo.save_answer(answer_doc)

        weights = RubricWeights()
        eval_payload, eval_source = evaluate_candidate_answer(
            target_role=session["target_role"],
            question_text=question["question_text"],
            topic=question["topic"],
            difficulty=question["difficulty"],
            expected_concepts=question.get("expected_concepts") or [],
            answer_text=req.answer_text,
            weights=weights,
        )

        eval_doc = {
            "evaluation_id": uuid.uuid4().hex[:14],
            "answer_id": answer_id,
            "question_id": req.question_id,
            "session_id": session_id,
            "user_id": user_id,
            "topic": question["topic"],
            "overall_score": eval_payload.overall_score,
            "technical_correctness": eval_payload.technical_correctness,
            "concept_coverage": eval_payload.concept_coverage,
            "practical_understanding": eval_payload.practical_understanding,
            "clarity": eval_payload.clarity,
            "correct_concepts": eval_payload.correct_concepts,
            "missing_concepts": eval_payload.missing_concepts,
            "incorrect_statements": eval_payload.incorrect_statements,
            "feedback": eval_payload.feedback,
            "improved_answer": eval_payload.improved_answer,
            "next_question_direction": eval_payload.next_question_direction,
            "confidence": eval_payload.confidence,
            "rubric_weights": weights.model_dump(),
            "evaluation_source": eval_source,
            "created_at": now,
        }
        self.repo.save_evaluation(eval_doc)

        session["answers_submitted_count"] = len(existing_answers) + 1
        self.repo.save_session(session)

        # Update candidate's cross-session profile
        self._refresh_candidate_profile(user_id)

        # Check if max questions reached -> complete automatically
        session_completed = False
        next_q_doc: dict[str, Any] | None = None
        if len(questions) >= int(session.get("max_questions") or 8):
            session = self.complete_session(session_id, user_id)["session"]
            session_completed = True
        else:
            next_res = self.generate_next_question(session_id, user_id)
            session = next_res["session"]
            next_q_doc = next_res["question"]
            session_completed = next_res["session_completed"]

        return {
            "session": session,
            "evaluation": eval_doc,
            "session_completed": session_completed,
            "next_question": next_q_doc,
        }

    def complete_session(self, session_id: str, user_id: str) -> dict[str, Any]:
        session = self._require_owned_session(session_id, user_id)
        if session["status"] != "completed":
            session["status"] = "completed"
            session["completed_at"] = time.time()
            self.repo.save_session(session)
        self._refresh_candidate_profile(user_id)
        return self.get_session_report(session_id, user_id)

    def get_session_report(self, session_id: str, user_id: str) -> dict[str, Any]:
        session = self._require_owned_session(session_id, user_id)
        questions = self.repo.list_questions(session_id, user_id)
        answers = self.repo.list_answers(session_id, user_id)
        evaluations = self.repo.list_evaluations_for_session(session_id, user_id)
        return build_session_report(
            session=session,
            questions=questions,
            answers=answers,
            evaluations=evaluations,
        )

    def list_history(self, user_id: str) -> list[dict[str, Any]]:
        sessions = self.repo.list_sessions(user_id)
        evals = self.repo.list_evaluations_for_user(user_id)
        by_sid: dict[str, list[int]] = {}
        for ev in evals:
            sid = str(ev.get("session_id") or "")
            by_sid.setdefault(sid, []).append(int(ev.get("overall_score") or 0))

        enriched: list[dict[str, Any]] = []
        for s in sessions:
            sid = str(s["session_id"])
            scores = by_sid.get(sid) or []
            avg_score = round(sum(scores) / len(scores)) if scores else 0
            enriched.append({
                "session_id": sid,
                "target_role": s.get("target_role", ""),
                "interview_type": s.get("interview_type", ""),
                "difficulty": s.get("difficulty", ""),
                "duration": s.get("duration", 30),
                "status": s.get("status", "active"),
                "questions_asked_count": s.get("questions_asked_count", 0),
                "answers_submitted_count": s.get("answers_submitted_count", 0),
                "average_score": avg_score,
                "created_at": s.get("created_at", 0),
                "completed_at": s.get("completed_at"),
            })
        return enriched

    def _refresh_candidate_profile(self, user_id: str) -> dict[str, Any]:
        sessions = self.repo.list_sessions(user_id)
        evals = self.repo.list_evaluations_for_user(user_id)
        profile = compute_candidate_profile(
            user_id=user_id,
            sessions=sessions,
            evaluations=evals,
        )
        return self.repo.save_profile(user_id, profile)

    def get_candidate_profile(self, user_id: str) -> dict[str, Any]:
        return self._refresh_candidate_profile(user_id)


interview_service = InterviewService()
