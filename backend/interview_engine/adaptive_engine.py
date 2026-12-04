"""Adaptive AI Interview Engine deciding follow-ups, difficulty stepping, and topic progression."""
from __future__ import annotations

from typing import Any

from .interview_state import (
    MAX_FOLLOWUPS_PER_TOPIC,
    pick_next_topic,
    step_difficulty,
)
from .question_generator import generate_interview_question
from .schemas import GeneratedQuestionPayload


def decide_and_generate_next_question(
    *,
    session: dict[str, Any],
    asked_questions: list[dict[str, Any]],
    last_answer_eval: dict[str, Any] | None = None,
    force_new_topic: bool = False,
) -> tuple[GeneratedQuestionPayload, str, bool]:
    """
    Adaptive interview state-machine transition.
    Returns (generated_question, next_difficulty, is_followup).
    """
    target_role = session["target_role"]
    interview_type = session["interview_type"]
    configured_difficulty = session["difficulty"]
    current_difficulty = session.get("current_difficulty") or "Intermediate"
    topic_plan = session.get("topic_plan") or [target_role]
    topics_covered = list(session.get("topics_covered") or [])
    followup_counts = dict(session.get("followup_counts") or {})
    resume_context = session.get("resume_context") or {}
    job_description = session.get("job_description") or ""

    asked_texts = [q.get("question_text", "") for q in asked_questions if q.get("question_text")]

    # First question of the session
    if not asked_questions or last_answer_eval is None:
        first_topic = pick_next_topic(topic_plan, topics_covered)
        generated = generate_interview_question(
            target_role=target_role,
            interview_type=interview_type,
            difficulty=current_difficulty,
            topic=first_topic,
            resume_context=resume_context,
            job_description=job_description,
            asked_questions=asked_texts,
            is_followup=False,
        )
        return generated, current_difficulty, False

    last_score = int(last_answer_eval.get("overall_score") or 60)
    last_topic = last_answer_eval.get("topic") or (asked_questions[-1].get("topic") if asked_questions else topic_plan[0])
    next_difficulty = step_difficulty(current_difficulty, last_score, configured_difficulty)

    topic_followups = int(followup_counts.get(last_topic, 0))
    should_followup = False
    if not force_new_topic and topic_followups < MAX_FOLLOWUPS_PER_TOPIC:
        # Ask deeper follow-up on strong answers OR clarifying follow-up on weak answers
        if last_score >= 78 or (last_score < 58 and topic_followups == 0):
            should_followup = True

    if should_followup:
        chosen_topic = last_topic
        is_followup = True
    else:
        chosen_topic = pick_next_topic(topic_plan, topics_covered, current_topic=last_topic)
        is_followup = False

    generated = generate_interview_question(
        target_role=target_role,
        interview_type=interview_type,
        difficulty=next_difficulty,
        topic=chosen_topic,
        resume_context=resume_context,
        job_description=job_description,
        asked_questions=asked_texts,
        is_followup=is_followup,
        last_qa=last_answer_eval if is_followup else None,
        followup_direction=last_answer_eval.get("next_question_direction", "") if is_followup else "",
    )
    return generated, next_difficulty, is_followup
