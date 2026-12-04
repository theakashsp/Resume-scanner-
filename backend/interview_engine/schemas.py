from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


InterviewTypeLiteral = Literal[
    "HR Interview",
    "Technical Interview",
    "Project-Based Interview",
    "Coding Interview",
    "Complete Mock Interview",
]

DifficultyLiteral = Literal[
    "Beginner",
    "Intermediate",
    "Advanced",
    "Adaptive",
]

ActiveDifficultyLiteral = Literal["Beginner", "Intermediate", "Advanced"]


class RubricWeights(BaseModel):
    technical_correctness: float = Field(default=0.40, ge=0.0, le=1.0)
    concept_coverage: float = Field(default=0.25, ge=0.0, le=1.0)
    practical_understanding: float = Field(default=0.20, ge=0.0, le=1.0)
    clarity: float = Field(default=0.15, ge=0.0, le=1.0)


class ResumeContextInput(BaseModel):
    resume_id: str | None = None
    candidate_name: str = ""
    detected_domain: str = "Information Technology"
    predicted_role: str = ""
    ats_score: int = 0
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    experience_years: float = 0.0
    seniority: str = "Entry-Level / Fresher"
    resume_excerpt: str = ""


class CreateInterviewRequest(BaseModel):
    target_role: str = Field(..., min_length=2, max_length=120)
    interview_type: InterviewTypeLiteral = "Technical Interview"
    difficulty: DifficultyLiteral = "Adaptive"
    duration_minutes: int = Field(default=30)
    mode: Literal["text", "voice"] = "text"
    job_description: str | None = Field(default=None, max_length=12000)
    resume_id: str | None = None
    resume_context: ResumeContextInput | None = None

    @field_validator("target_role")
    @classmethod
    def _clean_role(cls, v: str) -> str:
        clean = " ".join(v.split())
        if len(clean) < 2:
            raise ValueError("Target role must be at least 2 characters.")
        return clean

    @field_validator("duration_minutes")
    @classmethod
    def _validate_duration(cls, v: int) -> int:
        if v not in (15, 30, 45, 60):
            raise ValueError("Duration must be 15, 30, 45, or 60 minutes.")
        return v


class NextQuestionRequest(BaseModel):
    force_new_topic: bool = False


class SubmitAnswerRequest(BaseModel):
    question_id: str = Field(..., min_length=1, max_length=100)
    answer_text: str = Field(..., max_length=10000)
    response_duration_seconds: int = Field(default=0, ge=0, le=3600)

    @field_validator("answer_text")
    @classmethod
    def _clean_answer(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Answer cannot be empty. Please provide your response before submitting.")
        return cleaned


class GeneratedQuestionPayload(BaseModel):
    question_text: str = Field(..., min_length=10)
    topic: str = Field(..., min_length=2)
    difficulty: ActiveDifficultyLiteral
    question_type: Literal["technical", "project", "hr", "coding_concept", "followup"] = "technical"
    expected_concepts: list[str] = Field(default_factory=list)
    related_resume_evidence: str = ""


class AnswerEvaluationPayload(BaseModel):
    overall_score: int = Field(..., ge=0, le=100)
    technical_correctness: int = Field(..., ge=0, le=100)
    concept_coverage: int = Field(..., ge=0, le=100)
    practical_understanding: int = Field(..., ge=0, le=100)
    clarity: int = Field(..., ge=0, le=100)
    correct_concepts: list[str] = Field(default_factory=list)
    missing_concepts: list[str] = Field(default_factory=list)
    incorrect_statements: list[str] = Field(default_factory=list)
    feedback: str = ""
    improved_answer: str = ""
    next_question_direction: str = ""
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class QuestionRecordOut(BaseModel):
    question_id: str
    session_id: str
    question_number: int
    question_text: str
    topic: str
    difficulty: ActiveDifficultyLiteral
    question_type: str
    expected_concepts: list[str] = Field(default_factory=list)
    related_resume_evidence: str = ""
    is_followup: bool = False
    created_at: float


class AnswerEvaluationOut(AnswerEvaluationPayload):
    evaluation_id: str
    answer_id: str
    question_id: str
    rubric_weights: dict[str, float] = Field(default_factory=dict)
    evaluation_source: str = "heuristic"


class InterviewSessionOut(BaseModel):
    session_id: str
    user_id: str
    resume_id: str | None = None
    target_role: str
    job_description: str = ""
    interview_type: str
    difficulty: str
    current_difficulty: ActiveDifficultyLiteral
    duration: int
    mode: str = "text"
    status: str
    max_questions: int
    questions_asked_count: int
    answers_submitted_count: int
    topics_covered: list[str] = Field(default_factory=list)
    created_at: float
    expires_at: float
    completed_at: float | None = None


class SubmitAnswerResponse(BaseModel):
    session: InterviewSessionOut
    evaluation: AnswerEvaluationOut
    session_completed: bool = False
    next_question: QuestionRecordOut | None = None


class InterviewReportOut(BaseModel):
    session: InterviewSessionOut
    overall_score: int
    dimension_averages: dict[str, int]
    strong_topics: list[str] = Field(default_factory=list)
    weak_topics: list[str] = Field(default_factory=list)
    missed_concepts: list[str] = Field(default_factory=list)
    incorrect_statements: list[str] = Field(default_factory=list)
    practice_recommendations: list[str] = Field(default_factory=list)
    transcript: list[dict[str, Any]] = Field(default_factory=list)


class TopicPerformanceItem(BaseModel):
    topic: str
    average_score: int
    attempts: int
    last_score: int


class CandidateInterviewProfileOut(BaseModel):
    user_id: str
    total_sessions: int = 0
    completed_sessions: int = 0
    total_questions_answered: int = 0
    overall_average_score: int = 0
    topic_performance: list[TopicPerformanceItem] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    recurring_weaknesses: list[str] = Field(default_factory=list)
    frequently_missed_concepts: list[str] = Field(default_factory=list)
    repeated_mistakes: list[str] = Field(default_factory=list)
    practice_recommendations: list[str] = Field(default_factory=list)
    improvement_history: list[dict[str, Any]] = Field(default_factory=list)
    updated_at: float = 0.0
