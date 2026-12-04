"""
Cross-Session Interview Performance Analyzer & Report Builder.

Computes objective topic-wise performance, strengths, recurring weaknesses,
frequently missed concepts, repeated mistakes, and targeted practice
recommendations exclusively from real persisted evaluation records.
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
from typing import Any


def _avg(values: list[int | float]) -> int:
    if not values:
        return 0
    return round(sum(values) / len(values))


def build_session_report(
    *,
    session: dict[str, Any],
    questions: list[dict[str, Any]],
    answers: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build a structured report for one interview session from persisted records."""
    ans_by_qid = {a["question_id"]: a for a in answers if a.get("question_id")}
    eval_by_aid = {e["answer_id"]: e for e in evaluations if e.get("answer_id")}
    eval_by_qid = {e["question_id"]: e for e in evaluations if e.get("question_id")}

    transcript: list[dict[str, Any]] = []
    topic_scores: dict[str, list[int]] = defaultdict(list)
    missed_counter: Counter[str] = Counter()
    incorrect_list: list[str] = []

    overall_vals: list[int] = []
    tech_vals: list[int] = []
    concept_vals: list[int] = []
    practical_vals: list[int] = []
    clarity_vals: list[int] = []

    for q in questions:
        qid = q["question_id"]
        ans = ans_by_qid.get(qid)
        ev = (eval_by_aid.get(ans["answer_id"]) if ans else None) or eval_by_qid.get(qid)
        topic = q.get("topic") or "General"

        if ev:
            ov = int(ev.get("overall_score") or 0)
            overall_vals.append(ov)
            tech_vals.append(int(ev.get("technical_correctness") or 0))
            concept_vals.append(int(ev.get("concept_coverage") or 0))
            practical_vals.append(int(ev.get("practical_understanding") or 0))
            clarity_vals.append(int(ev.get("clarity") or 0))
            topic_scores[topic].append(ov)
            for mc in ev.get("missing_concepts") or []:
                missed_counter[str(mc)] += 1
            for inc in ev.get("incorrect_statements") or []:
                if inc and inc not in incorrect_list:
                    incorrect_list.append(str(inc))

        transcript.append({
            "question_id": qid,
            "question_number": q.get("question_number", 1),
            "question_text": q.get("question_text", ""),
            "topic": topic,
            "difficulty": q.get("difficulty", "Intermediate"),
            "is_followup": bool(q.get("is_followup", False)),
            "answer_text": ans.get("answer_text") if ans else None,
            "response_duration": ans.get("response_duration", 0) if ans else 0,
            "evaluation": ev,
        })

    strong_topics = [t for t, sc in topic_scores.items() if _avg(sc) >= 75]
    weak_topics = [t for t, sc in topic_scores.items() if _avg(sc) < 65]
    missed_concepts = [mc for mc, _ in missed_counter.most_common(8)]

    practice_recs: list[str] = []
    for wt in weak_topics[:3]:
        practice_recs.append(
            f"Review core fundamentals and practical trade-offs for {wt} (current session avg: {_avg(topic_scores[wt])}%)."
        )
    if missed_concepts:
        practice_recs.append(
            f"Practice explaining these missed concepts clearly with examples: {', '.join(missed_concepts[:4])}."
        )
    if incorrect_list:
        practice_recs.append(
            "Verify technical accuracy on flagged misconceptions before your next mock interview."
        )
    if not practice_recs and overall_vals:
        practice_recs.append(
            f"Strong overall performance ({_avg(overall_vals)}%). Try stepping up to Advanced difficulty or System Design rounds."
        )

    return {
        "session": session,
        "overall_score": _avg(overall_vals),
        "dimension_averages": {
            "technical_correctness": _avg(tech_vals),
            "concept_coverage": _avg(concept_vals),
            "practical_understanding": _avg(practical_vals),
            "clarity": _avg(clarity_vals),
        },
        "strong_topics": strong_topics,
        "weak_topics": weak_topics,
        "missed_concepts": missed_concepts,
        "incorrect_statements": incorrect_list[:6],
        "practice_recommendations": practice_recs,
        "transcript": transcript,
    }


