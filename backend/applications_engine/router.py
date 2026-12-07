"""FastAPI router for Company Application Confirmation & Application Report endpoints."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response

import auth_store
from .schemas import MarkExternalSubmittedRequest, SubmitApplicationRequest
from .service import application_service

router = APIRouter(prefix="/api/applications", tags=["Company Application Tracking"])


def get_authenticated_candidate(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    user = auth_store.get_user_by_token(token)
    if not user or not user.get("email"):
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please sign in to manage applications and reports.",
        )
    return {
        "user_id": str(user["email"]).strip().lower(),
        "name": str(user.get("name") or "").strip(),
        "email": str(user["email"]).strip().lower(),
        "phone": str(user.get("phone") or "").strip(),
    }


@router.get("/providers")
def list_provider_capabilities():
    """Return authorized ATS, job search API, and verified email provider capabilities."""
    return application_service.get_capabilities()


@router.post("/submit")
def submit_application(
    body: SubmitApplicationRequest,
    auth_user: dict[str, Any] = Depends(get_authenticated_candidate),
):
    """Submit a job application (via authorized ATS API or tracked external portal)."""
    return application_service.submit_application(
        user_id=auth_user["user_id"],
        auth_user=auth_user,
        req=body,
    )


@router.post("/{app_id}/mark-submitted")
def mark_application_submitted(
    app_id: str,
    body: MarkExternalSubmittedRequest | None = None,
    auth_user: dict[str, Any] = Depends(get_authenticated_candidate),
):
    """Candidate marks an external portal application as submitted (without claiming company receipt)."""
    req = body or MarkExternalSubmittedRequest()
    return application_service.mark_external_submitted(
        app_id=app_id,
        user_id=auth_user["user_id"],
        req=req,
    )


@router.get("")
def list_applications(
    search: str = Query(default="", max_length=120),
    status: str = Query(default="", max_length=60),
    confirmation_status: str = Query(default="", max_length=60),
    auth_user: dict[str, Any] = Depends(get_authenticated_candidate),
):
    """List tracked job applications and confirmation summary for the authenticated candidate."""
    return application_service.list_user_applications(
        user_id=auth_user["user_id"],
        search=search,
        status_filter=status,
        confirmation_filter=confirmation_status,
    )


@router.get("/{app_id}")
def get_application_report(
    app_id: str,
    auth_user: dict[str, Any] = Depends(get_authenticated_candidate),
):
    """Get a single application record and verification audit timeline."""
    return {"application": application_service.get_application_detail(app_id, auth_user["user_id"])}


@router.get("/{app_id}/report/pdf")
def download_application_pdf_report(
    app_id: str,
    auth_user: dict[str, Any] = Depends(get_authenticated_candidate),
):
    """Generate and download an official Application Confirmation PDF Report."""
    pdf_bytes, filename = application_service.build_pdf_report(app_id, auth_user["user_id"])
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/webhooks/greenhouse")
async def greenhouse_webhook(request: Request, signature: str | None = Header(default=None)):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload.")
    return application_service.handle_ats_webhook(
        provider="greenhouse",
        raw_body=raw_body,
        signature_header=signature,
        payload=payload,
    )


@router.post("/webhooks/lever")
async def lever_webhook(
    request: Request,
    x_lever_signature: str | None = Header(default=None),
    signature: str | None = Header(default=None),
):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload.")
    sig = x_lever_signature or signature
    return application_service.handle_ats_webhook(
        provider="lever",
        raw_body=raw_body,
        signature_header=sig,
        payload=payload,
    )
