"""
Real-Time Voice Interview Gateway (Gemini Live API + Adaptive Voice Bridge).

Streams live bidirectional audio/transcripts over FastAPI WebSockets:
  1. When a configured Gemini API client is available, opens a backend-mediated
     Gemini Live API (`client.aio.live.connect`) session so permanent API keys
     never reach the browser.
  2. When Gemini Live is unavailable or disconnected, seamlessly runs on the
     Adaptive Voice Bridge using structured rubric evaluation + adaptive question
     generation, returning spoken-ready prompts and transcripts.
  3. Persists only transcripts, questions, answers, and structured evaluation records
     (never raw audio recordings) to Firebase Firestore / repository.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
from typing import Any

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from google.genai import types

import auth_store
from logger import logger
from .question_generator import _get_shared_genai_client
from .schemas import SubmitAnswerRequest
from .service import interview_service


def _resolve_ws_user_id(websocket: WebSocket, token: str | None) -> str | None:
    tok = (token or "").strip()
    if not tok:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            tok = auth_header[7:].strip()
    if not tok:
        return None
    user = auth_store.get_user_by_token(tok)
    if not user or not user.get("email"):
        return None
    return str(user["email"]).strip().lower()


def _build_live_system_instruction(session: dict[str, Any]) -> str:
    ctx = session.get("resume_context") or {}
    skills = ", ".join((ctx.get("matched_skills") or [])[:12]) or "general engineering"
    projects = "; ".join((ctx.get("projects") or [])[:4]) or "none listed"
    jd = (session.get("job_description") or "").strip()[:800]
    return (
        f"You are an experienced technical interviewer conducting a live voice "
        f"{session.get('interview_type', 'Technical Interview')} for the role of "
        f"{session.get('target_role', 'Software Engineer')} at {session.get('current_difficulty', 'Intermediate')} difficulty. "
        f"Candidate resume skills: {skills}. Candidate resume projects: {projects}. "
        f"{f'Target job description: {jd}. ' if jd else ''}"
        "Keep spoken responses concise (2-4 sentences), professional, and natural. "
        "Ask one question at a time grounded strictly in the candidate's real resume skills/projects or target role. "
        "Never invent resume project details that were not provided."
    )


def _format_spoken_turn(evaluation: dict[str, Any], next_q: dict[str, Any] | None, completed: bool) -> str:
    score = int(evaluation.get("overall_score") or 0)
    feedback = str(evaluation.get("feedback") or "").strip()
    concise_fb = feedback.split(".")[0].strip() if feedback else f"Scored {score} out of 100"
    if completed or next_q is None:
        return f"Thank you for your answer. You scored {score} out of 100. {concise_fb}. Your voice interview is now complete."
    q_text = str(next_q.get("question_text") or "").strip()
    return f"You scored {score} out of 100. {concise_fb}. Next question: {q_text}"


async def _handle_adaptive_client_message(
    *,
    websocket: WebSocket,
    session_id: str,
    user_id: str,
    msg: dict[str, Any],
) -> None:
    msg_type = str(msg.get("type") or "").strip().lower()

    if msg_type == "ping":
        await websocket.send_json({"type": "pong"})
        return

    if msg_type in ("pause", "resume"):
        await websocket.send_json({"type": "state", "paused": msg_type == "pause"})
        return

    if msg_type == "candidate_transcript":
        question_id = str(msg.get("question_id") or "").strip()
        transcript_text = str(msg.get("text") or "").strip()
        duration_sec = int(msg.get("response_duration_seconds") or 0)

        if not transcript_text:
            await websocket.send_json({
                "type": "error",
                "detail": "Spoken response was empty. Please speak clearly or type your transcript.",
            })
            return

        if not question_id:
            detail = interview_service.get_session_detail(session_id, user_id)
            pending = detail.get("pending_question")
            if pending:
                question_id = pending["question_id"]

        result = interview_service.submit_answer(
            session_id,
            user_id,
            SubmitAnswerRequest(
                question_id=question_id,
                answer_text=transcript_text,
                response_duration_seconds=max(0, duration_sec),
            ),
        )
        speak_text = _format_spoken_turn(
            result["evaluation"],
            result.get("next_question"),
            bool(result.get("session_completed")),
        )
        await websocket.send_json({
            "type": "interviewer_turn",
            "evaluation": result["evaluation"],
            "session": result["session"],
            "next_question": result.get("next_question"),
            "session_completed": bool(result.get("session_completed")),
            "speak_text": speak_text,
        })
        if result.get("session_completed"):
            report = interview_service.get_session_report(session_id, user_id)
            await websocket.send_json({"type": "interview_completed", "report": report})
        return

    if msg_type == "next_question":
        force_new = bool(msg.get("force_new_topic", False))
        nxt = interview_service.generate_next_question(session_id, user_id, force_new_topic=force_new)
        if nxt.get("session_completed"):
            await websocket.send_json({"type": "interview_completed", "report": nxt.get("report")})
        else:
            q = nxt["question"]
            await websocket.send_json({
                "type": "question_prompt",
                "session": nxt["session"],
                "question": q,
                "speak_text": q["question_text"],
            })
        return

    if msg_type == "complete_interview":
        report = interview_service.complete_session(session_id, user_id)
        await websocket.send_json({"type": "interview_completed", "report": report})
        return


async def run_voice_interview_ws(
    websocket: WebSocket,
    session_id: str,
    token: str | None = None,
) -> None:
    """Manage a real-time voice interview WebSocket session."""
    user_id = _resolve_ws_user_id(websocket, token)
    if not user_id:
        await websocket.close(code=4401, reason="Authentication required")
        return

    try:
        detail = interview_service.get_session_detail(session_id, user_id)
    except HTTPException as exc:
        code = 4403 if exc.status_code == 403 else 4404
        await websocket.close(code=code, reason=str(exc.detail))
        return

    await websocket.accept()
    session = detail["session"]
    current_question = detail.get("pending_question")
    if current_question is None and detail.get("questions"):
        current_question = detail["questions"][-1]

    client = _get_shared_genai_client()
    live_model = os.getenv("GEMINI_LIVE_MODEL", "gemini-2.5-flash-native-audio-preview-12-2025").strip()

    if client is not None:
        live_config = types.LiveConnectConfig(
            response_modalities=[types.Modality.AUDIO],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
                )
            ),
            system_instruction=types.Content(
                parts=[types.Part(text=_build_live_system_instruction(session))]
            ),
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
        )
        try:
            async with client.aio.live.connect(model=live_model, config=live_config) as live_session:
                await websocket.send_json({
                    "type": "session_ready",
                    "live_provider": "gemini_live",
                    "live_model": live_model,
                    "session": session,
                    "current_question": current_question,
                    "audio_sample_rate_in": 16000,
                    "audio_sample_rate_out": 24000,
                })

                # Have Gemini Live speak the opening/pending question
                if current_question:
                    await live_session.send_client_content(
                        turns=types.Content(
                            role="user",
                            parts=[
                                types.Part(
                                    text=f"Please greet the candidate briefly and ask this interview question verbatim: {current_question['question_text']}"
                                )
                            ],
                        ),
                        turn_complete=True,
                    )

                async def _pump_gemini_to_ws() -> None:
                    async for response in live_session.receive():
                        sc = getattr(response, "server_content", None)
                        if sc is None:
                            continue
                        if getattr(sc, "input_transcription", None) and getattr(sc.input_transcription, "text", None):
                            await websocket.send_json({
                                "type": "user_transcript_delta",
                                "text": sc.input_transcription.text,
                            })
                        if getattr(sc, "output_transcription", None) and getattr(sc.output_transcription, "text", None):
                            await websocket.send_json({
                                "type": "ai_transcript_delta",
                                "text": sc.output_transcription.text,
                            })
                        mt = getattr(sc, "model_turn", None)
                        if mt and getattr(mt, "parts", None):
                            for part in mt.parts:
                                inline = getattr(part, "inline_data", None)
                                if inline and getattr(inline, "data", None):
                                    b64 = base64.b64encode(inline.data).decode("ascii")
                                    await websocket.send_json({
                                        "type": "audio_chunk",
                                        "data_b64": b64,
                                        "mime_type": getattr(inline, "mime_type", "audio/pcm;rate=24000"),
                                    })
                                elif getattr(part, "text", None):
                                    await websocket.send_json({
                                        "type": "ai_transcript_delta",
                                        "text": part.text,
                                    })
                        if getattr(sc, "turn_complete", False):
                            await websocket.send_json({"type": "ai_turn_complete"})

                pump_task = asyncio.create_task(_pump_gemini_to_ws())
                try:
                    while True:
                        raw = await websocket.receive_text()
                        msg = json.loads(raw)
                        msg_type = str(msg.get("type") or "").strip().lower()
                        if msg_type == "audio_chunk" and msg.get("data_b64"):
                            pcm_bytes = base64.b64decode(msg["data_b64"])
                            await live_session.send_realtime_input(
                                audio=types.Blob(data=pcm_bytes, mime_type="audio/pcm;rate=16000")
                            )
                        elif msg_type == "audio_stream_end":
                            await live_session.send_realtime_input(audio_stream_end=True)
                        elif msg_type == "candidate_transcript":
                            await _handle_adaptive_client_message(
                                websocket=websocket,
                                session_id=session_id,
                                user_id=user_id,
                                msg=msg,
                            )
                            # Keep Gemini Live aware of adaptive next question
                            updated = interview_service.get_session_detail(session_id, user_id)
                            pending = updated.get("pending_question")
                            if pending:
                                await live_session.send_client_content(
                                    turns=types.Content(
                                        role="user",
                                        parts=[types.Part(text=f"Now ask the next question concisely: {pending['question_text']}")],
                                    ),
                                    turn_complete=True,
                                )
                        else:
                            await _handle_adaptive_client_message(
                                websocket=websocket,
                                session_id=session_id,
                                user_id=user_id,
                                msg=msg,
                            )
                finally:
                    pump_task.cancel()
                    return
        except WebSocketDisconnect:
            return
        except Exception as exc:
            logger.warning(f"[VoiceGateway] Gemini Live unavailable ({type(exc).__name__}: {exc}); switching to adaptive voice bridge.")
            try:
                await websocket.send_json({
                    "type": "fallback_activated",
                    "live_provider": "adaptive_voice_bridge",
                    "reason": "Gemini Live stream unavailable; continuing with Adaptive Voice Interview Bridge.",
                })
            except Exception:
                return

    # Adaptive Voice Bridge mode (works reliably even without Gemini Live network/key)
    await websocket.send_json({
        "type": "session_ready",
        "live_provider": "adaptive_voice_bridge",
        "session": session,
        "current_question": current_question,
        "speak_text": current_question["question_text"] if current_question else "",
        "audio_sample_rate_in": 16000,
        "audio_sample_rate_out": 24000,
    })

    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            msg_type = str(msg.get("type") or "").strip().lower()
            if msg_type == "audio_chunk":
                # Client streamed live audio chunk while local Web Speech handles live transcription
                continue
            await _handle_adaptive_client_message(
                websocket=websocket,
                session_id=session_id,
                user_id=user_id,
                msg=msg,
            )
    except WebSocketDisconnect:
        return
    except Exception as exc:
        logger.warning(f"[VoiceGateway] WebSocket error in session {session_id}: {exc}")
        try:
            await websocket.send_json({"type": "error", "detail": str(exc)})
        except Exception:
            pass
