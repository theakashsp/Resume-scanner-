"""
Verified Candidate Email Notification Service (Resend, SendGrid, & SMTP).

Strict Anti-Impersonation & Honesty Rule:
  - Always sends strictly as the Resume Analyzer Career Platform (`PLATFORM_FROM_EMAIL`).
  - NEVER sends an email pretending to be the employer or hiring company.
  - Clearly distinguishes:
      1. Platform submission receipt (tracked in Resume Analyzer)
      2. Actual company acknowledgement (or "Confirmation unavailable" if none received)
      3. Real email delivery status (`sent_resend`, `sent_sendgrid`, `sent_smtp`, `not_configured`, `failed`)
"""
from __future__ import annotations

import html
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

from logger import logger

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _clean_env(name: str, default: str = "") -> str:
    val = os.getenv(name, default).strip()
    low = val.lower()
    if low.startswith("your_") or "placeholder" in low:
        return ""
    return val


def _build_notification_email(
    *,
    event_type: str,
    record: dict[str, Any],
) -> tuple[str, str, str]:
    candidate_name = record.get("candidateName") or "Candidate"
    company = record.get("company") or "Company"
    job_title = record.get("jobTitle") or "Role"
    sub_ref = record.get("submissionReference") or ""
    provider_id = record.get("providerApplicationId")
    conf_status = record.get("confirmationStatus") or "Confirmation unavailable"
    conf_source = record.get("confirmationSource") or "None"
    app_status = record.get("applicationStatus") or "Submitted"
    resume_ref = record.get("resumeReference") or "Uploaded Resume"

    if event_type == "company_confirmed":
        subject = f"[Resume Analyzer] Company Acknowledgement Received: {job_title} at {company}"
        headline = "Company Application Acknowledgement Received"
        intro = (
            f"Your application for {job_title} at {company} has received an official "
            f"acknowledgement from {conf_source}."
        )
    elif event_type == "status_updated":
        subject = f"[Resume Analyzer] Application Status Update ({app_status}): {job_title} at {company}"
        headline = f"Application Status Updated: {app_status}"
        intro = (
            f"An authorized update was recorded via {conf_source} for your {job_title} "
            f"application at {company}."
        )
    else:
        subject = f"[Resume Analyzer] Submission Receipt: {job_title} at {company}"
        headline = "Platform Submission Receipt Recorded"
        if conf_status == "Company Confirmed":
            intro = (
                f"Your application for {job_title} at {company} was submitted and confirmed by {conf_source}."
            )
        else:
            intro = (
                f"Resume Analyzer logged your application record for {job_title} at {company}. "
                "Note: External career portals do not send company confirmation back to this platform "
                "(Company confirmation: Confirmation unavailable)."
            )

    text_body = (
        f"Hello {candidate_name},\n\n"
        f"{intro}\n\n"
        f"--- APPLICATION TRACKING SUMMARY (Sent by Resume Analyzer Platform) ---\n"
        f"Company: {company}\n"
        f"Job Title: {job_title}\n"
        f"Platform Submission Reference: {sub_ref}\n"
        f"Current Application Status: {app_status}\n"
        f"Company Confirmation Status: {conf_status}\n"
        f"Provider Application ID: {provider_id or 'Confirmation unavailable'}\n"
        f"Confirmation Source: {conf_source}\n"
        f"Resume Used: {resume_ref}\n\n"
        f"Notice: This notification is sent strictly by the Resume Analyzer Career Platform—not directly by {company}.\n"
    )

    html_body = f"""<!DOCTYPE html>
<html>
<body style="font-family:Segoe UI,Arial,sans-serif;background:#f0fdf4;padding:24px;color:#064e3b;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #a7f3d0;border-radius:14px;overflow:hidden;">
    <div style="background:linear-gradient(135deg,#059669,#10b981);padding:20px 24px;color:#ffffff;">
      <div style="font-size:12px;text-transform:uppercase;letter-spacing:0.06em;opacity:0.9;">Resume Analyzer Application Tracker</div>
      <h2 style="margin:6px 0 0;font-size:19px;">{html.escape(headline)}</h2>
    </div>
    <div style="padding:22px 24px;">
      <p style="margin:0 0 16px;font-size:14px;line-height:1.55;">Hello <strong>{html.escape(candidate_name)}</strong>,</p>
      <p style="margin:0 0 18px;font-size:14px;line-height:1.55;">{html.escape(intro)}</p>
      <table style="width:100%;border-collapse:collapse;font-size:13px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:10px;">
        <tr><td style="padding:8px 12px;color:#047857;width:44%;">Company</td><td style="padding:8px 12px;font-weight:700;">{html.escape(company)}</td></tr>
        <tr><td style="padding:8px 12px;color:#047857;">Job Title</td><td style="padding:8px 12px;font-weight:700;">{html.escape(job_title)}</td></tr>
        <tr><td style="padding:8px 12px;color:#047857;">Platform Receipt ID</td><td style="padding:8px 12px;"><code>{html.escape(sub_ref)}</code></td></tr>
        <tr><td style="padding:8px 12px;color:#047857;">Application Status</td><td style="padding:8px 12px;font-weight:700;">{html.escape(app_status)}</td></tr>
        <tr><td style="padding:8px 12px;color:#047857;">Company Confirmation</td><td style="padding:8px 12px;font-weight:700;">{html.escape(conf_status)}</td></tr>
        <tr><td style="padding:8px 12px;color:#047857;">Provider Application ID</td><td style="padding:8px 12px;">{html.escape(str(provider_id) if provider_id else 'Confirmation unavailable')}</td></tr>
        <tr><td style="padding:8px 12px;color:#047857;">Confirmation Source</td><td style="padding:8px 12px;">{html.escape(conf_source)}</td></tr>
        <tr><td style="padding:8px 12px;color:#047857;">Resume Used</td><td style="padding:8px 12px;">{html.escape(resume_ref)}</td></tr>
      </table>
      <p style="margin:18px 0 0;font-size:12px;color:#475569;">
        Sent by Resume Analyzer Platform (candidate tracking receipt — not sent by {html.escape(company)}).
      </p>
    </div>
  </div>
</body>
</html>"""
    return subject, text_body, html_body


