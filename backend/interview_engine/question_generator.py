"""
Resume-Aware & Adaptive Interview Question Generator.

Reuses the existing Gemini 2.5 Flash client when configured, validates structured JSON
via Pydantic, prevents duplicate questions, and falls back deterministically to
resume/project-grounded technical questions when Gemini is unavailable.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from google.genai import types

from logger import logger
from .prompts import QUESTION_JSON_SCHEMA, build_question_prompt
from .schemas import GeneratedQuestionPayload

# Shared topic question bank keyed by normalized technology/concept keyword
_TECH_BANK: dict[str, dict[str, list[tuple[str, list[str]]]]] = {
    "jwt": {
        "Beginner": [
            ("Explain how JWT authentication works in your application from login to protected route access.", ["header payload signature", "stateless verification", "authorization header", "secret key"]),
        ],
        "Intermediate": [
            ("What happens when a JWT access token expires, and how should your backend and client handle it?", ["401 unauthorized", "short-lived access token", "refresh token", "token re-issuance"]),
        ],
        "Advanced": [
            ("How would you implement refresh-token rotation securely to detect token theft or replay attacks?", ["one-time use refresh token", "token family revocation", "httpOnly cookie", "replay detection"]),
        ],
    },
    "node": {
        "Beginner": [
            ("How does Node.js handle asynchronous operations on a single-threaded event loop?", ["event loop", "non-blocking I/O", "callbacks/promises", "libuv thread pool"]),
        ],
        "Intermediate": [
            ("How do you structure middleware, error handling, and request validation in an Express/Node.js backend?", ["middleware chain", "centralized error handler", "next(err)", "schema validation"]),
        ],
        "Advanced": [
            ("How would you diagnose and fix an event-loop blocking bottleneck or memory leak in a production Node.js service?", ["CPU/heap profiling", "worker threads", "stream backpressure", "event loop lag"]),
        ],
    },
    "express": {
        "Beginner": [
            ("Explain how Express.js routing and middleware execute during an incoming HTTP request.", ["request-response cycle", "next()", "route handlers", "error middleware"]),
        ],
        "Intermediate": [
            ("How do you protect an Express.js API against common security threats like injection, XSS, and brute-force abuse?", ["rate limiting", "input sanitization", "helmet headers", "CORS policy"]),
        ],
        "Advanced": [
            ("How would you design zero-downtime graceful shutdown and request tracing in Express microservices?", ["SIGTERM handling", "drain in-flight requests", "correlation IDs", "health probes"]),
        ],
    },
    "mongodb": {
        "Beginner": [
            ("When would you embed subdocuments versus reference separate collections in MongoDB?", ["embedding vs referencing", "document size limit", "read patterns", "data duplication"]),
        ],
        "Intermediate": [
            ("How do compound indexes and the ESR (Equality, Sort, Range) rule affect MongoDB query performance?", ["compound index order", "ESR rule", "explain() plan", "collection scan avoidance"]),
        ],
        "Advanced": [
            ("How do MongoDB transactions, write concerns, and sharding keys impact consistency and horizontal scale?", ["replica set transactions", "shard key cardinality", "write concern", "hotspots"]),
        ],
    },
    "python": {
        "Beginner": [
            ("Explain the difference between mutable and immutable types in Python and why it matters for function defaults.", ["list vs tuple", "default argument trap", "object references", "memory identity"]),
        ],
        "Intermediate": [
            ("How do Python decorators, generators, and context managers work under the hood?", ["__enter__/__exit__", "yield lazy evaluation", "wrapper functions", "resource cleanup"]),
        ],
        "Advanced": [
            ("How does Python's GIL affect CPU-bound vs I/O-bound workloads, and when do you choose asyncio vs multiprocessing?", ["GIL release on I/O", "asyncio event loop", "multiprocessing", "CPU-bound parallelism"]),
        ],
    },
    "fastapi": {
        "Beginner": [
            ("How does FastAPI use Pydantic models and type hints for automatic request validation and OpenAPI docs?", ["BaseModel validation", "422 error responses", "dependency injection", "type annotations"]),
        ],
        "Intermediate": [
            ("When should you use `async def` versus `def` path operations in FastAPI, and what happens if you run blocking I/O in `async def`?", ["event loop blocking", "anyio threadpool", "async drivers", "concurrency"]),
        ],
        "Advanced": [
            ("How would you architect FastAPI background tasks, dependency overrides for testing, and rate limiting at scale?", ["Depends overrides", "worker queues", "lifespan events", "Redis rate limiter"]),
        ],
    },
    "react": {
        "Beginner": [
            ("Explain how React state updates, props, and `useEffect` dependencies control component re-renders.", ["state immutability", "unidirectional data flow", "dependency array", "cleanup function"]),
        ],
        "Intermediate": [
            ("How do you diagnose unnecessary React re-renders and decide when to use `useMemo`, `useCallback`, or state colocation?", ["reconciliation", "referential equality", "state colocation", "profiler"]),
        ],
        "Advanced": [
            ("How would you design optimistic UI updates, race-condition-safe data fetching, and code splitting in a large React app?", ["AbortController", "stale closure prevention", "React.lazy/Suspense", "cache invalidation"]),
        ],
    },
    "sql": {
        "Beginner": [
            ("Explain the difference between INNER JOIN, LEFT JOIN, and GROUP BY with HAVING in SQL.", ["join semantics", "NULL preservation", "WHERE vs HAVING", "aggregation"]),
        ],
        "Intermediate": [
            ("How do B-Tree indexes speed up SELECT queries, and what trade-offs do they introduce on writes?", ["B-Tree lookup", "write amplification", "index selectivity", "EXPLAIN ANALYZE"]),
        ],
        "Advanced": [
            ("Explain database isolation levels (Read Committed, Repeatable Read, Serializable) and how they prevent dirty or phantom reads.", ["ACID isolation", "MVCC snapshots", "phantom reads", "deadlock handling"]),
        ],
    },
    "docker": {
        "Beginner": [
            ("What is the difference between a Docker image, a container, and a multi-stage Dockerfile?", ["immutable image layers", "container isolation", "multi-stage build", "smaller image size"]),
        ],
        "Intermediate": [
            ("How do you optimize Docker build caching and secure containers for production?", ["layer ordering", "non-root user", ".dockerignore", "minimal base image"]),
        ],
        "Advanced": [
            ("How do container namespaces, cgroups, healthchecks, and orchestrator liveness/readiness probes work together?", ["namespaces & cgroups", "resource limits", "readiness vs liveness", "graceful termination"]),
        ],
    },
    "system design": {
        "Beginner": [
            ("How would you design a URL shortener or rate-limited API service for 10,000 users?", ["hashing/ID generation", "database schema", "caching layer", "HTTP redirects"]),
        ],
        "Intermediate": [
            ("How would you design a scalable notification and job-application tracking pipeline with retries and idempotency?", ["message queue", "idempotency key", "dead-letter queue", "database indexing"]),
        ],
        "Advanced": [
            ("How would you architect a multi-region, fault-tolerant API platform handling 50k RPS with caching, backpressure, and observability?", ["CDN/edge caching", "consistent hashing", "circuit breaker", "distributed tracing"]),
        ],
    },
}


def _strip_json(raw: str) -> str:
    txt = (raw or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _is_duplicate_question(candidate_text: str, asked_questions: list[str]) -> bool:
    cand_norm = re.sub(r"[^a-z0-9\s]", "", candidate_text.lower()).strip()
    cand_tokens = set(cand_norm.split())
    if not cand_tokens:
        return True
    for prev in asked_questions:
        prev_norm = re.sub(r"[^a-z0-9\s]", "", prev.lower()).strip()
        if cand_norm == prev_norm:
            return True
        prev_tokens = set(prev_norm.split())
        if prev_tokens:
            overlap = len(cand_tokens & prev_tokens) / max(1, len(cand_tokens | prev_tokens))
            if overlap >= 0.78:
                return True
    return False


def _get_shared_genai_client() -> Any | None:
    """Reuse the initialized Gemini client from main.py when available."""
    try:
        import main
        return getattr(main, "_genai_client", None)
    except Exception:
        return None


def _generate_with_gemini(prompt: str) -> GeneratedQuestionPayload | None:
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
                response_json_schema=QUESTION_JSON_SCHEMA,
                temperature=0.35,
            ),
        )
        parsed = json.loads(_strip_json(response.text or ""))
        return GeneratedQuestionPayload.model_validate(parsed)
    except Exception as exc:
        logger.warning(f"[InterviewQGen] Gemini generation failed ({type(exc).__name__}: {exc}); falling back to deterministic generator.")
        return None


def _deterministic_fallback_question(
    *,
    target_role: str,
    interview_type: str,
    difficulty: str,
    topic: str,
    resume_context: dict[str, Any],
    asked_questions: list[str],
    is_followup: bool = False,
    last_qa: dict[str, Any] | None = None,
) -> GeneratedQuestionPayload:
    projects = resume_context.get("projects") or []
    skills = resume_context.get("matched_skills") or []
    topic_low = topic.lower()

    # 1. Context-aware adaptive follow-up if requested
    if is_followup and last_qa:
        prev_score = int(last_qa.get("overall_score") or 60)
        missing = last_qa.get("missing_concepts") or []
        prev_topic = last_qa.get("topic") or topic
        if prev_score >= 78:
            candidates = [
                (
                    f"Good foundation on {prev_topic}. Taking that further: how would you handle edge cases, failure recovery, or security hardening for {prev_topic} in production?",
                    ["edge-case handling", "failure recovery", "security trade-offs", "observability"],
                ),
                (
                    f"If traffic on your {prev_topic} implementation increased 10x overnight, what would bottleneck first and how would you redesign it?",
                    ["bottleneck identification", "horizontal scaling", "caching/indexing", "trade-offs"],
                ),
            ]
        elif missing:
            target_missing = ", ".join(missing[:2])
            candidates = [
                (
                    f"Let's clarify one key piece of {prev_topic}: how do {target_missing} fit into this workflow, and what happens if they are omitted?",
                    list(missing[:3]) + ["practical impact"],
                ),
                (
                    f"Can you walk through a concrete example of {prev_topic} specifically addressing {missing[0]}?",
                    [missing[0], "step-by-step execution", "edge case"],
                ),
            ]
        else:
            candidates = [
                (
                    f"Could you give a real example from your work or projects showing how you applied {prev_topic} and measured the outcome?",
                    ["real implementation", "trade-offs", "measurable outcome"],
                ),
            ]

        for q_text, concepts in candidates:
            if not _is_duplicate_question(q_text, asked_questions):
                return GeneratedQuestionPayload(
                    question_text=q_text,
                    topic=prev_topic,
                    difficulty=difficulty if difficulty in ("Beginner", "Intermediate", "Advanced") else "Intermediate",
                    question_type="followup",
                    expected_concepts=concepts,
                    related_resume_evidence=f"Follow-up on {prev_topic}",
                )

    # 2. Project-based question grounded strictly in resume projects (no invention)
    if (
        interview_type == "Project-Based Interview" or "project" in topic_low
    ) and projects:
        for proj_line in projects:
            proj_title = proj_line.split(":")[0].strip()[:90]
            q_candidates = [
                (
                    f"Walk me through the architecture of your resume project '{proj_title}'. What technical trade-offs did you make and why?",
                    ["architecture overview", "technology choice justification", "trade-offs", "bottlenecks or improvements"],
                ),
                (
                    f"In your project '{proj_title}', how did you handle data validation, error recovery, and performance testing?",
                    ["input validation", "error handling", "performance measurement", "testing strategy"],
                ),
                (
                    f"If you had two more weeks to scale '{proj_title}' for production users, what would you refactor first?",
                    ["scalability bottleneck", "refactoring plan", "monitoring/logging", "security"],
                ),
            ]
            for q_text, concepts in q_candidates:
                if not _is_duplicate_question(q_text, asked_questions):
                    return GeneratedQuestionPayload(
                        question_text=q_text,
                        topic="Project Explanation",
                        difficulty=difficulty if difficulty in ("Beginner", "Intermediate", "Advanced") else "Intermediate",
                        question_type="project",
                        expected_concepts=concepts,
                        related_resume_evidence=f"Project listed on resume: {proj_title}",
                    )

    # 3. HR / Behavioral question
    if interview_type == "HR Interview" or "behavioral" in topic_low or "ownership" in topic_low or "collaboration" in topic_low or "background" in topic_low or "goals" in topic_low:
        hr_pool = [
            (
                f"Tell me about a challenging bug or deadline you faced in your {projects[0].split(':')[0] if projects else 'recent'} work, and how you resolved it.",
                ["STAR structure", "root cause analysis", "collaboration", "measurable outcome"],
            ),
            (
                f"Why are you targeting the {target_role} role, and which of your strengths ({', '.join(skills[:3]) or 'technical skills'}) make you ready for it?",
                ["role motivation", "evidenced strengths", "growth mindset", "company alignment"],
            ),
            (
                "Describe a time you received critical technical feedback or disagreed on an implementation approach. How did you handle it?",
                ["active listening", "objective trade-offs", "team alignment", "resolution"],
            ),
            (
                "How do you prioritize tasks when multiple features or urgent fixes compete for your time?",
                ["impact vs urgency", "stakeholder communication", "risk mitigation", "delivery"],
            ),
        ]
        for q_text, concepts in hr_pool:
            if not _is_duplicate_question(q_text, asked_questions):
                return GeneratedQuestionPayload(
                    question_text=q_text,
                    topic=topic,
                    difficulty=difficulty if difficulty in ("Beginner", "Intermediate", "Advanced") else "Beginner",
                    question_type="hr",
                    expected_concepts=concepts,
                    related_resume_evidence=f"Role alignment: {target_role}",
                )

    # 4. Technology-specific lookup from _TECH_BANK
    matched_bank_key = None
    for key in _TECH_BANK:
        if key in topic_low or any(key in s.lower() for s in [topic]):
            matched_bank_key = key
            break

    if matched_bank_key:
        bank_for_tech = _TECH_BANK[matched_bank_key]
        diff_order = [difficulty] + [d for d in ("Intermediate", "Beginner", "Advanced") if d != difficulty]
        for d_lvl in diff_order:
            for q_text, concepts in bank_for_tech.get(d_lvl, []):
                if not _is_duplicate_question(q_text, asked_questions):
                    evidence = (
                        f"Skill evidenced on resume: {topic}"
                        if any(topic_low in s.lower() or s.lower() in topic_low for s in skills)
                        else f"Core {target_role} competency"
                    )
                    return GeneratedQuestionPayload(
                        question_text=q_text,
                        topic=topic,
                        difficulty=d_lvl,  # type: ignore[arg-type]
                        question_type="coding_concept" if interview_type == "Coding Interview" else "technical",
                        expected_concepts=concepts,
                        related_resume_evidence=evidence,
                    )

    # 5. Generic role/topic templates parameterized by difficulty & resume evidence
    generic_variants = [
        (
            f"[{difficulty}] In the context of {target_role}, explain the core architecture, common pitfalls, and best practices when working with {topic}.",
            [f"{topic} core principles", "common pitfalls", "real-world trade-offs", "testing & debugging"],
        ),
        (
            f"[{difficulty}] How would you debug a production failure involving {topic} in a {target_role} system, step by step?",
            ["reproduction & logs", "root cause isolation", "mitigation/rollback", "preventive safeguard"],
        ),
        (
            f"[{difficulty}] Compare two design approaches for implementing {topic} cleanly in a team codebase—when would you pick each?",
            ["approach comparison", "maintainability", "performance trade-offs", "concrete example"],
        ),
    ]
    for q_text, concepts in generic_variants:
        if not _is_duplicate_question(q_text, asked_questions):
            return GeneratedQuestionPayload(
                question_text=q_text,
                topic=topic,
                difficulty=difficulty if difficulty in ("Beginner", "Intermediate", "Advanced") else "Intermediate",
                question_type="coding_concept" if interview_type == "Coding Interview" else "technical",
                expected_concepts=concepts,
                related_resume_evidence=(
                    f"Resume & JD focus: {topic}"
                    if skills
                    else f"Target role requirement: {target_role}"
                ),
            )

    # Final unique fallback guaranteeing zero infinite loops
    idx = len(asked_questions) + 1
    return GeneratedQuestionPayload(
        question_text=f"Question #{idx}: Describe a practical production scenario for {target_role} involving {topic}, including edge cases and verification.",
        topic=topic,
        difficulty=difficulty if difficulty in ("Beginner", "Intermediate", "Advanced") else "Intermediate",
        question_type="technical",
        expected_concepts=[f"{topic} fundamentals", "edge cases", "verification"],
        related_resume_evidence=f"Target role: {target_role}",
    )


def generate_interview_question(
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
) -> GeneratedQuestionPayload:
    """Generate a non-duplicate, resume-aware interview question using Gemini with deterministic fallback."""
    prompt = build_question_prompt(
        target_role=target_role,
        interview_type=interview_type,
        difficulty=difficulty,
        topic=topic,
        resume_context=resume_context,
        job_description=job_description,
        asked_questions=asked_questions,
        is_followup=is_followup,
        last_qa=last_qa,
        followup_direction=followup_direction,
    )

    gemini_q = _generate_with_gemini(prompt)
    if gemini_q is not None and not _is_duplicate_question(gemini_q.question_text, asked_questions):
        return gemini_q

    return _deterministic_fallback_question(
        target_role=target_role,
        interview_type=interview_type,
        difficulty=difficulty,
        topic=topic,
        resume_context=resume_context,
        asked_questions=asked_questions,
        is_followup=is_followup,
        last_qa=last_qa,
    )
