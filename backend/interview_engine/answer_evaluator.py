"""
AI Answer Evaluation Engine.

Evaluates candidate answers across 4 configurable weighted dimensions:
  - Technical correctness (40%)
  - Concept coverage (25%)
  - Practical understanding (20%)
  - Explanation clarity (15%)

Combines Gemini structured rubric evaluation (when available) with deterministic
concept matching and misconception guardrails so confidently wrong or empty
answers never receive undeserved high marks.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from google.genai import types

from logger import logger
from .prompts import EVALUATION_JSON_SCHEMA, build_evaluation_prompt
from .question_generator import _get_shared_genai_client, _strip_json
from .schemas import AnswerEvaluationPayload, RubricWeights

# Deterministic technical misconception patterns (pattern, explanation)
_MISCONCEPTION_RULES: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\bjwt\b.{0,50}\bencrypt(?:ed|ion)\b.{0,30}\b(?:by\s+default|always|sha-?256)\b", re.I),
        "Standard signed JWTs (JWS) are Base64URL-encoded and signed, NOT encrypted by default — anyone with the token can decode the payload.",
    ),
    (
        re.compile(r"\bhttp\b.{0,35}\bstateful\b", re.I),
        "HTTP is a stateless protocol by design; state is layered on using cookies, sessions, or tokens.",
    ),
    (
        re.compile(r"\bpython\b.{0,40}\bno\s+gil\b|\bgil\b.{0,35}\b(?:allows|enables)\s+true\s+parallel\s+threads\b", re.I),
        "CPython's GIL prevents multiple threads from executing Python bytecode simultaneously in one process.",
    ),
    (
        re.compile(r"\binner\s+join\b.{0,40}\b(?:keeps|includes)\s+unmatched\s+rows\b", re.I),
        "INNER JOIN returns only matching rows; LEFT/RIGHT/FULL OUTER JOIN preserves unmatched rows.",
    ),
    (
        re.compile(r"\bmongodb\b.{0,40}\b(?:never|cannot|doesn't)\s+support\s+(?:acid|transactions)\b", re.I),
        "MongoDB supports multi-document ACID transactions on replica sets and sharded clusters (since v4.0/4.2).",
    ),
]


def _clamp(v: float, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, round(v)))


def _evaluate_with_gemini(prompt: str) -> AnswerEvaluationPayload | None:
    client = _get_shared_genai_client()
    if client is None:
        return None

    model_name = os.getenv("GEMINI_INTERVIEW_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=EVALUATION_JSON_SCHEMA,
                temperature=0.1,
            ),
        )
        parsed = json.loads(_strip_json(response.text or ""))
        return AnswerEvaluationPayload.model_validate(parsed)
    except Exception as exc:
        logger.warning(f"[InterviewEval] Gemini evaluation failed ({type(exc).__name__}: {exc}); falling back to deterministic rubric.")
        return None


def _concept_matched(concept: str, answer_lower: str) -> bool:
    tokens = [t for t in re.findall(r"[a-z0-9+#]+", concept.lower()) if len(t) >= 2]
    if not tokens:
        return False
    hits = sum(1 for t in tokens if re.search(rf"\b{re.escape(t)}\b", answer_lower))
    return hits >= max(1, (len(tokens) + 1) // 2)


def _deterministic_rubric_evaluation(
    *,
    question_text: str,
    topic: str,
    expected_concepts: list[str],
    answer_text: str,
    weights: RubricWeights,
) -> tuple[AnswerEvaluationPayload, str]:
    clean = (answer_text or "").strip()
    if not clean:
        return (
            AnswerEvaluationPayload(
                overall_score=0,
                technical_correctness=0,
                concept_coverage=0,
                practical_understanding=0,
                clarity=0,
                correct_concepts=[],
                missing_concepts=list(expected_concepts),
                incorrect_statements=["No answer was provided."],
                feedback="Score 0/100: No answer submitted. Explain the core mechanism, practical edge cases, and a concrete example.",
                improved_answer=f"A strong answer on {topic} should cover: {', '.join(expected_concepts) or 'core mechanics, trade-offs, and a real-world example'}.",
                next_question_direction=f"Clarify fundamental concepts of {topic}.",
                confidence=0.95,
            ),
            "heuristic",
        )

    lower = clean.lower()
    words = re.findall(r"\b[\w+#.-]+\b", clean)
    word_count = len(words)

    # 1. Detect technical misconceptions
    incorrect_statements: list[str] = []
    for pat, correction in _MISCONCEPTION_RULES:
        if pat.search(clean):
            incorrect_statements.append(correction)

    # Detect explicit "I don't know" / refusal signals
    if re.search(r"\b(i\s+don'?t\s+know|no\s+idea|not\s+sure|skip)\b", lower) and word_count < 18:
        return (
            AnswerEvaluationPayload(
                overall_score=15,
                technical_correctness=15,
                concept_coverage=10,
                practical_understanding=10,
                clarity=30,
                correct_concepts=[],
                missing_concepts=list(expected_concepts),
                incorrect_statements=[],
                feedback=f"Score 15/100: Candidate indicated uncertainty on {topic}. Review the expected concepts below before retrying.",
                improved_answer=f"Key points to cover for {topic}: {', '.join(expected_concepts) or 'core principles and trade-offs'}.",
                next_question_direction=f"Step down difficulty and test foundational understanding of {topic}.",
                confidence=0.9,
            ),
            "heuristic",
        )

    # 2. Concept coverage check
    correct_concepts: list[str] = []
    missing_concepts: list[str] = []
    for concept in expected_concepts:
        if _concept_matched(concept, lower):
            correct_concepts.append(concept)
        else:
            missing_concepts.append(concept)

    # Also check general technical substance tokens if expected_concepts is sparse
    total_expected = max(1, len(expected_concepts))
    coverage_ratio = len(correct_concepts) / total_expected if expected_concepts else min(1.0, word_count / 45.0)
    concept_score = _clamp(20 + coverage_ratio * 75)

    # 3. Practical understanding (examples, edge cases, trade-offs, metrics)
    practical_markers = (
        "for example", "in my project", "production", "trade-off", "tradeoff",
        "latency", "scale", "security", "expire", "retry", "error", "edge case",
        "cache", "index", "bottleneck", "benchmark", "test", "because",
    )
    practical_hits = sum(1 for m in practical_markers if m in lower)
    practical_score = _clamp(28 + min(4, practical_hits) * 14 + min(16, word_count * 0.25))

    # 4. Clarity (structure, length balance, sentence separation)
    sentences = [s for s in re.split(r"[.!?\n]+", clean) if len(s.strip().split()) >= 3]
    if word_count < 8:
        clarity_score = 32
    elif word_count < 20:
        clarity_score = 56
    else:
        clarity_score = _clamp(62 + min(4, len(sentences)) * 7 + (8 if word_count >= 35 else 0))

    # 5. Technical correctness (penalize misconceptions & ultra-short vague answers severely)
    if incorrect_statements:
        tech_score = _clamp(max(18, 45 - len(incorrect_statements) * 15))
        # Cap practical & overall when technically wrong
        practical_score = min(practical_score, 45)
    elif word_count < 8:
        tech_score = _clamp(25 + coverage_ratio * 25)
    else:
        tech_score = _clamp(42 + coverage_ratio * 48 + min(8, practical_hits * 3))

    overall = _clamp(
        weights.technical_correctness * tech_score
        + weights.concept_coverage * concept_score
        + weights.practical_understanding * practical_score
        + weights.clarity * clarity_score
    )
    if incorrect_statements:
        overall = min(overall, 42)

    # Build transparent feedback explaining why the candidate received this score
    reasons: list[str] = []
    if correct_concepts:
        reasons.append(f"Accurately covered: {', '.join(correct_concepts)}.")
    if missing_concepts:
        reasons.append(f"Missed key concepts: {', '.join(missing_concepts)}.")
    if incorrect_statements:
        reasons.append(f"Technical inaccuracies detected: {'; '.join(incorrect_statements)}")
    if word_count < 15:
        reasons.append("Response was too brief to demonstrate practical depth.")
    elif practical_hits >= 2:
        reasons.append("Demonstrated practical awareness with real implementation/trade-off reasoning.")

    feedback = f"Score {overall}/100. " + " ".join(reasons)
    improved = (
        f"Strong response structure for {topic}: explicitly explain {', '.join(expected_concepts[:4]) or 'core mechanics'}, "
        "illustrate with a concrete implementation or failure/edge case, and state the main engineering trade-off."
    )
    direction = (
        f"Probe deeper into production edge cases of {topic}."
        if overall >= 78
        else f"Follow up on {missing_concepts[0]} within {topic}."
        if missing_concepts
        else f"Transition to the next core competency."
    )

    return (
        AnswerEvaluationPayload(
            overall_score=overall,
            technical_correctness=tech_score,
            concept_coverage=concept_score,
            practical_understanding=practical_score,
            clarity=clarity_score,
            correct_concepts=correct_concepts,
            missing_concepts=missing_concepts,
            incorrect_statements=incorrect_statements,
            feedback=feedback.strip(),
            improved_answer=improved,
            next_question_direction=direction,
            confidence=0.82 if expected_concepts else 0.72,
        ),
        "heuristic",
    )


def evaluate_candidate_answer(
    *,
    target_role: str,
    question_text: str,
    topic: str,
    difficulty: str,
    expected_concepts: list[str],
    answer_text: str,
    weights: RubricWeights | None = None,
) -> tuple[AnswerEvaluationPayload, str]:
    """
    Evaluate an answer using Gemini (when configured) validated with deterministic
    checks, falling back cleanly to the deterministic rubric when Gemini is absent.
    """
    w = weights or RubricWeights()
    clean_answer = (answer_text or "").strip()

    # Empty or trivial answers are handled deterministically without wasting LLM tokens
    if len(clean_answer.split()) < 3:
        return _deterministic_rubric_evaluation(
            question_text=question_text,
            topic=topic,
            expected_concepts=expected_concepts,
            answer_text=clean_answer,
            weights=w,
        )

    prompt = build_evaluation_prompt(
        target_role=target_role,
        question_text=question_text,
        topic=topic,
        difficulty=difficulty,
        expected_concepts=expected_concepts,
        answer_text=clean_answer,
        rubric_weights=w.model_dump(),
    )
    gemini_eval = _evaluate_with_gemini(prompt)
    if gemini_eval is not None:
        # Apply deterministic misconception guardrail on top of Gemini output
        misconceptions = [
            msg for pat, msg in _MISCONCEPTION_RULES if pat.search(clean_answer)
        ]
        if misconceptions:
            combined_inc = list(dict.fromkeys(list(gemini_eval.incorrect_statements) + misconceptions))
            capped_tech = min(gemini_eval.technical_correctness, 40)
            reweighted = _clamp(
                w.technical_correctness * capped_tech
                + w.concept_coverage * gemini_eval.concept_coverage
                + w.practical_understanding * min(gemini_eval.practical_understanding, 50)
                + w.clarity * gemini_eval.clarity
            )
            gemini_eval = gemini_eval.model_copy(
                update={
                    "technical_correctness": capped_tech,
                    "overall_score": min(reweighted, 45),
                    "incorrect_statements": combined_inc,
                }
            )
        return gemini_eval, "gemini"

    return _deterministic_rubric_evaluation(
        question_text=question_text,
        topic=topic,
        expected_concepts=expected_concepts,
        answer_text=clean_answer,
        weights=w,
    )
