"""FastAPI router for the AI Interview Preparation & Adaptive Assessment System."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query, WebSocket

import auth_store
from .schemas import CreateInterviewRequest, NextQuestionRequest, SubmitAnswerRequest
from .service import interview_service
from .voice_gateway import run_voice_interview_ws

router = APIRouter(prefix="/api/interview", tags=["AI Interview"])


def get_authenticated_user_id(authorization: str | None = Header(default=None)) -> str:
    """Resolve authenticated user email/ID strictly from Bearer token."""
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    user = auth_store.get_user_by_token(token)
    if not user or not user.get("email"):
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please sign in to access AI Interview sessions.",
        )
    return str(user["email"]).strip().lower()


@router.get("/resumes")
def list_analyzed_resumes(user_id: str = Depends(get_authenticated_user_id)):
    """List analyzed resume contexts belonging to the authenticated user."""
    resumes = interview_service.list_user_resumes(user_id)
    return {"resumes": resumes, "count": len(resumes)}


@router.post("/create")
def create_interview_session(
    body: CreateInterviewRequest,
    user_id: str = Depends(get_authenticated_user_id),
):
    """Create a new adaptive AI interview session and generate its opening question."""
    return interview_service.create_session(user_id, body)


@router.get("/history")
def get_interview_history(user_id: str = Depends(get_authenticated_user_id)):
    """Return all past and active interview sessions for the authenticated candidate."""
    sessions = interview_service.list_history(user_id)
    return {"sessions": sessions, "count": len(sessions)}


@router.get("/profile")
def get_interview_profile(user_id: str = Depends(get_authenticated_user_id)):
    """Return aggregated topic performance, strengths, and recurring weaknesses."""
    return interview_service.get_candidate_profile(user_id)


@router.get("/progress")
def get_interview_progress(user_id: str = Depends(get_authenticated_user_id)):
    """Return cross-session improvement history and practice recommendations."""
    profile = interview_service.get_candidate_profile(user_id)
    return {
        "user_id": user_id,
        "overall_average_score": profile["overall_average_score"],
        "total_sessions": profile["total_sessions"],
        "completed_sessions": profile["completed_sessions"],
        "improvement_history": profile["improvement_history"],
        "topic_performance": profile["topic_performance"],
        "strengths": profile["strengths"],
        "recurring_weaknesses": profile["recurring_weaknesses"],
        "frequently_missed_concepts": profile["frequently_missed_concepts"],
        "repeated_mistakes": profile["repeated_mistakes"],
        "practice_recommendations": profile["practice_recommendations"],
    }


@router.get("/{session_id}")
def get_interview_session(
    session_id: str,
    user_id: str = Depends(get_authenticated_user_id),
):
    """Retrieve a session's questions, answers, and evaluations."""
    return interview_service.get_session_detail(session_id, user_id)


@router.post("/{session_id}/next-question")
def next_interview_question(
    session_id: str,
    body: NextQuestionRequest | None = None,
    user_id: str = Depends(get_authenticated_user_id),
):
    """Generate the next adaptive question for an active session."""
    force_new = bool(body.force_new_topic) if body else False
    return interview_service.generate_next_question(session_id, user_id, force_new_topic=force_new)


@router.post("/{session_id}/submit-answer")
def submit_interview_answer(
    session_id: str,
    body: SubmitAnswerRequest,
    user_id: str = Depends(get_authenticated_user_id),
):
    """Submit and evaluate a candidate answer, then adaptively advance the interview."""
    return interview_service.submit_answer(session_id, user_id, body)


@router.post("/{session_id}/complete")
def complete_interview_session(
    session_id: str,
    user_id: str = Depends(get_authenticated_user_id),
):
    """Mark an active interview session as completed and return its final report."""
    return interview_service.complete_session(session_id, user_id)


@router.get("/{session_id}/report")
def get_interview_report(
    session_id: str,
    user_id: str = Depends(get_authenticated_user_id),
):
    """Get the detailed evaluation report for an interview session."""
    return interview_service.get_session_report(session_id, user_id)


@router.websocket("/ws/voice/{session_id}")
async def voice_interview_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str | None = Query(default=None),
):
    """Authenticated WebSocket channel for real-time Voice AI Interviews (Gemini Live + Adaptive Bridge)."""
    await run_voice_interview_ws(websocket, session_id=session_id, token=token)
