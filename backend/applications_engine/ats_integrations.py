"""
Authorized ATS Integrations & Webhook Signature Verifiers.

Strict Integrity Rule:
  - Never fabricate company application IDs, acknowledgements, emails, or statuses.
  - Only report `confirmed=True` when an authorized ATS API (Greenhouse / Lever) or a
    cryptographically verified webhook actually returns confirmation from the employer.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

from logger import logger

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _is_configured(val: str) -> bool:
    clean = (val or "").strip()
    if not clean:
        return False
    low = clean.lower()
    return not (low.startswith("your_") or "placeholder" in low)


def get_provider_capabilities() -> dict[str, Any]:
    """Return honest capability matrix for all integrated job search and ATS providers."""
    gh_key = _is_configured(os.getenv("GREENHOUSE_API_KEY", ""))
    gh_webhook = _is_configured(os.getenv("GREENHOUSE_WEBHOOK_SECRET", ""))
    lever_key = _is_configured(os.getenv("LEVER_API_KEY", ""))
    lever_webhook = _is_configured(os.getenv("LEVER_WEBHOOK_SECRET", ""))
    resend_ok = _is_configured(os.getenv("RESEND_API_KEY", ""))
    sendgrid_ok = _is_configured(os.getenv("SENDGRID_API_KEY", ""))
    smtp_ok = all(
        _is_configured(os.getenv(k, ""))
        for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD")
    )

    return {
        "job_search_providers": [
            {
                "id": "jobsforce",
                "name": "JobsForce India",
                "supports_application_submission": False,
                "supports_official_links": True,
                "supports_status_retrieval": False,
                "supports_webhooks": False,
                "configured": True,
            },
            {
                "id": "jsearch",
                "name": "JSearch (RapidAPI)",
                "supports_application_submission": False,
                "supports_official_links": True,
                "supports_status_retrieval": False,
                "supports_webhooks": False,
                "configured": _is_configured(os.getenv("RAPIDAPI_KEY", "")),
            },
            {
                "id": "jobvetta",
                "name": "Jobvetta",
                "supports_application_submission": False,
                "supports_official_links": True,
                "supports_status_retrieval": False,
                "supports_webhooks": False,
                "configured": _is_configured(os.getenv("JOBVETTA_API_KEY", "")),
            },
            {
                "id": "adzuna",
                "name": "Adzuna India",
                "supports_application_submission": False,
                "supports_official_links": True,
                "supports_status_retrieval": False,
                "supports_webhooks": False,
                "configured": _is_configured(os.getenv("ADZUNA_APP_ID", "")) and _is_configured(os.getenv("ADZUNA_APP_KEY", "")),
            },
        ],
        "ats_submission_providers": [
            {
                "id": "greenhouse",
                "name": "Greenhouse Job Board API",
                "supports_application_submission": True,
                "supports_official_links": True,
                "supports_status_retrieval": True,
                "supports_webhooks": True,
                "configured": gh_key,
                "webhook_configured": gh_webhook,
                "required_env": ["GREENHOUSE_API_KEY", "GREENHOUSE_WEBHOOK_SECRET"],
            },
            {
                "id": "lever",
                "name": "Lever Postings API",
                "supports_application_submission": True,
                "supports_official_links": True,
                "supports_status_retrieval": True,
                "supports_webhooks": True,
                "configured": lever_key,
                "webhook_configured": lever_webhook,
                "required_env": ["LEVER_API_KEY", "LEVER_WEBHOOK_SECRET"],
            },
        ],
        "email_providers": {
            "resend_configured": resend_ok,
            "sendgrid_configured": sendgrid_ok,
            "smtp_configured": smtp_ok,
            "any_verified_provider": resend_ok or sendgrid_ok or smtp_ok,
        },
    }


def submit_to_greenhouse(
    *,
    board_token: str,
    job_id: str,
    candidate_name: str,
    candidate_email: str,
    candidate_phone: str = "",
    cover_note: str = "",
    resume_url: str = "",
) -> dict[str, Any]:
    """
    Submit candidate application through Greenhouse Job Board API when authorized credentials exist.
    Never fabricates confirmation when credentials are absent or the API rejects the request.
    """
    api_key = os.getenv("GREENHOUSE_API_KEY", "").strip()
    if not _is_configured(api_key):
        return {
            "submitted": False,
            "confirmed": False,
            "reason": "GREENHOUSE_API_KEY is not configured; authorized Greenhouse API submission unavailable.",
        }
    if not board_token.strip() or not job_id.strip():
        return {
            "submitted": False,
            "confirmed": False,
            "reason": "Both greenhouse_board_token and greenhouse_job_id are required.",
        }

    parts = candidate_name.strip().split(None, 1)
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else first_name

    url = f"https://boards-api.greenhouse.io/v1/boards/{board_token.strip()}/jobs/{job_id.strip()}"
    payload: dict[str, Any] = {
        "first_name": first_name,
        "last_name": last_name,
        "email": candidate_email,
        "phone": candidate_phone,
        "cover_letter_text": cover_note,
    }
    if resume_url:
        payload["resume_url"] = resume_url

    try:
        resp = requests.post(url, data=payload, auth=(api_key, ""), timeout=15)
        if resp.status_code in (200, 201):
            data = {}
            try:
                data = resp.json() if resp.content else {}
            except Exception:
                data = {}
            app_id = data.get("id") or data.get("application_id")
            if not app_id:
                return {
                    "submitted": True,
                    "confirmed": False,
                    "reason": "Greenhouse returned 2xx without a provider application ID; confirmation unavailable.",
                }
            return {
                "submitted": True,
                "confirmed": True,
                "provider_application_id": str(app_id),
                "confirmation_source": "Greenhouse Job Board API",
                "acknowledgement": str(data.get("message") or data.get("status") or "Application received by Greenhouse ATS."),
            }
        logger.warning(f"[ATS:Greenhouse] Rejected ({resp.status_code}): {resp.text[:250]}")
        return {
            "submitted": False,
            "confirmed": False,
            "reason": f"Greenhouse API returned HTTP {resp.status_code}.",
        }
    except Exception as exc:
        logger.warning(f"[ATS:Greenhouse] Request failed: {exc}")
        return {
            "submitted": False,
            "confirmed": False,
            "reason": f"Greenhouse API error: {type(exc).__name__}",
        }


def submit_to_lever(
    *,
    site: str,
    posting_id: str,
    candidate_name: str,
    candidate_email: str,
    candidate_phone: str = "",
    cover_note: str = "",
    resume_url: str = "",
) -> dict[str, Any]:
    """
    Submit candidate application through Lever Postings API when authorized credentials exist.
    """
    api_key = os.getenv("LEVER_API_KEY", "").strip()
    if not _is_configured(api_key):
        return {
            "submitted": False,
            "confirmed": False,
            "reason": "LEVER_API_KEY is not configured; authorized Lever API submission unavailable.",
        }
    if not site.strip() or not posting_id.strip():
        return {
            "submitted": False,
            "confirmed": False,
            "reason": "Both lever_site and lever_posting_id are required.",
        }

    url = f"https://api.lever.co/v0/postings/{site.strip()}/{posting_id.strip()}"
    payload: dict[str, Any] = {
        "name": candidate_name,
        "email": candidate_email,
        "phone": candidate_phone,
        "comments": cover_note,
        "silent": False,
    }
    if resume_url:
        payload["urls"] = {"portfolio": resume_url}

    try:
        resp = requests.post(url, params={"key": api_key}, json=payload, timeout=15)
        if resp.status_code in (200, 201):
            data = {}
            try:
                data = resp.json() if resp.content else {}
            except Exception:
                data = {}
            app_id = data.get("applicationId") or data.get("id")
            if not app_id:
                return {
                    "submitted": True,
                    "confirmed": False,
                    "reason": "Lever returned 2xx without an applicationId; confirmation unavailable.",
                }
            return {
                "submitted": True,
                "confirmed": True,
                "provider_application_id": str(app_id),
                "confirmation_source": "Lever Postings API",
                "acknowledgement": "Application acknowledged by Lever Postings API.",
            }
        logger.warning(f"[ATS:Lever] Rejected ({resp.status_code}): {resp.text[:250]}")
        return {
            "submitted": False,
            "confirmed": False,
            "reason": f"Lever API returned HTTP {resp.status_code}.",
        }
    except Exception as exc:
        logger.warning(f"[ATS:Lever] Request failed: {exc}")
        return {
            "submitted": False,
            "confirmed": False,
            "reason": f"Lever API error: {type(exc).__name__}",
        }


def verify_greenhouse_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Verify Greenhouse webhook HMAC-SHA256 signature (`Signature: sha256 <hex>`)."""
    secret = os.getenv("GREENHOUSE_WEBHOOK_SECRET", "").strip()
    if not _is_configured(secret) or not signature_header:
        return False
    parts = signature_header.strip().split()
    provided_hex = parts[-1] if parts else ""
    expected_hex = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_hex.lower(), provided_hex.lower())


def verify_lever_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Verify Lever webhook HMAC-SHA256 signature."""
    secret = os.getenv("LEVER_WEBHOOK_SECRET", "").strip()
    if not _is_configured(secret) or not signature_header:
        return False
    provided = signature_header.strip()
    if "=" in provided:
        provided = provided.split("=", 1)[-1].strip()
    expected_hex = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_hex.lower(), provided.lower())