def compute_candidate_profile(
    *,
    user_id: str,
    sessions: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute cross-session performance profile strictly from real evaluation history."""
    topic_scores: dict[str, list[int]] = defaultdict(list)
    topic_last: dict[str, int] = {}
    missed_counter: Counter[str] = Counter()
    mistake_counter: Counter[str] = Counter()
    evals_by_session: dict[str, list[int]] = defaultdict(list)

    sorted_evals = sorted(evaluations, key=lambda e: float(e.get("created_at") or 0))
    for ev in sorted_evals:
        topic = str(ev.get("topic") or "General").strip()
        score = int(ev.get("overall_score") or 0)
        topic_scores[topic].append(score)
        topic_last[topic] = score
        if ev.get("session_id"):
            evals_by_session[str(ev["session_id"])].append(score)

        for mc in ev.get("missing_concepts") or []:
            missed_counter[str(mc)] += 1
        for inc in ev.get("incorrect_statements") or []:
            mistake_counter[str(inc)] += 1

    topic_performance: list[dict[str, Any]] = []
    for topic, scores in sorted(topic_scores.items(), key=lambda kv: _avg(kv[1]), reverse=True):
        topic_performance.append({
            "topic": topic,
            "average_score": _avg(scores),
            "attempts": len(scores),
            "last_score": topic_last.get(topic, _avg(scores)),
        })

    strengths = [item["topic"] for item in topic_performance if item["average_score"] >= 75]
    recurring_weaknesses = [item["topic"] for item in topic_performance if item["average_score"] < 65]
    frequently_missed = [mc for mc, _ in missed_counter.most_common(8)]
    repeated_mistakes = [m for m, cnt in mistake_counter.most_common(5) if cnt >= 1]

    all_scores = [int(ev.get("overall_score") or 0) for ev in sorted_evals]
    improvement_history: list[dict[str, Any]] = []
    for sess in sorted(sessions, key=lambda s: float(s.get("created_at") or 0)):
        sid = str(sess.get("session_id"))
        sess_scores = evals_by_session.get(sid) or []
        if sess_scores:
            improvement_history.append({
                "session_id": sid,
                "target_role": sess.get("target_role", ""),
                "interview_type": sess.get("interview_type", ""),
                "score": _avg(sess_scores),
                "questions_answered": len(sess_scores),
                "created_at": sess.get("created_at", 0),
                "status": sess.get("status", "active"),
            })

    practice_recommendations: list[str] = []
    for weak in recurring_weaknesses[:3]:
        practice_recommendations.append(
            f"Schedule a targeted {weak} practice round to raise your average above 75%."
        )
    if frequently_missed:
        practice_recommendations.append(
            f"Focus revision on frequently missed concepts: {', '.join(frequently_missed[:4])}."
        )
    if repeated_mistakes:
        practice_recommendations.append(
            f"Address recurring technical misconception: {repeated_mistakes[0]}"
        )
    if not practice_recommendations and all_scores:
        practice_recommendations.append(
            "Consistent accuracy across covered topics. Challenge yourself with Advanced or Complete Mock interviews."
        )

    completed_count = sum(1 for s in sessions if s.get("status") == "completed")
    return {
        "user_id": user_id,
        "total_sessions": len(sessions),
        "completed_sessions": completed_count,
        "total_questions_answered": len(sorted_evals),
        "overall_average_score": _avg(all_scores),
        "topic_performance": topic_performance,
        "strengths": strengths,
        "recurring_weaknesses": recurring_weaknesses,
        "frequently_missed_concepts": frequently_missed,
        "repeated_mistakes": repeated_mistakes,
        "practice_recommendations": practice_recommendations,
        "improvement_history": improvement_history,
        "updated_at": time.time(),
    }
