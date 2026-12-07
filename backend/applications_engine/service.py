"""
Core Business Service for Company Application Confirmation,
Authorized ATS Submission, Webhook Verification, Audit Logging, & Reports.
"""
from __future__ import annotations

import threading
import time
import uuid
from collections import deque
from typing import Any

from fastapi import HTTPException

import firebase_service
from interview_engine.firestore_repository import repository as interview_repo
from .ats_integrations import (
    get_provider_capabilities,
    submit_to_greenhouse,
    submit_to_lever,
    verify_greenhouse_signature,
    verify_lever_signature,
)
from .email_notifier import send_candidate_notification
from .firestore_repository import ApplicationRepository, build_job_id, repository
from .pdf_report import render_application_confirmation_pdf
from .schemas import MarkExternalSubmittedRequest, SubmitApplicationRequest

_RATE_LOCK = threading.Lock()
_USER_ACTION_TIMES: dict[str, deque[float]] = {}
_RATE_WINDOW_SEC = 60.0
_MAX_ACTIONS_PER_WINDOW = 30


def _enforce_rate_limit(user_id: str) -> None:
    now = time.time()
    with _RATE_LOCK:
        dq = _USER_ACTION_TIMES.setdefault(user_id, deque())
        while dq and now - dq[0] > _RATE_WINDOW_SEC:
            dq.popleft()
        if len(dq) >= _MAX_ACTIONS_PER_WINDOW:
            raise HTTPException(
                status_code=429,
                detail="Too many application requests. Please wait a moment and try again.",
            )
        dq.append(now)


