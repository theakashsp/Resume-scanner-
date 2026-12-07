"""Pydantic v2 schemas for the Company Application Confirmation & Application Report System."""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

ApplicationMethodLiteral = Literal[
    "greenhouse_api",
    "lever_api",
    "external_portal",
    "manual_submitted",
]

ConfirmationStatusLiteral = Literal[
    "Company Confirmed",
    "Pending External Confirmation",
    "Confirmation unavailable",
]

ApplicationStatusLiteral = Literal[
    "Pending External Completion",
    "Submitted",
    "Company Acknowledged",
    "Interview Scheduled",
    "Offer Received",
    "Rejected",
    "Withdrawn",
]


class SubmitApplicationRequest(BaseModel):
    job_id: str = Field(default="", max_length=160)
    company: str = Field(..., min_length=1, max_length=200)
    job_title: str = Field(..., min_length=1, max_length=200)
    job_description_reference: str = Field(default="", max_length=5000)
    job_location: str = Field(default="India", max_length=160)
    salary_range: str = Field(default="Competitive CTC", max_length=120)
    employment_type: str = Field(default="Full-time", max_length=80)
    apply_url: str = Field(default="", max_length=1000)
    portal_name: str = Field(default="Official Career Portal", max_length=120)

    application_method: ApplicationMethodLiteral = "external_portal"
    ats_provider: str = Field(default="", max_length=60)
    greenhouse_board_token: str = Field(default="", max_length=120)
    greenhouse_job_id: str = Field(default="", max_length=120)
    lever_site: str = Field(default="", max_length=120)
    lever_posting_id: str = Field(default="", max_length=120)

    candidate_name: str = Field(..., min_length=1, max_length=160)
    candidate_email: str = Field(default="", max_length=200)
    candidate_phone: str = Field(default="", max_length=60)
    resume_id: str | None = Field(default=None, max_length=100)
    resume_reference: str = Field(default="Uploaded Resume", max_length=250)
    ats_score: int = Field(default=0, ge=0, le=100)
    cover_note: str = Field(default="", max_length=5000)
    candidate_marked_submitted: bool = False

    @field_validator("company", "job_title", "candidate_name")
    @classmethod
    def _strip_required(cls, v: str) -> str:
        clean = " ".join(str(v or "").split()).strip()
        if not clean:
            raise ValueError("Field cannot be empty.")
        return clean

    @field_validator("apply_url")
    @classmethod
    def _validate_url(cls, v: str) -> str:
        clean = str(v or "").strip()
        if clean and not clean.startswith(("http://", "https://")):
            raise ValueError("apply_url must begin with http:// or https://")
        return clean


class MarkExternalSubmittedRequest(BaseModel):
    notes: str = Field(default="", max_length=1000)
    external_submission_date: str | None = Field(default=None, max_length=60)


class ApplicationAuditEntry(BaseModel):
    timestamp: float
    action: str
    actor: str
    detail: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ApplicationRecordOut(BaseModel):
    id: str
    userId: str
    jobId: str
    company: str
    jobTitle: str
    jobDescriptionReference: str = ""
    jobLocation: str = "India"
    salaryRange: str = "Competitive CTC"
    employmentType: str = "Full-time"
    applyUrl: str = ""
    portalName: str = "Official Career Portal"
    candidateName: str = ""
    candidateEmail: str = ""
    atsScore: int = 0

    applicationMethod: ApplicationMethodLiteral
    applicationStatus: ApplicationStatusLiteral
    confirmationStatus: ConfirmationStatusLiteral
    submissionReference: str
    providerApplicationId: str | None = None
    confirmationSource: str = "None (External portal — no company ATS API confirmation)"
    confirmationTimestamp: float | None = None
    companyAcknowledgement: str | None = None
    recruiterStatus: str = "Confirmation unavailable"
    emailNotificationStatus: str = "not_configured"
    resumeReference: str = "Uploaded Resume"
    resumeId: str | None = None

    createdAt: float
    updatedAt: float
    auditLogs: list[dict[str, Any]] = Field(default_factory=list)
