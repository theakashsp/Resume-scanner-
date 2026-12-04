"""Context-bounded prompt templates for Gemini structured interview generation & evaluation."""
from __future__ import annotations

import json
from typing import Any


QUESTION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "question_text": {"type": "string"},
        "topic": {"type": "string"},
        "difficulty": {"type": "string", "enum": ["Beginner", "Intermediate", "Advanced"]},
        "question_type": {
            "type": "string",
            "enum": ["technical", "project", "hr", "coding_concept", "followup"],
        },
        "expected_concepts": {"type": "array", "items": {"type": "string"}},
        "related_resume_evidence": {"type": "string"},
    },
    "required": [
        "question_text",
        "topic",
        "difficulty",
        "question_type",
        "expected_concepts",
        "related_resume_evidence",
    ],
}

EVALUATION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "overall_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "technical_correctness": {"type": "integer", "minimum": 0, "maximum": 100},
        "concept_coverage": {"type": "integer", "minimum": 0, "maximum": 100},
        "practical_understanding": {"type": "integer", "minimum": 0, "maximum": 100},
        "clarity": {"type": "integer", "minimum": 0, "maximum": 100},
        "correct_concepts": {"type": "array", "items": {"type": "string"}},
        "missing_concepts": {"type": "array", "items": {"type": "string"}},
        "incorrect_statements": {"type": "array", "items": {"type": "string"}},
        "feedback": {"type": "string"},
        "improved_answer": {"type": "string"},
        "next_question_direction": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": [
        "overall_score",
        "technical_correctness",
        "concept_coverage",
        "practical_understanding",
        "clarity",
        "correct_concepts",
        "missing_concepts",
        "incorrect_statements",
        "feedback",
        "improved_answer",
        "next_question_direction",
        "confidence",
    ],
}


def build_question_prompt(
    *,
    target_role: str,
    interview_type: str,
    difficulty: str,
    topic: str,
    resume_context: dict[str, Any],
    job_description: str,
    asked_questions: list[str],
    is_followup: bool = False,
    last_qa: dict[str, Any] | None = None,
    followup_direction: str = "",
) -> str:
    skills = ", ".join((resume_context.get("matched_skills") or [])[:15]) or "General programming"
    projects = "\n".join(f"- {p}" for p in (resume_context.get("projects") or [])[:5]) or "None explicitly listed"
    seniority = resume_context.get("seniority") or "Early-Career"
    excerpt = (resume_context.get("resume_excerpt") or "")[:1800]
    jd_snippet = (job_description or "")[:1500] or "Not provided"
    asked_list = "\n".join(f"- {q}" for q in asked_questions[-8:]) or "None yet"

    followup_block = ""
    if is_followup and last_qa:
        followup_block = f"""
ADAPTIVE FOLLOW-UP CONTEXT:
Previous Question: {last_qa.get('question_text', '')}
Candidate Answer: {last_qa.get('answer_text', '')[:1200]}
Missing Concepts Identified: {json.dumps(last_qa.get('missing_concepts', []))}
Recommended Next Direction: {followup_direction or 'Probe deeper or clarify missed concept'}
Ask a sharp, natural follow-up question that builds directly on what the candidate just said without repeating the previous question.
"""

    return f"""You are a senior technical interviewer conducting a realistic {interview_type} for a {target_role} candidate.

STRICT GROUNDING RULES:
1. Base resume-specific and project questions ONLY on skills, tools, and projects explicitly stated in the resume context below.
2. NEVER invent project names, metrics, employers, or technologies that are absent from the resume.
3. Do NOT repeat or closely paraphrase any previously asked question.
4. Target Difficulty: {difficulty}
5. Focus Topic: {topic}
6. Provide 3 to 5 concise expected_concepts that a strong answer must cover.

CANDIDATE CONTEXT:
- Seniority: {seniority} ({resume_context.get('experience_years', 0)} years)
- Evidenced Skills: {skills}
- Evidenced Projects:
{projects}
- Resume Excerpt:
{excerpt}

TARGET JOB DESCRIPTION:
{jd_snippet}

PREVIOUSLY ASKED QUESTIONS (DO NOT REPEAT):
{asked_list}
{followup_block}

Return ONLY valid JSON matching the schema."""


def build_evaluation_prompt(
    *,
    target_role: str,
    question_text: str,
    topic: str,
    difficulty: str,
    expected_concepts: list[str],
    answer_text: str,
    rubric_weights: dict[str, float],
) -> str:
    return f"""You are an objective technical interview evaluator assessing a {target_role} candidate.

QUESTION ({difficulty} | Topic: {topic}):
{question_text}

EXPECTED KEY CONCEPTS:
{json.dumps(expected_concepts)}

CANDIDATE ANSWER:
{answer_text[:4000]}

EVALUATION RUBRIC & RULES:
- Technical correctness (weight {int(rubric_weights.get('technical_correctness', 0.4)*100)}%): Accuracy of claims, absence of technical misconceptions. NEVER give a high score to a confident-sounding answer that contains factual errors.
- Concept coverage (weight {int(rubric_weights.get('concept_coverage', 0.25)*100)}%): How many expected concepts were accurately addressed.
- Practical understanding (weight {int(rubric_weights.get('practical_understanding', 0.20)*100)}%): Real-world edge cases, trade-offs, implementation awareness.
- Explanation clarity (weight {int(rubric_weights.get('clarity', 0.15)*100)}%): Structure and precision of communication.
- Explain clearly WHY the candidate received this score in `feedback`.
- List exact `correct_concepts`, `missing_concepts`, and any `incorrect_statements`.
- Provide a concise, model `improved_answer` and a `next_question_direction` hint for the adaptive interviewer.

Return ONLY valid JSON matching the schema."""