class ApplicationService:
    def __init__(self, repo: ApplicationRepository = repository) -> None:
        self.repo = repo

    def get_capabilities(self) -> dict[str, Any]:
        return get_provider_capabilities()

    def _require_owned_application(self, app_id: str, user_id: str) -> dict[str, Any]:
        rec = self.repo.get_application(app_id, user_id)
        if rec is not None:
            return rec
        raw = self.repo.get_raw_application_any_user(app_id)
        if raw is not None:
            raise HTTPException(status_code=403, detail="You do not have access to this application record.")
        raise HTTPException(status_code=404, detail="Application record not found.")

    def _validate_resume_reference(self, user_id: str, resume_id: str | None) -> tuple[str | None, str]:
        if not resume_id:
            return None, ""
        ctx = interview_repo.get_resume_context(resume_id, user_id)
        if ctx is None:
            raise HTTPException(status_code=404, detail="Referenced resume_id was not found for your account.")
        obj_key = ctx.get("storage_object_key")
        signed_url = ""
        if obj_key and firebase_service.is_storage_enabled():
            signed_url = firebase_service.generate_presigned_download_url(str(obj_key), expiration_sec=900) or ""
        return ctx.get("resume_id"), signed_url

    def submit_application(
        self,
        *,
        user_id: str,
        auth_user: dict[str, Any],
        req: SubmitApplicationRequest,
    ) -> dict[str, Any]:
        _enforce_rate_limit(user_id)
        now = time.time()
        job_id = build_job_id(req.company, req.job_title, req.job_id)

        # Prevent duplicate applications per candidate + role
        existing = self.repo.find_duplicate(user_id, req.company, req.job_title, req.job_id)
        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail=f"You already have a tracked application for {req.job_title} at {req.company} (Ref: {existing.get('submissionReference')}).",
            )

        verified_resume_id, resume_signed_url = self._validate_resume_reference(user_id, req.resume_id)
        candidate_email = user_id  # Bind strictly to authenticated candidate's registered email
        candidate_name = req.candidate_name or auth_user.get("name") or "Candidate"

        submission_ref = f"RA-{uuid.uuid4().hex[:10].upper()}"
        app_id = f"app_{uuid.uuid4().hex[:14]}"

        provider_app_id: str | None = None
        confirmation_status = "Confirmation unavailable"
        confirmation_source = "None (External portal — no company ATS confirmation API)"
        confirmation_ts: float | None = None
        company_ack: str | None = None
        app_status = "Submitted" if req.candidate_marked_submitted else "Pending External Completion"
        recruiter_status = "Confirmation unavailable"

        if req.application_method == "greenhouse_api":
            gh_res = submit_to_greenhouse(
                board_token=req.greenhouse_board_token,
                job_id=req.greenhouse_job_id,
                candidate_name=candidate_name,
                candidate_email=candidate_email,
                candidate_phone=req.candidate_phone,
                cover_note=req.cover_note,
                resume_url=resume_signed_url,
            )
            if not gh_res.get("confirmed"):
                raise HTTPException(
                    status_code=400,
                    detail=gh_res.get("reason") or "Greenhouse ATS submission was not confirmed.",
                )
            provider_app_id = gh_res["provider_application_id"]
            confirmation_status = "Company Confirmed"
            confirmation_source = gh_res["confirmation_source"]
            confirmation_ts = now
            company_ack = gh_res["acknowledgement"]
            app_status = "Company Acknowledged"
            recruiter_status = "Received by Greenhouse ATS"

        elif req.application_method == "lever_api":
            lever_res = submit_to_lever(
                site=req.lever_site,
                posting_id=req.lever_posting_id,
                candidate_name=candidate_name,
                candidate_email=candidate_email,
                candidate_phone=req.candidate_phone,
                cover_note=req.cover_note,
                resume_url=resume_signed_url,
            )
            if not lever_res.get("confirmed"):
                raise HTTPException(
                    status_code=400,
                    detail=lever_res.get("reason") or "Lever ATS submission was not confirmed.",
                )
            provider_app_id = lever_res["provider_application_id"]
            confirmation_status = "Company Confirmed"
            confirmation_source = lever_res["confirmation_source"]
            confirmation_ts = now
            company_ack = lever_res["acknowledgement"]
            app_status = "Company Acknowledged"
            recruiter_status = "Received by Lever ATS"

        else:
            if not req.candidate_marked_submitted:
                confirmation_status = "Pending External Confirmation"
                recruiter_status = "Opened official portal — awaiting candidate mark as submitted"

        audit_entry = {
            "timestamp": now,
            "action": "APPLICATION_CREATED",
            "actor": candidate_email,
            "detail": (
                f"Submitted via {req.application_method}; confirmation={confirmation_status}"
                + (f" (provider ID: {provider_app_id})" if provider_app_id else "")
            ),
            "metadata": {"method": req.application_method, "submissionReference": submission_ref},
        }

        record: dict[str, Any] = {
            "id": app_id,
            "userId": user_id,
            "jobId": job_id,
            "company": req.company,
            "jobTitle": req.job_title,
            "jobDescriptionReference": req.job_description_reference,
            "jobLocation": req.job_location,
            "salaryRange": req.salary_range,
            "employmentType": req.employment_type,
            "applyUrl": req.apply_url,
            "portalName": req.portal_name,
            "candidateName": candidate_name,
            "candidateEmail": candidate_email,
            "atsScore": req.ats_score,
            "applicationMethod": req.application_method,
            "applicationStatus": app_status,
            "confirmationStatus": confirmation_status,
            "submissionReference": submission_ref,
            "providerApplicationId": provider_app_id,
            "confirmationSource": confirmation_source,
            "confirmationTimestamp": confirmation_ts,
            "companyAcknowledgement": company_ack,
            "recruiterStatus": recruiter_status,
            "emailNotificationStatus": "pending",
            "resumeReference": req.resume_reference,
            "resumeId": verified_resume_id,
            "createdAt": now,
            "updatedAt": now,
            "auditLogs": [audit_entry],
        }

        # Send verified email when ATS confirmed OR candidate completed external submission
        email_event = "company_confirmed" if confirmation_status == "Company Confirmed" else "submission_receipt"
        email_res = send_candidate_notification(
            to_email=candidate_email,
            event_type=email_event,
            record=record,
        )
        record["emailNotificationStatus"] = email_res["status"]

        self.repo.save_application(user_id, record)
        self.repo.record_audit_log(
            user_id=user_id,
            application_id=app_id,
            action=audit_entry["action"],
            actor=candidate_email,
            detail=audit_entry["detail"],
            metadata=audit_entry["metadata"],
        )

        return {"application": record, "email_result": email_res}

    def mark_external_submitted(
        self,
        *,
        app_id: str,
        user_id: str,
        req: MarkExternalSubmittedRequest,
    ) -> dict[str, Any]:
        _enforce_rate_limit(user_id)
        rec = self._require_owned_application(app_id, user_id)
        now = time.time()

        # Never overwrite an actual company-confirmed ATS status with external unconfirmed
        if rec.get("confirmationStatus") != "Company Confirmed":
            rec["applicationStatus"] = "Submitted"
            rec["confirmationStatus"] = "Confirmation unavailable"
            rec["confirmationSource"] = "Candidate marked submitted (External portal — no company ATS confirmation)"
            rec["recruiterStatus"] = "Confirmation unavailable"
            rec["providerApplicationId"] = None
            rec["confirmationTimestamp"] = None
            rec["companyAcknowledgement"] = None

        detail = "Candidate confirmed completing submission on external career portal."
        if req.notes:
            detail = f"{detail} Notes: {req.notes.strip()}"

        audit_entry = {
            "timestamp": now,
            "action": "MARKED_EXTERNAL_SUBMITTED",
            "actor": user_id,
            "detail": detail,
            "metadata": {},
        }
        rec["updatedAt"] = now
        rec.setdefault("auditLogs", []).append(audit_entry)

        email_res = send_candidate_notification(
            to_email=rec.get("candidateEmail") or user_id,
            event_type="submission_receipt",
            record=rec,
        )
        rec["emailNotificationStatus"] = email_res["status"]

        self.repo.save_application(user_id, rec)
        self.repo.record_audit_log(
            user_id=user_id,
            application_id=app_id,
            action=audit_entry["action"],
            actor=user_id,
            detail=detail,
        )
        return {"application": rec, "email_result": email_res}

    def list_user_applications(
        self,
        *,
        user_id: str,
        search: str = "",
        status_filter: str = "",
        confirmation_filter: str = "",
    ) -> dict[str, Any]:
        all_apps = self.repo.list_applications(user_id)
        q = search.strip().lower()
        st = status_filter.strip().lower()
        cf = confirmation_filter.strip().lower()

        filtered: list[dict[str, Any]] = []
        for a in all_apps:
            if st and st != "all" and str(a.get("applicationStatus") or "").lower() != st:
                continue
            if cf and cf != "all" and str(a.get("confirmationStatus") or "").lower() != cf:
                continue
            if q:
                hay = " ".join([
                    str(a.get("company") or ""),
                    str(a.get("jobTitle") or ""),
                    str(a.get("submissionReference") or ""),
                    str(a.get("providerApplicationId") or ""),
                    str(a.get("resumeReference") or ""),
                ]).lower()
                if q not in hay:
                    continue
            filtered.append(a)

        summary = {
            "total": len(all_apps),
            "company_confirmed": sum(1 for a in all_apps if a.get("confirmationStatus") == "Company Confirmed"),
            "confirmation_unavailable": sum(1 for a in all_apps if a.get("confirmationStatus") == "Confirmation unavailable"),
            "pending_external": sum(1 for a in all_apps if a.get("confirmationStatus") == "Pending External Confirmation"),
            "interviews_scheduled": sum(1 for a in all_apps if a.get("applicationStatus") == "Interview Scheduled"),
            "offers_received": sum(1 for a in all_apps if a.get("applicationStatus") == "Offer Received"),
        }
        return {"applications": filtered, "count": len(filtered), "summary": summary}

    def get_application_detail(self, app_id: str, user_id: str) -> dict[str, Any]:
        return self._require_owned_application(app_id, user_id)

    def build_pdf_report(self, app_id: str, user_id: str) -> tuple[bytes, str]:
        rec = self._require_owned_application(app_id, user_id)
        pdf_bytes = render_application_confirmation_pdf(rec)
        safe_comp = "".join(c if c.isalnum() else "_" for c in (rec.get("company") or "company"))[:30]
        filename = f"Application_Report_{safe_comp}_{rec.get('submissionReference', app_id)}.pdf"
        return pdf_bytes, filename

    def handle_ats_webhook(
        self,
        *,
        provider: str,
        raw_body: bytes,
        signature_header: str | None,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if provider == "greenhouse":
            if not verify_greenhouse_signature(raw_body, signature_header):
                raise HTTPException(status_code=401, detail="Invalid or unconfigured Greenhouse webhook signature.")
            action_name = str(payload.get("action") or "").lower()
            app_obj = (payload.get("payload") or {}).get("application") or payload.get("application") or {}
            provider_app_id = str(app_obj.get("id") or payload.get("application_id") or "").strip()
            source_label = "Greenhouse Signed Webhook"
        elif provider == "lever":
            if not verify_lever_signature(raw_body, signature_header):
                raise HTTPException(status_code=401, detail="Invalid or unconfigured Lever webhook signature.")
            action_name = str(payload.get("event") or payload.get("action") or "").lower()
            data_obj = payload.get("data") or {}
            provider_app_id = str(data_obj.get("applicationId") or data_obj.get("opportunityId") or payload.get("applicationId") or "").strip()
            source_label = "Lever Signed Webhook"
        else:
            raise HTTPException(status_code=400, detail="Unsupported ATS webhook provider.")

        if not provider_app_id:
            raise HTTPException(status_code=400, detail="Webhook payload missing provider application ID.")

        rec = self.repo.find_by_provider_application_id(provider_app_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"No tracked application matches provider ID '{provider_app_id}'.")

        now = time.time()
        new_status = rec.get("applicationStatus") or "Company Acknowledged"
        if "reject" in action_name:
            new_status = "Rejected"
        elif "hire" in action_name or "offer" in action_name:
            new_status = "Offer Received"
        elif "interview" in action_name or "stage" in action_name:
            new_status = "Interview Scheduled"
        elif "application" in action_name or "confirm" in action_name:
            new_status = "Company Acknowledged"

        rec["applicationStatus"] = new_status
        rec["confirmationStatus"] = "Company Confirmed"
        rec["confirmationSource"] = source_label
        rec["confirmationTimestamp"] = rec.get("confirmationTimestamp") or now
        rec["recruiterStatus"] = f"Verified ATS event: {action_name or new_status}"
        rec["companyAcknowledgement"] = (
            rec.get("companyAcknowledgement")
            or f"Verified {source_label} update ({action_name or new_status})"
        )
        rec["updatedAt"] = now

        audit_entry = {
            "timestamp": now,
            "action": f"WEBHOOK_{provider.upper()}",
            "actor": source_label,
            "detail": f"Verified webhook event '{action_name}' updated status to {new_status}.",
            "metadata": {"providerApplicationId": provider_app_id, "event": action_name},
        }
        rec.setdefault("auditLogs", []).append(audit_entry)

        event_kind = "company_confirmed" if new_status == "Company Acknowledged" else "status_updated"
        email_res = send_candidate_notification(
            to_email=rec.get("candidateEmail") or rec.get("userId") or "",
            event_type=event_kind,
            record=rec,
        )
        rec["emailNotificationStatus"] = email_res["status"]

        self.repo.save_application(rec["userId"], rec)
        self.repo.record_audit_log(
            user_id=rec["userId"],
            application_id=rec["id"],
            action=audit_entry["action"],
            actor=source_label,
            detail=audit_entry["detail"],
            metadata=audit_entry["metadata"],
        )

        return {"ok": True, "application_id": rec["id"], "status": new_status, "email_result": email_res}


application_service = ApplicationService()