def send_candidate_notification(
    *,
    to_email: str,
    event_type: str,
    record: dict[str, Any],
) -> dict[str, Any]:
    """
    Dispatch a real email via Resend, SendGrid, or SMTP when configured.
    Returns explicit status; never fabricates email delivery when no provider is configured.
    """
    clean_to = (to_email or "").strip()
    if not clean_to or "@" not in clean_to:
        return {"status": "skipped_invalid_email", "provider": None, "detail": "Invalid candidate email."}

    subject, text_body, html_body = _build_notification_email(event_type=event_type, record=record)

    # 1. Resend (Recommended)
    resend_key = _clean_env("RESEND_API_KEY")
    if resend_key:
        from_addr = _clean_env("RESEND_FROM_EMAIL") or _clean_env("PLATFORM_FROM_EMAIL") or "Resume Analyzer <onboarding@resend.dev>"
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                json={"from": from_addr, "to": [clean_to], "subject": subject, "text": text_body, "html": html_body},
                timeout=12,
            )
            if resp.status_code in (200, 201):
                msg_id = (resp.json() or {}).get("id")
                logger.info(f"[EmailNotifier] Sent '{event_type}' via Resend to {clean_to} (id={msg_id})")
                return {"status": "sent_resend", "provider": "Resend", "message_id": msg_id}
            logger.warning(f"[EmailNotifier] Resend HTTP {resp.status_code}: {resp.text[:200]}")
            return {"status": "failed", "provider": "Resend", "detail": f"Resend HTTP {resp.status_code}"}
        except Exception as exc:
            logger.warning(f"[EmailNotifier] Resend error: {exc}")
            return {"status": "failed", "provider": "Resend", "detail": type(exc).__name__}

    # 2. SendGrid
    sg_key = _clean_env("SENDGRID_API_KEY")
    if sg_key:
        from_addr = _clean_env("SENDGRID_FROM_EMAIL") or _clean_env("PLATFORM_FROM_EMAIL") or "notifications@resume-analyzer.app"
        try:
            resp = requests.post(
                "https://api.sendgrid.com/v3/mail/send",
                headers={"Authorization": f"Bearer {sg_key}", "Content-Type": "application/json"},
                json={
                    "personalizations": [{"to": [{"email": clean_to}], "subject": subject}],
                    "from": {"email": from_addr, "name": "Resume Analyzer Tracker"},
                    "content": [
                        {"type": "text/plain", "value": text_body},
                        {"type": "text/html", "value": html_body},
                    ],
                },
                timeout=12,
            )
            if resp.status_code in (200, 201, 202):
                logger.info(f"[EmailNotifier] Sent '{event_type}' via SendGrid to {clean_to}")
                return {"status": "sent_sendgrid", "provider": "SendGrid"}
            logger.warning(f"[EmailNotifier] SendGrid HTTP {resp.status_code}: {resp.text[:200]}")
            return {"status": "failed", "provider": "SendGrid", "detail": f"SendGrid HTTP {resp.status_code}"}
        except Exception as exc:
            logger.warning(f"[EmailNotifier] SendGrid error: {exc}")
            return {"status": "failed", "provider": "SendGrid", "detail": type(exc).__name__}

    # 3. SMTP
    smtp_host = _clean_env("SMTP_HOST")
    smtp_user = _clean_env("SMTP_USER")
    smtp_pass = _clean_env("SMTP_PASSWORD")
    if smtp_host and smtp_user and smtp_pass:
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_from = _clean_env("SMTP_FROM_EMAIL") or smtp_user
        use_tls = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = smtp_from
            msg["To"] = clean_to
            msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                if use_tls:
                    server.starttls()
                server.login(smtp_user, smtp_pass)
                server.sendmail(smtp_from, [clean_to], msg.as_string())
            logger.info(f"[EmailNotifier] Sent '{event_type}' via SMTP to {clean_to}")
            return {"status": "sent_smtp", "provider": "SMTP"}
        except Exception as exc:
            logger.warning(f"[EmailNotifier] SMTP error: {exc}")
            return {"status": "failed", "provider": "SMTP", "detail": type(exc).__name__}

    return {
        "status": "not_configured",
        "provider": None,
        "detail": "No verified email provider configured (set RESEND_API_KEY, SENDGRID_API_KEY, or SMTP_*).",
    }
