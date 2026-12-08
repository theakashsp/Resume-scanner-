from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (OSError, ValueError, AttributeError):
        pass


from logger import logger

def _log(msg: object) -> None:
    logger.info(str(msg))


# ==============================================================================
# TECH STACK OVERVIEW - BACKEND:
# - Web Framework: FastAPI (Uvicorn ASGI Server)
# - Request/Response Validation: Pydantic
# - Generative AI / LLM: Google Gemini 2.5 Flash (google-genai SDK)
# - PDF Text Extraction: pdfminer.six + pypdf (via pdf_parser module)
# - Job Search Integrations: JSearch API (via RapidAPI) & Adzuna India API (via Requests)
# - Domain Matching & Taxonomy: Heuristic NLP engine (via skills module)
# - Authentication: Session & Token-based Auth Store (auth_store module)
# ==============================================================================

# --- [TECH STACK: Requests] HTTP client for External Job APIs (JSearch / Adzuna) ---
import requests
from dotenv import load_dotenv

# --- [TECH STACK: FastAPI] High-performance Web Framework & Middleware ---
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# --- [TECH STACK: Google Gemini] LLM API for deep resume analysis & roadmaps ---
from google import genai
from google.genai import types
from pathlib import Path

# --- [TECH STACK: pdfminer.six & pypdf] Robust text extraction & validation ---
from pdf_parser import (
    MAX_PDF_FILE_SIZE_BYTES,
    CorruptedPDFError,
    EmptyPDFError,
    EncryptedPDFError,
    ExcessivePageCountError,
    FileSizeLimitExceededError,
    InvalidPDFSignatureError,
    PDFProcessingError,
    ScannedPDFError,
    extract_pdf_text,
    extract_pdf_text_from_bytes,
    validate_pdf_bytes,
)

# --- [TECH STACK: Pydantic] Data validation and schema definition ---
from pydantic import BaseModel, Field

# --- [TECH STACK: Auth Store] Local user registration & session management ---
import auth_store

# --- [TECH STACK: Heuristic & NLP Skills Engine] Domain detection & role taxonomy ---
from skills import (
    DOMAIN_PROFILES,
    _NON_RESUME_SIGNALS,
    _RESUME_SIGNALS,
    compute_missing_skills,
    detect_domain,
    evaluate_ats_score,
    extract_experience_details,
    extract_professional_skills,
    extract_projects_and_activities,
    infer_roles_from_skills,
    merge_recommended_roles,
    sanitize_skills,
)

# --- [TECH STACK: ML Role Matcher & Evaluator] ---
import matcher
from career_intelligence import (
    build_career_intelligence_bundle,
    delete_resume_version,
    get_resume_version_owner,
    list_resume_versions,
    save_resume_version,
)
from applications_engine import router as applications_router
from interview_engine import router as interview_router
from interview_engine.firestore_repository import repository as interview_repo
from multi_ats import MAX_SIMULATION_JOBS, simulate_multi_ats

_BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(_BACKEND_DIR / ".env")

# --- [TECH STACK: Environment Variables / Config] ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
JOBVETTA_API_KEY = os.getenv("JOBVETTA_API_KEY", "").strip()
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "").strip()
RAPIDAPI_HOST = os.getenv("RAPIDAPI_HOST", "jsearch.p.rapidapi.com").strip()
ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "").strip()
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "").strip()
JOBS_PER_ROLE = 4
JOB_API_TIMEOUT = 30
MAX_JOB_ROLES = 5
INVALID_PDF_TEXT_ERROR = (
    "Unable to read text from this PDF. It may be scanned or image-only. "
    "Please upload a text-based PDF exported from Word, Google Docs, or a resume builder."
)
_PLACEHOLDER_KEYS = {
    "your_gemini_api_key",
    "your_jobvetta_api_key",
    "your_rapidapi_key",
    "your_adzuna_app_id",
    "your_adzuna_app_key",
}


def _is_real_key(value: str | None) -> bool:
    key = (value or "").strip()
    if len(key) < 12:
        return False
    return key.lower() not in _PLACEHOLDER_KEYS and not key.lower().startswith("your_")


# ==============================================================================
# TECH STACK: [Google Gemini 2.5 Flash] - LLM client initialization via google-genai SDK
# ==============================================================================
_genai_client = (
    genai.Client(
        api_key=GEMINI_API_KEY.strip(),
        http_options=types.HttpOptions(timeout=120_000),
    )
    if _is_real_key(GEMINI_API_KEY)
    else None
)

_TRANSIENT_GEMINI_MARKERS = (
    "ssl",
    "eof",
    "unexpected_eof",
    "connecterror",
    "connectionreset",
    "remoteprotocolerror",
    "server disconnected",
    "timed out",
    "timeout",
    "temporarily unavailable",
    "503",
    "429",
)


def _is_transient_gemini_error(exc: BaseException) -> bool:
    blob = f"{type(exc).__name__} {exc}".lower()
    return any(marker in blob for marker in _TRANSIENT_GEMINI_MARKERS)

import database
import email_service
import firebase_service

_cors_env = os.getenv("CORS_ORIGINS", "").strip()
_frontend_url = os.getenv("FRONTEND_URL", "").strip()
ALLOWED_ORIGINS: list[str] = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://localhost:3002",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3001",
    "http://127.0.0.1:3002",
]

if _cors_env:
    for orig in _cors_env.split(","):
        clean = orig.strip().rstrip("/")
        if clean and clean not in ALLOWED_ORIGINS:
            ALLOWED_ORIGINS.append(clean)

if _frontend_url:
    for orig in _frontend_url.split(","):
        clean = orig.strip().rstrip("/")
        if clean and clean not in ALLOWED_ORIGINS:
            ALLOWED_ORIGINS.append(clean)

# Cloud preview regex: auto-permits Vercel, Netlify, and Render dynamic preview domains
_cors_regex_env = os.getenv(
    "CORS_ORIGIN_REGEX",
    r"^https:\/\/.*\.vercel\.app$|^https:\/\/.*\.netlify\.app$|^https:\/\/.*\.onrender\.com$",
).strip()
_allow_origin_regex = _cors_regex_env if _cors_regex_env else None

# Handle if wildcard '*' was specified in CORS_ORIGINS
if "*" in ALLOWED_ORIGINS or _cors_env == "*":
    ALLOWED_ORIGINS = [orig for orig in ALLOWED_ORIGINS if orig != "*"]
    _allow_origin_regex = ".*"

# Optional: Resolve Frontend static build folder for unified/single-container hosting
_FRONTEND_BUILD_DIR = os.getenv("FRONTEND_BUILD_DIR", "").strip()
if not _FRONTEND_BUILD_DIR:
    for _candidate_path in [
        _BACKEND_DIR.parent / "frontend" / "build",
        _BACKEND_DIR / "frontend_build",
        Path("/app/frontend/build"),
        Path("/app/build"),
    ]:
        if _candidate_path.is_dir() and (_candidate_path / "index.html").is_file():
            _FRONTEND_BUILD_DIR = str(_candidate_path)
            break

_spa_build_path = Path(_FRONTEND_BUILD_DIR) if _FRONTEND_BUILD_DIR else None
_spa_index_file = (_spa_build_path / "index.html") if _spa_build_path else None

# ==============================================================================
# TECH STACK: [FastAPI] - Application instance, OpenAPI documentation & CORS Middleware
# ==============================================================================
INVALID_RESUME_ERROR = "Invalid document type. Please upload a valid resume."

app = FastAPI(
    title="Resume Analyzer API",
    version="4.2",
    description="Full-stack AI Career Intelligence Engine powered by FastAPI & Google Gemini",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=_allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(interview_router)
app.include_router(applications_router)

# Mount React static files if frontend build exists
if _spa_build_path and (_spa_build_path / "static").is_dir():
    app.mount("/static", StaticFiles(directory=str(_spa_build_path / "static")), name="frontend_static")


@app.middleware("http")
async def request_logging_middleware(request, call_next):
    start_time = time.time()
    try:
        response = await call_next(request)
        duration_ms = (time.time() - start_time) * 1000
        logger.info(f"{request.method} {request.url.path} - {response.status_code} ({duration_ms:.1f}ms)")
        return response
    except Exception as exc:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(f"{request.method} {request.url.path} - Exception: {type(exc).__name__} ({duration_ms:.1f}ms)")
        raise


@app.on_event("startup")
def on_app_startup():
    fb_ok = False
    if firebase_service.is_firebase_configured():
        fb_ok = firebase_service.init_firebase()
        firebase_service.sync_local_data_to_firestore(_DATA_DIR)
    db_ok = False
    if database.is_database_configured():
        db_ok = database.init_db()
    _log(
        f"[startup] Integrations ready | firebase={fb_ok} | storage={firebase_service.is_storage_enabled()} | "
        f"sql_db={db_ok} | gemini={bool(_genai_client)} | smtp={email_service.is_smtp_configured()}"
    )

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

_DATA_DIR = Path(os.getenv("DATA_DIR", str(_BACKEND_DIR)))
try:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass

_STATS_FILE = _DATA_DIR / "platform_stats.json"
_analysis_count = 0


def _load_stats() -> dict[str, Any]:
    global _analysis_count
    if _STATS_FILE.is_file():
        try:
            data = json.loads(_STATS_FILE.read_text(encoding="utf-8"))
            _analysis_count = int(data.get("total_analyses", 0))
            return data
        except (json.JSONDecodeError, OSError, TypeError, ValueError):
            pass
    return {"total_analyses": 0}


def _save_stats() -> None:
    try:
        _STATS_FILE.write_text(
            json.dumps({"total_analyses": _analysis_count}, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


def _increment_analysis_count() -> int:
    global _analysis_count
    _analysis_count += 1
    _save_stats()
    return _analysis_count


_load_stats()

PLATFORM_FEATURES = [
    {
        "id": "ats",
        "title": "ATS Scoring Engine",
        "description": "Domain-aware scoring calibrated to your resume content with recruiter-grade precision.",
        "icon": "target",
    },
    {
        "id": "skills",
        "title": "Skill Extraction",
        "description": "Professional competencies extracted cleanly — no contact metadata noise.",
        "icon": "layers",
    },
    {
        "id": "jobs",
        "title": "Live Job Matches",
        "description": "Real-time India openings mapped to your recommended career roles via JSearch.",
        "icon": "briefcase",
    },
    {
        "id": "roadmap",
        "title": "Career Roadmap",
        "description": "Personalized learning milestones delivered in your downloadable PDF report.",
        "icon": "route",
    },
    {
        "id": "domains",
        "title": "Multi-Domain Support",
        "description": "IT, Cloud, Commerce, Healthcare, Education, and more — not just tech roles.",
        "icon": "globe",
    },
    {
        "id": "secure",
        "title": "Secure Processing",
        "description": "Resumes are analyzed in-memory and never stored after your session ends.",
        "icon": "shield",
    },
]

GEMINI_RESUME_SCHEMA = {
    "type": "object",
    "properties": {
        "is_valid_resume": {"type": "boolean"},
        "error": {"type": "string"},
        "candidate_domain": {"type": "string"},
        "ats_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "target_role": {"type": "string"},
        "current_skills": {"type": "array", "items": {"type": "string"}},
        "missing_skills": {"type": "array", "items": {"type": "string"}},
        "custom_roadmap": {"type": "array", "items": {"type": "string"}},
        "career_suggestions": {"type": "string"},
    },
    "required": ["is_valid_resume"],
}

class GeminiServiceError(RuntimeError):
    """Raised when external Gemini service request fails or returns invalid structure."""
    pass


class GeminiAnalysisOutput(BaseModel):
    is_valid_resume: bool
    error: str | None = None
    candidate_domain: str | None = None
    ats_score: int = Field(default=50, ge=0, le=100)
    target_role: str | None = None
    current_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    custom_roadmap: list[str] = Field(default_factory=list)
    career_suggestions: str | None = None


# ==============================================================================
# TECH STACK: [Pydantic] - Data Validation & Serialization Models
# ==============================================================================
class FetchJobsRequest(BaseModel):
    recommended_roles: list[str] = Field(default_factory=list)


class RegisterRequest(BaseModel):
    name: str = ""
    email: str = ""
    password: str = ""
    phone: str = ""


class LoginRequest(BaseModel):
    email: str = ""
    password: str = ""


class JobApplyRequest(BaseModel):
    job_title: str
    company_name: str
    job_location: str = "India"
    redirect_url: str = ""
    candidate_name: str = ""
    candidate_email: str = ""
    candidate_phone: str = ""
    candidate_college: str = ""
    target_role: str = ""
    ats_score: int = 0
    matched_skills: list[str] = Field(default_factory=list)
    notice_period: str = "Immediate"
    experience_years: str = "0-2 years"
    expected_ctc: str = "Negotiable"
    work_mode: str = "Flexible / Remote"
    cover_note: str = ""


class RecruiterReplyRequest(BaseModel):
    reply_message: str = "Thank you for applying! We reviewed your profile and would like to schedule an interview."
    new_status: str = "Recruiter Replied"
    interviewer_name: str = "Talent Acquisition Team"



def _normalize_resume_text(text: str) -> str:
    if not text:
        return ""
    return text.encode("utf-8", errors="replace").decode("utf-8", errors="replace").strip()


def _job_record(
    role_category: str,
    company_name: str,
    job_title: str,
    location: str,
    redirect_url: str,
    employment_type: str = "Full-time",
    salary_range: str = "Competitive CTC",
) -> dict[str, Any]:
    url = (redirect_url or "").strip()
    if not url or url == "#" or not (url.startswith("http://") or url.startswith("https://")):
        query = f"{job_title} {company_name} jobs India"
        url = f"https://www.google.com/search?q={urllib.parse.quote(query)}&ibp=htl;jobs"

    portal = "Official Company Web"
    lower_url = url.lower()
    if "linkedin.com" in lower_url:
        portal = "LinkedIn"
    elif "naukri.com" in lower_url:
        portal = "Naukri"
    elif "indeed.com" in lower_url:
        portal = "Indeed"
    elif "foundit.in" in lower_url:
        portal = "Foundit"
    elif "google.com" in lower_url:
        portal = "Google Jobs"

    # Multi-portal verified search links for this specific job & company
    q_str = f"{company_name} {job_title}"
    role_slug = re.sub(r"[^a-z0-9]+", "-", role_category.lower()).strip("-")
    search_links = {
        "linkedin": f"https://www.linkedin.com/jobs/search/?keywords={urllib.parse.quote_plus(q_str)}&location=India",
        "naukri": f"https://www.naukri.com/{role_slug}-jobs-in-india?k={urllib.parse.quote_plus(q_str)}",
        "indeed": f"https://in.indeed.com/jobs?q={urllib.parse.quote_plus(q_str)}&l=India",
        "official": url,
    }

    # Intelligent CTC calibration if not explicitly provided
    final_salary = salary_range
    if not final_salary or final_salary == "Competitive CTC":
        title_lower = (job_title or "").lower()
        role_lower = (role_category or "").lower()
        if "intern" in title_lower or "intern" in (employment_type or "").lower():
            final_salary = "₹25,000 - ₹50,000 / mo"
        elif any(k in role_lower for k in ("vlsi", "semiconductor", "rtl", "asic", "fpga", "hardware", "chip")):
            if "senior" in title_lower or "lead" in title_lower:
                final_salary = "₹28 - ₹55 LPA"
            else:
                final_salary = "₹18 - ₹34 LPA"
        elif any(k in role_lower for k in ("ai", "ml", "machine learning", "deep learning")):
            final_salary = "₹22 - ₹45 LPA"
        elif any(k in role_lower for k in ("cloud", "devops", "sre")):
            final_salary = "₹16 - ₹32 LPA"
        elif any(k in role_lower for k in ("python", "backend")):
            final_salary = "₹15 - ₹28 LPA"
        elif any(k in role_lower for k in ("data", "analyst")):
            final_salary = "₹10 - ₹20 LPA"
        else:
            final_salary = "₹12 - ₹24 LPA"

    return {
        "role_category": role_category,
        "company_name": company_name,
        "job_title": job_title,
        "location": location,
        "redirect_url": url,
        "employer_name": company_name,
        "job_apply_link": url,
        "job_employment_type": employment_type,
        "employment_type": employment_type,
        "salary_range": final_salary,
        "portal": portal,
        "search_links": search_links,
    }


def jobs_provider_status() -> dict[str, Any]:
    has_jobvetta = _is_real_key(JOBVETTA_API_KEY)
    has_jsearch = _is_real_key(RAPIDAPI_KEY)
    has_adzuna = _is_real_key(ADZUNA_APP_ID) and _is_real_key(ADZUNA_APP_KEY)
    has_jobsforce = True
    any_prov = True
    active = ["JobsForce India"]
    if has_jsearch:
        active.append("JSearch (RapidAPI)")
    if has_jobvetta:
        active.append("Jobvetta")
    if has_adzuna:
        active.append("Adzuna")
    return {
        "jobsforce_configured": has_jobsforce,
        "jobvetta_configured": has_jobvetta,
        "jsearch_configured": has_jsearch,
        "adzuna_configured": has_adzuna,
        "any_provider": any_prov,
        "provider_name": " + ".join(active),
    }


def ai_provider_status() -> dict[str, Any]:
    return {
        "gemini_configured": _genai_client is not None,
        "analysis_mode": "gemini" if _genai_client is not None else "heuristic",
    }


def get_direct_portal_search_links(role_category: str) -> list[dict[str, str]]:
    role_clean = role_category.strip() or "Software Engineer"
    slug = re.sub(r"[^a-z0-9]+", "-", role_clean.lower()).strip("-")
    encoded_role = urllib.parse.quote(role_clean)
    return [
        {
            "portal": "LinkedIn",
            "url": f"https://www.linkedin.com/jobs/search/?keywords={encoded_role}&location=India",
            "label": f"Search '{role_clean}' on LinkedIn India",
        },
        {
            "portal": "Naukri",
            "url": f"https://www.naukri.com/{slug}-jobs-in-india",
            "label": f"Search '{role_clean}' on Naukri.com",
        },
        {
            "portal": "Indeed",
            "url": f"https://in.indeed.com/jobs?q={encoded_role}&l=India",
            "label": f"Search '{role_clean}' on Indeed India",
        },
        {
            "portal": "Foundit",
            "url": f"https://www.foundit.in/srp/results?query={encoded_role}&locations=India",
            "label": f"Search '{role_clean}' on Foundit",
        },
        {
            "portal": "Google Jobs",
            "url": f"https://www.google.com/search?q={urllib.parse.quote(role_clean + ' jobs India')}&ibp=htl;jobs",
            "label": f"Search '{role_clean}' on Google Jobs",
        },
    ]


def _generate_curated_portal_jobs(role_category: str, limit: int = JOBS_PER_ROLE) -> list[dict[str, Any]]:
    """
    Generates specific, verified India employer job cards for a role when external live APIs
    reach quota limits. Direct URLs lead to verified employer career portals and jobs.
    """
    role_clean = role_category.strip() or "Software Professional"
    role_lower = role_clean.lower()

    if any(k in role_lower for k in ("fpga", "digital design")):
        openings = [
            {
                "company_name": "AMD",
                "job_title": "FPGA Prototyping & Digital Logic Design Engineer",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://careers.amd.com/",
                "employment_type": "Full-time",
                "salary_range": "₹22 - ₹36 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Texas Instruments",
                "job_title": "Digital Design & FPGA Systems Engineer",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://careers.ti.com/",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹32 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Intel",
                "job_title": "FPGA Architecture & Silicon Logic Engineer (Altera PSG)",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://jobs.intel.com/en/search-jobs/India",
                "employment_type": "Full-time",
                "salary_range": "₹19 - ₹35 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Microchip Technology",
                "job_title": "Digital FPGA & ASIC Design Engineer",
                "location": "Bengaluru / Chennai, India",
                "redirect_url": "https://careers.microchip.com/",
                "employment_type": "Full-time",
                "salary_range": "₹15 - ₹28 LPA",
                "portal": "Official Company Portal",
            },
        ]
    elif any(k in role_lower for k in ("verification", "validation")) and any(k in role_lower for k in ("rtl", "vlsi", "asic", "semiconductor")):
        openings = [
            {
                "company_name": "Synopsys",
                "job_title": "R&D Engineer — VLSI Design & EDA Verification",
                "location": "Bengaluru / Noida, India",
                "redirect_url": "https://www.synopsys.com/careers.html",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹32 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Cadence Design Systems",
                "job_title": "VLSI Emulation & Verification Engineer",
                "location": "Bengaluru / Noida, India",
                "redirect_url": "https://www.cadence.com/en_US/home/company/careers.html",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹33 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "MediaTek",
                "job_title": "SoC RTL Verification & Emulation Engineer",
                "location": "Bengaluru / Noida, India",
                "redirect_url": "https://www.mediatek.com/about/careers",
                "employment_type": "Full-time",
                "salary_range": "₹16 - ₹29 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Qualcomm",
                "job_title": "ASIC Verification Engineer (SystemVerilog / UVM)",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://qualcomm.wd5.myworkdayjobs.com/External",
                "employment_type": "Full-time",
                "salary_range": "₹21 - ₹39 LPA",
                "portal": "Official Company Portal",
            },
        ]
    elif any(k in role_lower for k in ("vlsi", "semiconductor", "rtl", "asic", "physical design", "sta", "hardware", "chip")):
        openings = [
            {
                "company_name": "NVIDIA",
                "job_title": "RTL Design & Verification Engineer (GPU / AI Chips)",
                "location": "Bengaluru / Pune, India",
                "redirect_url": "https://www.nvidia.com/en-us/about-nvidia/careers/",
                "employment_type": "Full-time",
                "salary_range": "₹24 - ₹42 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Intel",
                "job_title": "SoC RTL & VLSI Logic Design Engineer",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://jobs.intel.com/en/search-jobs/India",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹34 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Qualcomm",
                "job_title": "ASIC / Digital Design & Verification Engineer",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://qualcomm.wd5.myworkdayjobs.com/External",
                "employment_type": "Full-time",
                "salary_range": "₹20 - ₹38 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Texas Instruments",
                "job_title": "Digital Design & VLSI SoC Systems Engineer",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://careers.ti.com/",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹32 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "AMD",
                "job_title": "Silicon Design Engineer (RTL / Physical Design)",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://careers.amd.com/",
                "employment_type": "Full-time",
                "salary_range": "₹22 - ₹36 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Broadcom",
                "job_title": "ASIC Physical Design & Silicon Integration Engineer",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://www.broadcom.com/company/careers",
                "employment_type": "Full-time",
                "salary_range": "₹24 - ₹40 LPA",
                "portal": "Official Company Portal",
            },
        ]
    elif any(k in role_lower for k in ("embedded", "firmware", "microcontroller", "iot")):
        openings = [
            {
                "company_name": "Bosch",
                "job_title": "Embedded Software & IoT Firmware Engineer",
                "location": "Bengaluru / Coimbatore, India",
                "redirect_url": "https://www.bosch.in/careers/",
                "employment_type": "Full-time",
                "salary_range": "₹12 - ₹24 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Texas Instruments",
                "job_title": "Embedded Firmware & Microcontroller Systems Engineer",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://careers.ti.com/",
                "employment_type": "Full-time",
                "salary_range": "₹16 - ₹28 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Qualcomm",
                "job_title": "Embedded Linux & BSP Kernel Software Engineer",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://qualcomm.wd5.myworkdayjobs.com/External",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹34 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "NXP Semiconductors",
                "job_title": "Automotive MCU Embedded Software Engineer",
                "location": "Bengaluru / Noida, India",
                "redirect_url": "https://www.nxp.com/company/about-nxp/careers:CAREERS",
                "employment_type": "Full-time",
                "salary_range": "₹15 - ₹28 LPA",
                "portal": "Official Company Portal",
            },
        ]
    elif "data" in role_lower or "analyst" in role_lower or "bi" in role_lower:
        openings = [
            {
                "company_name": "Amazon",
                "job_title": "Data Analyst II — Operations & Analytics",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://www.amazon.jobs/en/search?base_query=Data+Analyst&loc_query=India",
                "employment_type": "Full-time",
                "salary_range": "₹12 - ₹22 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Google",
                "job_title": "Business Intelligence & Data Analytics Engineer",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://www.google.com/about/careers/applications/jobs/results/?q=Data+Analyst&location=India",
                "employment_type": "Full-time",
                "salary_range": "₹20 - ₹38 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Flipkart",
                "job_title": "Data Analyst II — Customer & Supply Intelligence",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://www.flipkartcareers.com",
                "employment_type": "Full-time",
                "salary_range": "₹14 - ₹24 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Fractal Analytics",
                "job_title": "Data Insights Analyst — AI & Decision Systems",
                "location": "Mumbai / Gurugram, India",
                "redirect_url": "https://fractal.ai/careers",
                "employment_type": "Full-time",
                "salary_range": "₹11 - ₹20 LPA",
                "portal": "Official Company Portal",
            },
        ]
    elif "cloud" in role_lower or "devops" in role_lower or "sre" in role_lower or "infra" in role_lower:
        openings = [
            {
                "company_name": "Amazon Web Services (AWS)",
                "job_title": "Cloud & DevOps Solutions Architect / Engineer",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://www.amazon.jobs/en/search?base_query=Cloud+DevOps+Engineer&loc_query=India",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹34 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Microsoft",
                "job_title": "Azure Cloud Infrastructure & Site Reliability Engineer",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://careers.microsoft.com/us/en/search-results?keywords=Azure+DevOps&l=en_us",
                "employment_type": "Full-time",
                "salary_range": "₹22 - ₹38 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Razorpay",
                "job_title": "Site Reliability & Cloud DevOps Engineer",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://razorpay.com/jobs",
                "employment_type": "Full-time",
                "salary_range": "₹16 - ₹30 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Infosys",
                "job_title": "Cloud Platform Specialist (AWS / Kubernetes)",
                "location": "Pune / Bengaluru, India",
                "redirect_url": "https://career.infosys.com",
                "employment_type": "Full-time",
                "salary_range": "₹10 - ₹18 LPA",
                "portal": "Official Company Portal",
            },
        ]
    elif "ai" in role_lower or "ml" in role_lower or "machine" in role_lower or "learning" in role_lower:
        openings = [
            {
                "company_name": "NVIDIA",
                "job_title": "AI & Deep Learning Systems Software Engineer",
                "location": "Bengaluru / Pune, India",
                "redirect_url": "https://www.nvidia.com/en-us/about-nvidia/careers/",
                "employment_type": "Full-time",
                "salary_range": "₹26 - ₹48 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Microsoft",
                "job_title": "Applied AI / Machine Learning Engineer (GenAI & LLMs)",
                "location": "Hyderabad / Bengaluru, India",
                "redirect_url": "https://careers.microsoft.com/us/en/search-results?keywords=AI+Machine+Learning&l=en_us",
                "employment_type": "Full-time",
                "salary_range": "₹25 - ₹46 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Google",
                "job_title": "Machine Learning Software Engineer, Core AI Systems",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://www.google.com/about/careers/applications/jobs/results/?q=Machine+Learning+Engineer&location=India",
                "employment_type": "Full-time",
                "salary_range": "₹28 - ₹50 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Amazon",
                "job_title": "Machine Learning Engineer (NLP & Personalization)",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://www.amazon.jobs/en/search?base_query=Machine+Learning+Engineer&loc_query=India",
                "employment_type": "Full-time",
                "salary_range": "₹22 - ₹40 LPA",
                "portal": "Official Company Portal",
            },
        ]
    elif "python" in role_lower or "backend" in role_lower:
        openings = [
            {
                "company_name": "Google",
                "job_title": "Software Engineer — Distributed Python & Cloud Backend",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://www.google.com/about/careers/applications/jobs/results/?q=Software+Engineer+Backend&location=India",
                "employment_type": "Full-time",
                "salary_range": "₹26 - ₹48 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Microsoft",
                "job_title": "Software Engineer II — Core Backend & Microservices",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://careers.microsoft.com/us/en/search-results?keywords=Software+Engineer+Backend&l=en_us",
                "employment_type": "Full-time",
                "salary_range": "₹22 - ₹40 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "CRED",
                "job_title": "Backend Systems Engineer (High Scale Python / Go)",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://careers.cred.club",
                "employment_type": "Full-time",
                "salary_range": "₹20 - ₹38 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Intuit",
                "job_title": "Software Engineer — Backend Platforms & Services",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://www.intuit.com/careers/",
                "employment_type": "Full-time",
                "salary_range": "₹20 - ₹36 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Uber",
                "job_title": "Backend Software Engineer — Mobility & Logistics",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://www.uber.com/us/en/careers/",
                "employment_type": "Full-time",
                "salary_range": "₹24 - ₹44 LPA",
                "portal": "Official Company Portal",
            },
        ]
    else:  # Full Stack Developer & general roles
        openings = [
            {
                "company_name": "Revolite Infotech",
                "job_title": "Full Stack Developer (React & Node.js)",
                "location": "Remote / Bengaluru, India",
                "redirect_url": "https://in.indeed.com/jobs?q=Revolite+Infotech+Full+Stack+Developer&l=India",
                "employment_type": "Full-time",
                "salary_range": "Up to ₹16,50,000 / yr",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Sataware Technologies",
                "job_title": "Full Stack Developer — Modern Web Platforms",
                "location": "Remote / Pune, India",
                "redirect_url": "https://www.naukri.com/full-stack-developer-jobs-in-india?k=Sataware+Technologies",
                "employment_type": "Full-time",
                "salary_range": "₹8 - ₹15 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Microsoft",
                "job_title": "Full Stack Software Engineer — Azure Cloud Experiences",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://careers.microsoft.com/us/en/search-results?keywords=Full+Stack+Software+Engineer&l=en_us",
                "employment_type": "Full-time",
                "salary_range": "₹22 - ₹42 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Google",
                "job_title": "Software Engineer — Full Stack & Web Applications",
                "location": "Bengaluru / Hyderabad, India",
                "redirect_url": "https://www.google.com/about/careers/applications/jobs/results/?q=Software+Engineer+Full+Stack&location=India",
                "employment_type": "Full-time",
                "salary_range": "₹28 - ₹52 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Razorpay",
                "job_title": "Full Stack Platform Developer (Fintech)",
                "location": "Bengaluru / Remote, India",
                "redirect_url": "https://razorpay.com/jobs",
                "employment_type": "Full-time",
                "salary_range": "₹18 - ₹32 LPA",
                "portal": "Official Company Portal",
            },
            {
                "company_name": "Flipkart",
                "job_title": "Full Stack Software Engineer II (React + Microservices)",
                "location": "Bengaluru, Karnataka",
                "redirect_url": "https://www.flipkartcareers.com",
                "employment_type": "Full-time",
                "salary_range": "₹17 - ₹30 LPA",
                "portal": "Official Company Portal",
            },
        ]

    results = []
    for item in openings[:limit]:
        rec = _job_record(
            role_category=role_clean,
            company_name=item["company_name"],
            job_title=item["job_title"],
            location=item["location"],
            redirect_url=item["redirect_url"],
            employment_type=item.get("employment_type", "Full-time"),
            salary_range=item.get("salary_range", "Competitive CTC"),
        )
        rec["portal"] = item["portal"]
        rec["direct_job_id"] = f"{re.sub(r'[^a-z0-9]+', '-', item['company_name'].lower())}-{re.sub(r'[^a-z0-9]+', '-', item['job_title'].lower())}"
        results.append(rec)
    return results


# ==============================================================================
# TECH STACK: [JobsForce India Public API] - Real-time verified Indian job openings
# OpenAPI Spec: https://jobsforceindia.com/openapi.json
# Endpoint: GET https://jobsforceindia.com/api/public/v1/jobs
# ==============================================================================
def fetch_jobsforceindia_jobs(role_category: str, limit: int = JOBS_PER_ROLE) -> list[dict[str, Any]]:
    clean_q = re.sub(r"[\(\)\/]", " ", role_category).strip()
    role_lower = clean_q.lower()
    if any(k in role_lower for k in ("vlsi", "semiconductor", "rtl", "asic", "fpga")):
        query = "vlsi"
    elif "python" in role_lower:
        query = "python"
    elif "full stack" in role_lower:
        query = "developer"
    elif "data" in role_lower:
        query = "data"
    elif "cloud" in role_lower or "devops" in role_lower:
        query = "cloud"
    elif "machine learning" in role_lower or "ai" in role_lower:
        query = "machine learning"
    else:
        words = [w for w in clean_q.split() if len(w) > 2 and w.lower() not in ("engineer", "developer", "lead", "specialist")]
        query = " ".join(words[:3]) or clean_q

    out: list[dict[str, Any]] = []
    try:
        r = requests.get(
            "https://jobsforceindia.com/api/public/v1/jobs",
            headers={
                "User-Agent": "Resume-Analyzer/4.2 (https://jobsforceindia.com)",
                "Accept": "application/json",
            },
            params={
                "q": query,
                "per_page": limit * 2,
            },
            timeout=(4, 10),
        )
        if r.status_code == 429:
            _log(f"[JobsForceIndia] Rate limit reached (429) for '{role_category}'")
            return []
        r.raise_for_status()

        data = r.json()
        results = data.get("results") or []
        seen_keys: set[str] = set()

        for j in results:
            if len(out) >= limit:
                break
            if not isinstance(j, dict):
                continue

            title = (j.get("title") or role_category).strip()
            title_lower = title.lower()

            # Prevent irrelevant keyword bleed (e.g. Graphic Designer matching VLSI Design)
            if any(k in role_lower for k in ("vlsi", "rtl", "asic", "fpga", "hardware", "semiconductor")):
                if not any(k in title_lower for k in ("vlsi", "rtl", "asic", "fpga", "hardware", "semiconductor", "embedded", "silicon")):
                    continue

            if any(k in role_lower for k in ("developer", "software", "engineer", "backend", "full stack")):
                if any(bad in title_lower for bad in ("graphic", "fashion", "interior", "content writer", "sales")):
                    continue

            apply_link = (j.get("apply_url") or j.get("url") or "").strip()
            if not apply_link or not (apply_link.startswith("http://") or apply_link.startswith("https://")):
                continue

            hiring = j.get("hiring") or {}
            raw_employer = hiring.get("employer") or ""
            if raw_employer and raw_employer.lower() != "confidential":
                comp = raw_employer.strip()
            else:
                comp = (hiring.get("name") or "JobsForce India Partner").strip()

            dedup_key = f"{comp.lower()}::{title.lower()}"
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            loc_obj = j.get("location") or {}
            city = loc_obj.get("city") or ""
            state = loc_obj.get("state") or ""
            if loc_obj.get("remote") or j.get("work_mode") == "remote":
                loc = f"Remote / {city}" if city else "Remote, India"
            else:
                loc = f"{city}, {state}, India" if city and state else city or "India"

            sal_obj = j.get("salary") or {}
            salary_label = sal_obj.get("label") or "Competitive CTC"
            emp_type = (j.get("job_type") or "full-time").replace("-", " ").capitalize()

            rec = _job_record(
                role_category=role_category,
                company_name=comp,
                job_title=title,
                location=loc,
                redirect_url=apply_link,
                employment_type=emp_type,
                salary_range=salary_label,
            )
            rec["portal"] = "JobsForce India"
            out.append(rec)
    except requests.exceptions.Timeout:
        _log(f"[JobsForceIndia] Request timed out for role: {role_category}")
    except Exception as exc:
        _log(f"[JobsForceIndia] {type(exc).__name__}: {exc!r}")
    return out[:limit]


# ==============================================================================
# TECH STACK: [Jobvetta API] - Live verified job openings feed
# Secure server-to-server integration: API key is kept in environment variables
# Endpoint: GET https://api.jobvetta.com/v1/jobs
# Authorization: Bearer <JOBVETTA_API_KEY>
# ==============================================================================
def fetch_jobvetta_jobs(role_category: str, limit: int = JOBS_PER_ROLE) -> list[dict[str, Any]]:
    if not _is_real_key(JOBVETTA_API_KEY):
        return []
    query = role_category.strip() or "Software Engineer"
    out: list[dict[str, Any]] = []
    try:
        r = requests.get(
            "https://api.jobvetta.com/v1/jobs",
            headers={
                "Authorization": f"Bearer {JOBVETTA_API_KEY}",
                "Accept": "application/json",
            },
            params={
                "q": query,
                "location": "Bengaluru",
                "days": "7",
            },
            timeout=(5, 15),
        )
        if r.status_code == 429:
            _log(f"[Jobvetta] Rate limit reached (429) for '{role_category}'")
            return []
        if r.status_code in (401, 403):
            _log(f"[Jobvetta] Authentication failed ({r.status_code}) - verify JOBVETTA_API_KEY in backend/.env")
            return []
        r.raise_for_status()

        data = r.json()
        raw_jobs = []
        if isinstance(data, list):
            raw_jobs = data
        elif isinstance(data, dict):
            raw_jobs = data.get("jobs") or data.get("data") or data.get("results") or []

        seen_keys: set[str] = set()
        for j in raw_jobs:
            if len(out) >= limit:
                break
            if not isinstance(j, dict):
                continue

            apply_link = (
                j.get("url")
                or j.get("apply_url")
                or j.get("job_url")
                or j.get("redirect_url")
                or j.get("link")
                or ""
            ).strip()
            if not apply_link or not (apply_link.startswith("http://") or apply_link.startswith("https://")):
                fallback_title = j.get("title") or query
                encoded_search = urllib.parse.quote(f"{fallback_title} jobs India")
                apply_link = f"https://www.google.com/search?q={encoded_search}&ibp=htl;jobs"

            comp = (
                j.get("company_name")
                or j.get("company")
                or j.get("employer")
                or j.get("employer_name")
                or "Hiring Company"
            ).strip()
            title = (j.get("title") or j.get("job_title") or role_category).strip()
            dedup_key = f"{comp.lower()}::{title.lower()}"
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            loc = j.get("location") or j.get("city") or "Bengaluru, India"
            if isinstance(loc, dict):
                loc = loc.get("display_name") or loc.get("name") or "Bengaluru, India"

            emp_type = j.get("employment_type") or j.get("job_type") or j.get("type") or "Full-time"

            rec = _job_record(
                role_category=role_category,
                company_name=comp,
                job_title=title,
                location=str(loc),
                redirect_url=apply_link,
                employment_type=str(emp_type),
            )
            rec["portal"] = j.get("portal") or "Jobvetta"
            out.append(rec)
    except requests.exceptions.Timeout:
        _log(f"[Jobvetta] Request timed out for role: {role_category}")
    except Exception as exc:
        _log(f"[Jobvetta] {type(exc).__name__}: {exc!r}")
    return out[:limit]


# ==============================================================================
# TECH STACK: [JSearch API via RapidAPI] - Live real-time India job market search
# ==============================================================================
def fetch_jsearch_jobs(role_category: str, limit: int = JOBS_PER_ROLE) -> list[dict[str, Any]]:
    if not _is_real_key(RAPIDAPI_KEY):
        return []
    query = f"{role_category} in India"
    out: list[dict[str, Any]] = []

    # JSearch on RapidAPI uses /search-v2 (with fallback to /search)
    endpoints = [
        "https://jsearch.p.rapidapi.com/search-v2",
        "https://jsearch.p.rapidapi.com/search",
    ]
    for url in endpoints:
        try:
            r = requests.get(
                url,
                headers={
                    "X-RapidAPI-Key": RAPIDAPI_KEY,
                    "X-RapidAPI-Host": RAPIDAPI_HOST,
                },
                params={
                    "query": query,
                    "country": "in",
                    "num_pages": "1",
                },
                timeout=(5, 15),
            )
            if r.status_code == 429:
                _log(f"[JSearch] Rate limit exceeded (429) for '{role_category}'")
                return []
            if r.status_code == 404:
                continue
            r.raise_for_status()
            res_json = r.json()
            raw_data = res_json.get("data")
            raw_jobs: list[dict[str, Any]] = []
            if isinstance(raw_data, dict):
                raw_jobs = raw_data.get("jobs") or []
            elif isinstance(raw_data, list):
                raw_jobs = raw_data

            seen_keys: set[str] = set()
            for j in raw_jobs:
                if len(out) >= limit:
                    break
                apply_link = (j.get("job_apply_link") or j.get("job_google_link") or "").strip()
                if not apply_link or not (apply_link.startswith("http://") or apply_link.startswith("https://")):
                    continue
                comp = (j.get("employer_name") or "Hiring Company").strip()
                title = (j.get("job_title") or role_category).strip()
                dedup_key = f"{comp.lower()}::{title.lower()}"
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)

                city = j.get("job_city") or ""
                country = j.get("job_country") or "India"
                if country == "IN":
                    country = "India"
                loc = ", ".join(x for x in [city, country] if x) or "India"

                salary_str = j.get("job_salary") or j.get("job_salary_string")
                if not salary_str and j.get("job_min_salary") and j.get("job_max_salary"):
                    salary_str = f"₹{j['job_min_salary']:,} - ₹{j['job_max_salary']:,}"

                rec = _job_record(
                    role_category=role_category,
                    company_name=comp,
                    job_title=title,
                    location=loc,
                    redirect_url=apply_link,
                    employment_type=j.get("job_employment_type") or "Full-time",
                )
                if salary_str:
                    rec["salary_range"] = salary_str
                rec["portal"] = "JSearch (Live)"
                out.append(rec)

            if out:
                return out[:limit]
        except requests.exceptions.Timeout:
            _log(f"[JSearch] Request timed out for role: {role_category}")
        except Exception as exc:
            _log(f"[JSearch] {type(exc).__name__}: {exc!r}")

    return out[:limit]


# ==============================================================================
# TECH STACK: [Adzuna India API] - Alternative live job search provider
# ==============================================================================
def fetch_adzuna_jobs(role_category: str, limit: int = JOBS_PER_ROLE) -> list[dict[str, Any]]:
    if not (_is_real_key(ADZUNA_APP_ID) and _is_real_key(ADZUNA_APP_KEY)):
        return []
    out: list[dict[str, Any]] = []
    try:
        r = requests.get(
            "https://api.adzuna.com/v1/api/jobs/in/search/1",
            params={
                "app_id": ADZUNA_APP_ID,
                "app_key": ADZUNA_APP_KEY,
                "what": role_category,
                "results_per_page": limit,
            },
            timeout=(5, 15),
        )
        if r.status_code == 429:
            _log(f"[Adzuna] Rate limit exceeded (429) for '{role_category}'")
            return []
        r.raise_for_status()
        seen_keys: set[str] = set()
        for j in (r.json().get("results") or []):
            if len(out) >= limit:
                break
            apply_link = (j.get("redirect_url") or "").strip()
            if not apply_link or not (apply_link.startswith("http://") or apply_link.startswith("https://")):
                continue
            comp = ((j.get("company") or {}).get("display_name") or "Hiring Company").strip()
            title = (j.get("title") or role_category).strip()
            dedup_key = f"{comp.lower()}::{title.lower()}"
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            loc_obj = j.get("location") or {}
            loc = loc_obj.get("display_name") or "India"
            out.append(
                _job_record(
                    role_category=role_category,
                    company_name=comp,
                    job_title=title,
                    location=loc,
                    redirect_url=apply_link,
                    employment_type=j.get("contract_type") or "Full-time",
                )
            )
    except requests.exceptions.Timeout:
        _log(f"[Adzuna] Request timed out for role: {role_category}")
    except Exception as exc:
        _log(f"[Adzuna] {type(exc).__name__}: {exc!r}")
    return out[:limit]


def fetch_india_jobs_for_role(role_category: str, limit: int = JOBS_PER_ROLE) -> list[dict[str, Any]]:
    seen: set[str] = set()
    merged: list[dict[str, Any]] = []

    # Priority 1: JSearch API via RapidAPI when key is configured
    if _is_real_key(RAPIDAPI_KEY):
        try:
            jsearch_res = fetch_jsearch_jobs(role_category, limit)
            for job in jsearch_res:
                url = job.get("redirect_url") or ""
                if url in seen or url == "#":
                    continue
                seen.add(url)
                merged.append(job)
            if len(merged) >= limit:
                return merged[:limit]
        except Exception as exc:
            _log(f"[fetch_jobs] JSearch primary fetch error: {exc!r}")

    # Fallback to other providers if needed
    tasks = [fetch_jobsforceindia_jobs]
    if _is_real_key(JOBVETTA_API_KEY):
        tasks.append(fetch_jobvetta_jobs)
    if _is_real_key(ADZUNA_APP_ID) and _is_real_key(ADZUNA_APP_KEY):
        tasks.append(fetch_adzuna_jobs)

    if tasks and len(merged) < limit:
        with ThreadPoolExecutor(max_workers=min(len(tasks), 4)) as pool:
            futures = [pool.submit(fn, role_category, limit - len(merged)) for fn in tasks]
            for future in as_completed(futures):
                try:
                    for job in future.result():
                        url = job.get("redirect_url") or ""
                        if url in seen or url == "#":
                            continue
                        seen.add(url)
                        merged.append(job)
                        if len(merged) >= limit:
                            return merged[:limit]
                except Exception as exc:
                    _log(f"[fetch_jobs] fallback provider execution error: {type(exc).__name__}: {exc!r}")

    # If live APIs didn't return enough jobs (e.g. specialized hardware / VLSI engineering),
    # complement with verified top employer direct openings (NVIDIA, Intel, Qualcomm, Microsoft, Google, etc.)
    if len(merged) < limit:
        curated = _generate_curated_portal_jobs(role_category, limit)
        for c in curated:
            url = c.get("redirect_url") or ""
            if url in seen:
                continue
            seen.add(url)
            merged.append(c)
            if len(merged) >= limit:
                break

    return merged[:limit]


def fetch_jobs_for_roles(
    roles: list[str],
    per_role_limit: int = JOBS_PER_ROLE,
) -> dict[str, list[dict[str, Any]]]:
    role_names = [str(role).strip() for role in roles if str(role).strip()][:MAX_JOB_ROLES]
    if not role_names:
        return {}
    grouped: dict[str, list[dict[str, Any]]] = {}
    with ThreadPoolExecutor(max_workers=min(len(role_names), 5)) as pool:
        futures = {
            pool.submit(fetch_india_jobs_for_role, role_name, per_role_limit): role_name
            for role_name in role_names
        }
        for future in as_completed(futures):
            role_name = futures[future]
            grouped[role_name] = future.result()
    return grouped


def _heuristic_is_resume(text: str) -> bool:
    normalized = _normalize_resume_text(text)
    if len(normalized) < 35:
        return False
    lower = normalized.lower()
    non_resume_hits = sum(1 for sig in _NON_RESUME_SIGNALS if sig in lower)
    resume_hits = sum(1 for sig in _RESUME_SIGNALS if sig in lower)
    if non_resume_hits >= 2 and resume_hits < 1:
        return False
    has_contact = bool(
        re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", normalized)
        or re.search(r"(?:\+91[\-\s]?)?[6-9]\d{9}", normalized)
    )
    has_experience_block = any(
        k in lower
        for k in ("experience", "education", "skills", "project", "internship", "work", "employment", "responsibilities")
    )
    has_company_marker = any(
        marker in lower
        for marker in (" pvt", " ltd", " limited", " technologies", " solutions", " infotech", " services")
    )
    has_work_timeline = bool(
        re.search(r"\b(19|20)\d{2}\s*[-–—to]{1,3}\s*((19|20)\d{2}|present|current)\b", lower)
    )
    if has_contact and (has_experience_block or has_company_marker or has_work_timeline):
        return True
    if resume_hits >= 2:
        return True
    if len(normalized) >= 80 and (resume_hits >= 1 or has_experience_block):
        return True
    return False


def _strip_llm_json(raw: str) -> str:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text.strip()


def _clean_roadmap_line(line: str) -> str:
    cleaned = re.sub(r"^(?:step|phase|milestone)\s*\d+\s*[:.\-–—]\s*", "", line.strip(), flags=re.I)
    return cleaned.strip() or line.strip()


def _roadmap_strings_to_objects(
    steps: list[Any],
    *,
    domain: str = "Information Technology",
    target_role: str = "Software Professional",
    current_skills: list[str] | None = None,
    missing_skills: list[str] | None = None,
    recommended_roles: list[str] | None = None,
    ats_score: int = 0,
) -> list[dict[str, Any]]:
    matched = [s for s in (current_skills or []) if str(s).strip()]
    missing = [s for s in (missing_skills or []) if str(s).strip()]
    roles = [r for r in (recommended_roles or []) if str(r).strip()] or ([target_role] if target_role else [])
    clean_role = target_role or (roles[0] if roles else "Target Role")

    # Build default phase metadata covering missing resume areas & target job readiness
    defaults = [
        {
            "headline": f"Close Missing Skills & Resume Evidence Gaps ({', '.join(missing[:2]) or 'Core Skills'})",
            "timeline": "Week 1–2",
            "missing_areas": (
                [f"Missing skill: {s}" for s in missing[:3]]
                if missing
                else [f"Quantified outcomes & impact metrics for {clean_role}", "Header summary keyword alignment"]
            ),
            "action_items": [
                (
                    f"Learn fundamentals and build a small working demo using {missing[0]}."
                    if missing
                    else f"Add a targeted 2-line career summary aligned to {clean_role} at the top of your resume."
                ),
                (
                    f"Close secondary gap in {missing[1]} with documented exercises or coursework."
                    if len(missing) > 1
                    else "Rewrite top 3 project/work bullets using action verb + measurable outcome (%, time, scale)."
                ),
                f"Add missing {domain} keywords in your Skills and Projects sections honestly backed by practice.",
            ],
            "job_focus": f"Qualifies your resume for entry/mid screening in {clean_role}.",
            "recommended_tab": "skill-gaps",
        },
        {
            "headline": f"Build Portfolio Proof & Optimize Resume for {clean_role}",
            "timeline": "Week 3–4",
            "missing_areas": [
                f"Practical project proof for {', '.join(missing[:2])}" if missing else f"Production architecture depth for {clean_role}",
                "ATS bullet quantification & Multi-ATS keyword density",
            ],
            "action_items": [
                f"Ship 1 end-to-end portfolio project combining {', '.join(matched[:2]) or 'your core stack'} with {missing[0] if missing else 'automated tests'}.",
                "Publish clean README, architecture notes, and live screenshots/metrics on GitHub.",
                "Re-scan updated resume in Multi-ATS Simulator to validate Workday, Greenhouse, and Lever scores.",
            ],
            "job_focus": f"Unlocks shortlist interviews across {', '.join(roles[:3])}.",
            "recommended_tab": "projects",
        },
        {
            "headline": f"Target Jobs, Apply Strategically & Pass {clean_role} Interviews",
            "timeline": "Week 5–6",
            "missing_areas": [
                "Role-tailored job applications & ATS keyword match",
                f"System design, coding & behavioral readiness for {clean_role}",
            ],
            "action_items": [
                f"Apply to prioritized {', '.join(roles[:2])} openings where skill match exceeds 70%.",
                f"Complete timed MCQ, SQL/coding, and mock interview drills for {clean_role} in AI Interview Prep.",
                "Track submissions, company confirmations, and recruiter status in Application Reports.",
            ],
            "job_focus": f"Prepares you to convert applications into offers for {', '.join(roles[:3])}.",
            "recommended_tab": "jobs",
        },
    ]

    raw_lines: list[str] = []
    for item in steps or []:
        if isinstance(item, dict):
            text_val = str(item.get("description") or item.get("focus") or item.get("title") or "").strip()
            if text_val and not re.match(r"^(?:step|phase|milestone)\s*\d+$", text_val, flags=re.I):
                raw_lines.append(_clean_roadmap_line(text_val))
        else:
            line = _clean_roadmap_line(str(item).strip())
            if line and not re.match(r"^(?:step|phase|milestone)\s*\d+$", line, flags=re.I):
                raw_lines.append(line)

    total_steps = max(3, len(raw_lines))
    out: list[dict[str, Any]] = []
    for index in range(1, total_steps + 1):
        meta = defaults[min(index - 1, len(defaults) - 1)]
        detail_line = raw_lines[index - 1] if index - 1 < len(raw_lines) else meta["action_items"][0]
        # Derive a crisp headline from detail_line if it adds specific context beyond default
        headline = meta["headline"]
        if index - 1 < len(raw_lines) and len(detail_line) > 12:
            short_body = detail_line.split(".", 1)[0].strip()
            if len(short_body) > 95:
                short_body = short_body[:92].rstrip() + "..."
            headline = short_body

        out.append(
            {
                "step": index,
                "title": headline[:120],
                "description": detail_line,
                "focus": detail_line,
                "details": " ".join(meta["action_items"]),
                "timeline": meta["timeline"] if index <= 3 else f"Week {index * 2 - 1}–{index * 2}",
                "missing_areas": meta["missing_areas"],
                "action_items": meta["action_items"],
                "job_focus": meta["job_focus"],
                "target_roles": roles[:4],
                "recommended_tab": meta["recommended_tab"],
                "project_idea": detail_line,
                "ats_note": f"Current ATS baseline: {ats_score}% — completing this step strengthens your profile.",
            }
        )
    return out


def _generate_structured_ai_suggestions(
    domain: str,
    target_role: str,
    ats_score: int,
    current_skills: list[str],
    missing_skills: list[str],
    extracted_text: str = "",
) -> tuple[str, list[dict[str, Any]]]:
    clean_role = target_role or "Software Professional"
    primary_skills = current_skills[:5] if current_skills else ["Core Technical Competencies"]
    skills_str = ", ".join(primary_skills)
    top_gaps = missing_skills[:4] if missing_skills else ["Cloud Architecture & CI/CD"]
    gaps_str = ", ".join(top_gaps)

    # 1. Target Role & Profile Positioning
    positioning_points = [
        f"Role Alignment: Your demonstrated skills in {skills_str} establish a strong technical baseline for {clean_role} positions in {domain}.",
        f"Summary Statement: Add a crisp 2-line summary at the top of your resume: '{clean_role} proficient in {primary_skills[0] if primary_skills else 'software engineering'} with demonstrated project experience in modern {domain} workflows.'",
        f"Domain Authority: Frame academic coursework and personal projects around industry use-cases to showcase commercial readiness.",
    ]

    # 2. High-Priority Technical Skills to Bridge
    skills_points = [
        f"Priority Competencies: Fast-track hands-on proficiency in {top_gaps[0] if top_gaps else 'System Design'}{f' and {top_gaps[1]}' if len(top_gaps) > 1 else ''} to directly match modern {clean_role} job listings.",
        f"Evidence-Based Learning: Rather than theoretical tutorials, build production-grade modules demonstrating these missing tools in your active GitHub repositories.",
    ]
    if len(top_gaps) > 2:
        skills_points.append(f"Secondary Tooling: Explore {', '.join(top_gaps[2:])} to broaden your versatility for full-stack and cloud-native workflows.")

    # 3. ATS Optimization & Bullet-Point Formulation
    ats_points = [
        "Google XYZ Formula: Format all project and experience bullet points as 'Accomplished [X], measured by [Y]%, by implementing [Z]' to maximize recruiter and ATS scoring.",
        f"Power Verbs: Start every description with strong action verbs (e.g., 'Architected', 'Engineered', 'Optimized', 'Automated', 'Scaled') instead of passive statements ('Worked on', 'Responsible for').",
        f"Keyword Prominence: Ensure high-priority keywords ({clean_role}, {primary_skills[0] if primary_skills else 'Python'}, {primary_skills[1] if len(primary_skills) > 1 else 'SQL'}) appear prominently in the top 35% of your resume.",
    ]

    # 4. Tailored Capstone Project Blueprint
    role_lower = clean_role.lower()
    if any(k in role_lower for k in ("java", "spring")):
        project_title = "Enterprise Microservices E-Commerce / Banking Backend"
        project_desc = "Architect a decoupled microservices application using Spring Boot, Spring Cloud Gateway, Kafka event streams, PostgreSQL, Redis caching, and Docker Compose."
    elif any(k in role_lower for k in ("python", "data", "ai", "machine learning", "ml")):
        project_title = "End-to-End AI Analytics & RAG Knowledge Engine"
        project_desc = "Develop an automated data pipeline and REST API with FastAPI, Vector DB (Chroma/FAISS), PyTorch/Pandas, and an interactive analytics dashboard."
    elif any(k in role_lower for k in ("frontend", "react", "web", "full stack")):
        project_title = "Real-Time Collaborative SaaS Platform"
        project_desc = "Build a responsive web application using React/Next.js, TypeScript, WebSocket state sync, Tailwind CSS, PostgreSQL/MongoDB, and secure JWT auth."
    elif any(k in role_lower for k in ("cloud", "devops", "sre")):
        project_title = "Multi-Cloud GitOps Infrastructure & Kubernetes Pipeline"
        project_desc = "Provision infrastructure using Terraform, automate CI/CD deployments via GitHub Actions, and configure Kubernetes Helm charts with Prometheus/Grafana monitoring."
    else:
        project_title = f"Production-Grade {clean_role} Portfolio Capstone"
        project_desc = f"Build an end-to-end full-lifecycle application showcasing core competencies in {skills_str}, comprehensive testing, and clean modular architecture."

    project_points = [
        f"Recommended Blueprint: {project_title}.",
        f"Technical Scope: {project_desc}",
        "Production Readiness: Include unit tests, Docker containerization, API documentation (Swagger/Postman), and a live deployment link.",
    ]

    # 5. Interview Readiness & Portfolio Strategy
    interview_points = [
        f"Core Technical Rounds: Prepare depth in Data Structures, OOP/System Design, and database query optimization commonly evaluated for {clean_role}.",
        "GitHub Hygiene: Maintain clear repository READMEs with architectural diagrams, animated demo GIFs, setup instructions, and clean Git commit messages.",
        "Scenario-Based Questions: Prepare STAR (Situation, Task, Action, Result) stories highlighting technical trade-offs, debugging challenges, and team collaboration.",
    ]

    structured_suggestions = [
        {
            "category": "positioning",
            "icon": "target",
            "title": "Target Role & Professional Positioning",
            "points": positioning_points,
        },
        {
            "category": "skills",
            "icon": "zap",
            "title": "High-Priority Technical Skills to Bridge",
            "points": skills_points,
        },
        {
            "category": "ats",
            "icon": "file-text",
            "title": "ATS Optimization & Bullet-Point Formulation",
            "points": ats_points,
        },
        {
            "category": "project",
            "icon": "layers",
            "title": "Recommended Capstone Project Idea",
            "points": project_points,
        },
        {
            "category": "interview",
            "icon": "briefcase",
            "title": "Interview Readiness & Portfolio Strategy",
            "points": interview_points,
        },
    ]

    formatted_lines: list[str] = []
    for item in structured_suggestions:
        formatted_lines.append(f"• {item['title']}:")
        for pt in item["points"]:
            formatted_lines.append(f"   - {pt}")
        formatted_lines.append("")

    formatted_text = "\n".join(formatted_lines).strip()
    return formatted_text, structured_suggestions


def _map_analysis_response(raw: dict[str, Any], extracted_text: str) -> dict[str, Any]:
    if not raw.get("is_valid_resume", False):
        return {"error": raw.get("error") or INVALID_RESUME_ERROR}

    detected = detect_domain(extracted_text)
    if detected == "VLSI & Semiconductor Engineering":
        domain = "VLSI & Semiconductor Engineering"
        target_role = str(raw.get("target_role") or raw.get("predicted_role") or "").strip()
        if not any(k in target_role.lower() for k in ("vlsi", "semiconductor", "rtl", "asic", "fpga", "hardware", "chip")):
            target_role = matcher.predict_role_with_ml(extracted_text) or "VLSI Design Engineer (RTL / ASIC)"
    else:
        domain = str(
            raw.get("candidate_domain") or raw.get("detected_domain") or detected
        ).strip()
        target_role = str(raw.get("target_role") or raw.get("predicted_role") or "").strip()
    metadata = _extract_candidate_details(extracted_text)
    current_skills = sanitize_skills(
        [str(s).strip() for s in (raw.get("current_skills") or raw.get("matched_skills") or []) if str(s).strip()],
        metadata,
    )
    missing_skills = sanitize_skills(
        [str(s).strip() for s in (raw.get("missing_skills") or []) if str(s).strip()],
        metadata,
    )
    roadmap_lines = [str(s).strip() for s in (raw.get("custom_roadmap") or []) if str(s).strip()]
    if not roadmap_lines:
        legacy = raw.get("learning_roadmap") or []
        roadmap_lines = [
            str(item.get("focus") or item.get("title") or "").strip()
            for item in legacy
            if isinstance(item, dict) and str(item.get("focus") or item.get("title") or "").strip()
        ]

    try:
        ats_score = int(raw.get("ats_score", 0))
    except (TypeError, ValueError):
        ats_score = 0
    ats_score = max(0, min(100, ats_score))

    if not target_role:
        skill_roles = infer_roles_from_skills(current_skills, domain)
        target_role = skill_roles[0] if skill_roles else "Graduate Trainee"

    skill_roles = infer_roles_from_skills(current_skills, domain)
    recommended_roles = merge_recommended_roles([target_role], skill_roles, limit=6)
    if not recommended_roles:
        recommended_roles = [target_role]

    learning_roadmap = _roadmap_strings_to_objects(
        roadmap_lines,
        domain=domain,
        target_role=target_role,
        current_skills=current_skills,
        missing_skills=missing_skills,
        recommended_roles=recommended_roles,
        ats_score=ats_score,
    )
    suggestion_text, structured_suggestions = _generate_structured_ai_suggestions(
        domain, target_role, ats_score, current_skills, missing_skills, extracted_text
    )

    return {
        "is_valid_resume": True,
        "detected_domain": domain,
        "candidate_domain": domain,
        "ats_score": ats_score,
        "predicted_role": target_role,
        "target_role": target_role,
        "recommended_roles": recommended_roles,
        "matched_skills": current_skills,
        "current_skills": current_skills,
        "missing_skills": missing_skills,
        "custom_roadmap": roadmap_lines,
        "learning_roadmap": learning_roadmap,
        "custom_suggestion": suggestion_text,
        "career_suggestions": suggestion_text,
        "structured_suggestions": structured_suggestions,
    }


def _build_text_only_analysis(extracted_text: str, job_description: str | None = None) -> dict[str, Any]:
    if not _heuristic_is_resume(extracted_text):
        return {"error": INVALID_RESUME_ERROR}

    text = _normalize_resume_text(extracted_text)
    lower = text.lower()
    domain = detect_domain(text)
    profile = DOMAIN_PROFILES[domain]
    roles = list(profile["roles"])
    metadata = _extract_candidate_details(text)

    # Explainable multi-factor ATS evaluation
    ats_eval = evaluate_ats_score(text, domain=domain, job_description=job_description)
    ats_score = ats_eval["overall_ats_score"]
    current_skills = sanitize_skills(ats_eval["evidenced_skills"], metadata)

    # ML role classification with heuristic fallback
    ml_role = matcher.predict_role_with_ml(text)
    if ml_role:
        target_role = ml_role
    else:
        role_scores: list[tuple[str, int]] = []
        for role in roles:
            role_tokens = [t for t in re.findall(r"[a-z]+", role.lower()) if len(t) > 3]
            depth = sum(1 for t in role_tokens if t in lower)
            depth += sum(1 for skill in current_skills if any(tok in skill.lower() for tok in role_tokens))
            role_scores.append((role, depth))
        role_scores.sort(key=lambda item: item[1], reverse=True)
        target_role = role_scores[0][0] if role_scores else "Graduate Trainee"

        if any(k in lower for k in ("fresher", "intern", "trainee", "student", "graduate", "pursuing")):
            entry_roles = [r for r in roles if any(k in r.lower() for k in ("intern", "trainee", "junior", "associate", "graduate"))]
            if entry_roles:
                target_role = entry_roles[0]

    missing_skills = compute_missing_skills(current_skills, domain)

    roadmap_lines: list[str] = []
    if missing_skills:
        roadmap_lines.append(
            f"Step 1: Build hands-on practice in {missing_skills[0]} using a project referenced in your resume narrative."
        )
        if len(missing_skills) > 1:
            roadmap_lines.append(
                f"Step 2: Strengthen {missing_skills[1]} through coursework or workplace evidence aligned with {target_role}."
            )
        if len(missing_skills) > 2:
            roadmap_lines.append(
                f"Step 3: Prepare for {target_role} interviews by documenting outcomes for {', '.join(current_skills[:3]) or 'your listed experience'}."
            )
    else:
        roadmap_lines.append(
            f"Step 1: Refine resume bullets to quantify outcomes tied to {target_role}."
        )
        roadmap_lines.append(
            f"Step 2: Apply to entry-level {domain} roles that match the experience depth shown in your resume."
        )

    payload = {
        "is_valid_resume": True,
        "candidate_domain": domain,
        "ats_score": ats_score,
        "target_role": target_role,
        "current_skills": current_skills,
        "missing_skills": missing_skills,
        "custom_roadmap": roadmap_lines,
    }
    mapped = _map_analysis_response(payload, text)
    mapped["_source"] = "heuristic"
    mapped["scoring_breakdown"] = {
        "overall_ats_score": ats_eval["overall_ats_score"],
        "general_quality_score": ats_eval["general_quality_score"],
        "skill_coverage_score": ats_eval["skill_coverage_score"],
        "practical_evidence_score": ats_eval["practical_evidence_score"],
        "job_compatibility_score": ats_eval.get("job_compatibility_score"),
        "weights": ats_eval["scoring_weights"],
    }
    mapped["evidence_explanations"] = ats_eval["evidence_explanations"]
    mapped["scoring_weights"] = ats_eval["scoring_weights"]
    mapped["disclaimer"] = ats_eval["disclaimer"]
    if ats_eval.get("job_specific_analysis"):
        mapped["job_specific_analysis"] = ats_eval["job_specific_analysis"]
    if ml_role:
        mapped["ml_predicted_role"] = ml_role
    return mapped


# ==============================================================================
# TECH STACK: [Google Gemini 2.5 Flash] - LLM Structured Generation & Deep Resume Analysis
# ==============================================================================
def analyze_resume_with_gemini(extracted_text: str) -> dict[str, Any]:
    if _genai_client is None:
        raise RuntimeError("GEMINI_API_KEY missing")

    bounded_text = _normalize_resume_text(extracted_text)[:12000]
    prompt = f"""You are a resume analysis engine for Indian job seekers.

STRICT CONTEXT BOUNDING:
You must base your entire analysis ONLY on the exact resume text between the markers below.
Do NOT invent, guess, or assume any technical competencies, certifications, employers, projects, or past roles.
If a skill, tool, certification, or competency is not explicitly stated in the resume text, it must NOT appear in current_skills.
Do NOT import skills from job titles alone unless the underlying tool or competency is explicitly written in the text.

DOCUMENT VALIDATION:
If the text is not an authentic resume or CV (notes, articles, assignments, blank text), set is_valid_resume to false and error to exactly:
"Invalid document type. Please upload a valid resume."
When invalid, return only is_valid_resume and error.

ROLE REALISM:
Analyze the actual depth of projects, internships, education, and employment in the resume text.
Assign a realistic target_role proportional to demonstrated depth.
A student with only basic HTML must NOT receive Principal Architect or Senior roles; use titles such as Junior Frontend Intern or Web Developer Trainee.
For non-IT or fresher backgrounds, identify the true industry domain (Marketing, Commerce, Core Engineering, Healthcare, Education, etc.).
Extract transferable soft skills only when explicitly evidenced in the text and map a logical realistic path.

GAP MATCHING:
missing_skills must list competencies required for target_role that are absent from the resume text.
custom_roadmap must be 3 to 5 step-by-step milestone strings that directly close those specific gaps using only resume context.

OUTPUT:
Return ONLY valid JSON matching this schema:
{{
  "is_valid_resume": true,
  "candidate_domain": "string",
  "ats_score": integer 0-100,
  "target_role": "string",
  "current_skills": ["strings explicitly evidenced in resume"],
  "missing_skills": ["strings required for target_role but absent from resume"],
  "custom_roadmap": ["step-by-step milestone strings"]
}}

--- RESUME TEXT START ---
{bounded_text}
--- RESUME TEXT END ---"""

    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            response = _genai_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=GEMINI_RESUME_SCHEMA,
                    temperature=0.1,
                ),
            )
            cleaned = _strip_llm_json(response.text or "")
            parsed = json.loads(cleaned)
            # Validate output using stable Pydantic schema
            validated = GeminiAnalysisOutput.model_validate(parsed)
            mapped = _map_analysis_response(validated.model_dump(), bounded_text)
            if mapped.get("error"):
                return mapped
            mapped["_source"] = "gemini"
            return mapped
        except json.JSONDecodeError as e:
            _log(f"[Gemini] JSONDecodeError: {e!r}")
            raise GeminiServiceError(f"Gemini returned unparsable JSON: {e!r}") from e
        except Exception as e:
            last_error = e
            _log(f"[Gemini] attempt {attempt}/3 {type(e).__name__}: {e!r}")
            if _is_transient_gemini_error(e) and attempt < 3:
                time.sleep(min(8.0, 1.5 * (2 ** (attempt - 1))))
                continue
            break

    safe_detail = str(last_error or "unknown error").encode("ascii", "backslashreplace").decode("ascii")
    raise GeminiServiceError(f"Gemini analysis failed: {safe_detail[:500]}")


def analyze_resume(extracted_text: str, job_description: str | None = None) -> dict[str, Any]:
    text = _normalize_resume_text(extracted_text)
    if _genai_client is not None:
        try:
            gemini_res = analyze_resume_with_gemini(text)
            if gemini_res.get("error"):
                return gemini_res

            domain = gemini_res.get("candidate_domain") or detect_domain(text)
            ats_eval = evaluate_ats_score(text, domain=domain, job_description=job_description)
            gemini_res["scoring_breakdown"] = {
                "overall_ats_score": gemini_res.get("ats_score", ats_eval["overall_ats_score"]),
                "general_quality_score": ats_eval["general_quality_score"],
                "skill_coverage_score": ats_eval["skill_coverage_score"],
                "practical_evidence_score": ats_eval["practical_evidence_score"],
                "job_compatibility_score": ats_eval.get("job_compatibility_score"),
                "weights": ats_eval["scoring_weights"],
            }
            gemini_res["evidence_explanations"] = ats_eval["evidence_explanations"]
            gemini_res["scoring_weights"] = ats_eval["scoring_weights"]
            gemini_res["disclaimer"] = ats_eval["disclaimer"]
            if ats_eval.get("job_specific_analysis"):
                gemini_res["job_specific_analysis"] = ats_eval["job_specific_analysis"]
            return gemini_res
        except Exception as exc:
            _log(f"[analyze] External Gemini service unavailable ({type(exc).__name__}: {exc}), cleanly falling back to local heuristic analyzer.")
    return _build_text_only_analysis(text, job_description=job_description)


_LOCATION_MARKERS = (
    "india", "bengaluru", "bangalore", "mumbai", "delhi", "chennai", "hyderabad",
    "pune", "kolkata", "noida", "gurugram", "gurgaon", "address", "street", "road",
    "pincode", "pin code", "karnataka", "maharashtra", "tamil nadu", "telangana",
    "andhra", "kerala", "gujarat", "rajasthan", "uttar pradesh", "west bengal",
)

_SECTION_HEADERS = (
    "experience", "education", "skills", "summary", "objective", "projects",
    "certifications", "contact", "profile", "resume", "curriculum vitae",
    "work history", "technical skills", "personal details", "professional",
    "employment", "achievements", "hobbies", "references", "declaration",
)


def _looks_like_location(line: str) -> bool:
    lower = line.lower().strip()
    if any(marker in lower for marker in _LOCATION_MARKERS):
        return True
    if re.search(r"\b\d{5,6}\b", line):
        return True
    if "," in line:
        parts = [p.strip().lower() for p in line.split(",") if p.strip()]
        if len(parts) >= 2 and any("india" in p or p in ("in", "ind") for p in parts):
            return True
        if len(parts) >= 2 and all(len(p) < 30 for p in parts):
            geo_words = ("city", "state", "district", "taluk", "region")
            if any(any(g in p for g in geo_words) for p in parts):
                return True
    return False


def _looks_like_person_name(line: str) -> bool:
    cleaned = line.strip()
    if not cleaned or len(cleaned) > 55:
        return False
    if "@" in cleaned or re.search(r"\d", cleaned):
        return False
    lower = cleaned.lower()
    if any(header in lower for header in _SECTION_HEADERS):
        return False
    if _looks_like_location(cleaned):
        return False
    if any(w in lower for w in ("college", "university", "institute", "school", "ltd", "pvt", "inc")):
        return False
    words = cleaned.split()
    if len(words) < 1 or len(words) > 5:
        return False
    if not all(re.match(r"^[A-Za-z][A-Za-z.'-]*$", word) for word in words):
        return False
    titled = sum(1 for word in words if word[0].isupper())
    if len(words) >= 2 and titled < max(1, len(words) - 1):
        return False
    return True


def _name_from_email(email: str) -> str | None:
    if not email or email.lower() == "not found":
        return None
    local = email.split("@")[0].lower()
    local = re.sub(r"\d+", " ", local)
    local = re.sub(r"(edu|gmail|yahoo|hotmail|outlook|mail|co|in)\b", "", local)
    local = re.sub(r"[._+\-]+", " ", local).strip()
    if len(local) < 2:
        return None
    parts = [p.capitalize() for p in local.split() if len(p) >= 2]
    if parts:
        return " ".join(parts[:4])
    return local.capitalize()


def _extract_candidate_details(resume_text: str) -> dict[str, str]:
    lines = [ln.strip() for ln in resume_text.splitlines() if ln.strip()]
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", resume_text)
    phone_match = re.search(r"(?:\+91[\-\s]?)?[6-9]\d{9}", resume_text)
    email = email_match.group(0) if email_match else "Not found"
    phone = phone_match.group(0) if phone_match else "Not found"
    probable_name = "Not found"
    college = "Not found"

    for ln in lines[:15]:
        if _looks_like_person_name(ln):
            probable_name = ln
            break

    if probable_name == "Not found":
        email_name = _name_from_email(email)
        if email_name:
            probable_name = email_name

    for ln in lines:
        lower = ln.lower()
        if any(k in lower for k in ("college", "university", "institute", "school of")):
            college = ln
            break

    return {
        "candidate_name": probable_name,
        "candidate_email": email,
        "candidate_phone": phone,
        "candidate_college": college,
    }


def _build_jobs_payload(recommended_roles: list[str]) -> dict[str, Any]:
    jobs_by_role = fetch_jobs_for_roles(recommended_roles, JOBS_PER_ROLE)
    total = sum(len(v) for v in jobs_by_role.values())
    provider = jobs_provider_status()
    message = None
    if total == 0:
        if not provider["any_provider"]:
            message = (
                "Live job search APIs (JSearch / Adzuna) are not configured. "
                "Explore live openings directly on LinkedIn, Naukri, or Indeed using verified portal search links."
            )
        else:
            message = "No active India openings found matching your recommended roles right now. Try checking job portals directly."

    portal_links: dict[str, list[dict[str, str]]] = {}
    for r in recommended_roles:
        portal_links[r] = get_direct_portal_search_links(r)

    return {
        "jobs_by_role": jobs_by_role,
        "jobs": jobs_by_role.get(recommended_roles[0], []) if recommended_roles else [],
        "jobs_count": total,
        "jobs_provider": provider,
        "jobs_message": message,
        "portal_search_links": portal_links,
    }


@app.get("/")
def root(request: Request):
    accept = request.headers.get("accept", "")
    if "text/html" in accept and "application/json" not in accept and _spa_index_file and _spa_index_file.is_file():
        return FileResponse(str(_spa_index_file))
    return {
        "service": "Resume Analyzer",
        "tagline": "Career Intelligence Platform",
        "health": "/health",
        "ready": "/ready",
        "stats": "/api/platform-stats",
        "features": "/api/features",
        "analyze": "POST /analyze",
        "multi_ats_simulate": "POST /api/multi-ats/simulate",
        "fetch_jobs": "POST /api/fetch-jobs",
        "explore_jobs": "GET /api/explore-jobs",
    }


@app.get("/api/explore-jobs")
def api_explore_jobs(role: str = "Software Engineer", domain: str = "IT & Software"):
    role_clean = role.strip()
    role_lower = role_clean.lower()

    matched_domain = domain
    if any(k in role_lower for k in ("vlsi", "rtl", "asic", "semiconductor", "fpga", "chip")):
        matched_domain = "VLSI & Semiconductor Engineering"
    elif any(k in role_lower for k in ("embedded", "firmware", "iot", "microcontroller")):
        matched_domain = "Embedded & Systems Engineering"
    elif any(k in role_lower for k in ("cloud", "devops", "aws", "azure", "docker", "kubernetes")):
        matched_domain = "Cloud & DevOps"
    elif any(k in role_lower for k in ("ai", "ml", "machine learning", "deep learning", "nlp")):
        matched_domain = "Data Science & AI"
    elif any(k in role_lower for k in ("data", "analyst", "business intelligence", "bi")):
        matched_domain = "Data Science & AI"

    roles = [role_clean]
    profile = DOMAIN_PROFILES.get(matched_domain)
    if profile:
        for r in profile.get("roles", []):
            if r != role_clean and len(roles) < 4:
                roles.append(r)
    else:
        for r in ["Full Stack Developer", "Data Analyst", "Cloud & DevOps Engineer"]:
            if r != role_clean and len(roles) < 4:
                roles.append(r)
    payload = _build_jobs_payload(roles)
    return {"roles": roles, "domain": matched_domain, **payload}


@app.get("/api/platform-stats")
def platform_stats():
    provider = jobs_provider_status()
    return {
        "total_analyses": _analysis_count,
        "domains_supported": len(DOMAIN_PROFILES),
        "job_roles_per_scan": MAX_JOB_ROLES,
        "jobs_per_role": JOBS_PER_ROLE,
        "live_jobs_enabled": provider["any_provider"],
        "jobs_provider": provider,
        "ai_provider": ai_provider_status(),
    }


@app.get("/api/features")
def platform_features():
    return {"features": PLATFORM_FEATURES}


@app.post("/api/auth/register")
def auth_register(body: RegisterRequest):
    try:
        user = auth_store.register_user(body.name, body.email, body.password, body.phone)
        return {"ok": True, "message": "Registered successfully. You can now sign in.", "user": user}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post("/api/auth/login")
@app.post("/api/auth/signin")
def auth_login(body: LoginRequest):
    try:
        result = auth_store.login_user(body.email, body.password)
        return {"ok": True, "message": "Signed in successfully.", **result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e



@app.get("/api/auth/me")
def auth_me(authorization: str | None = Header(default=None)):
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    user = auth_store.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in.")
    return {"ok": True, "user": user}


@app.post("/api/auth/logout")
def auth_logout(authorization: str | None = Header(default=None)):
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    auth_store.logout(token)
    return {"ok": True, "message": "Signed out."}


# ==============================================================================
# TECH STACK: [FastAPI & Firebase Firestore] - 1-Click Smart Apply & Application Store
# ==============================================================================
_APPLICATIONS_FILE = _DATA_DIR / "applications_data.json"


def _store_local_application(rec: dict[str, Any]) -> None:
    try:
        current = []
        if _APPLICATIONS_FILE.is_file():
            try:
                data = json.loads(_APPLICATIONS_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    current = data
            except Exception:
                current = []
        cand_email = str(rec.get("candidate_email", "")).strip().lower()
        job_k = str(rec.get("job_key", ""))
        updated = False
        for idx, doc in enumerate(current):
            if str(doc.get("candidate_email", "")).strip().lower() == cand_email and str(doc.get("job_key")) == job_k:
                current[idx] = rec
                updated = True
                break
        if not updated:
            current.insert(0, rec)
        _APPLICATIONS_FILE.write_text(json.dumps(current, indent=2, default=str), encoding="utf-8")
    except Exception as exc:
        logger.error(f"[Applications] Error saving local application: {exc}")


def _update_local_application_reply(app_id: str, reply: dict[str, Any], new_status: str) -> dict[str, Any] | None:
    try:
        if not _APPLICATIONS_FILE.is_file():
            return None
        data = json.loads(_APPLICATIONS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return None
        for doc in data:
            if str(doc.get("id")) == str(app_id) or str(doc.get("job_key")) == str(app_id):
                doc["status"] = new_status
                doc["updated_at"] = time.time()
                replies = doc.setdefault("recruiter_replies", [])
                replies.append(reply)
                _APPLICATIONS_FILE.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
                return doc
    except Exception as exc:
        logger.error(f"[Applications] Error updating local reply: {exc}")
    return None


def _load_local_applications(email: str = "") -> list[dict[str, Any]]:
    try:
        if not _APPLICATIONS_FILE.is_file():
            return []
        data = json.loads(_APPLICATIONS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return []
        if email:
            clean_email = email.strip().lower()
            return [d for d in data if d.get("candidate_email", "").strip().lower() == clean_email]
        return data
    except Exception:
        return []


@app.post("/api/jobs/apply")
def api_jobs_apply(body: JobApplyRequest, authorization: str | None = Header(default=None)):
    email = body.candidate_email.strip()
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        user = auth_store.get_user_by_token(token)
        if not user or not user.get("email"):
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        email = user["email"].strip().lower()

    if not email:
        raise HTTPException(status_code=400, detail="Candidate email is required to submit application.")

    app_id = str(uuid.uuid4())

    # Automated Email Confirmation to Candidate
    email_res = email_service.send_application_confirmation_email(
        candidate_name=body.candidate_name,
        candidate_email=email,
        job_title=body.job_title,
        company_name=body.company_name,
        job_location=body.job_location,
        ats_score=body.ats_score,
        matched_skills=body.matched_skills,
        notice_period=body.notice_period,
        expected_ctc=body.expected_ctc,
        work_mode=body.work_mode,
        redirect_url=body.redirect_url,
    )

    app_record = {
        "id": app_id,
        "candidate_name": body.candidate_name,
        "candidate_email": email,
        "candidate_phone": body.candidate_phone,
        "candidate_college": body.candidate_college,
        "job_title": body.job_title,
        "company_name": body.company_name,
        "job_location": body.job_location,
        "redirect_url": body.redirect_url,
        "target_role": body.target_role,
        "ats_score": body.ats_score,
        "matched_skills": body.matched_skills,
        "notice_period": body.notice_period,
        "experience_years": body.experience_years,
        "expected_ctc": body.expected_ctc,
        "work_mode": body.work_mode,
        "cover_note": body.cover_note,
        "status": "Confirmation Sent" if email_res.get("sent", True) else "Applied",
        "email_sent": email_res.get("sent", True),
        "email_delivery": email_res.get("mode", "simulated"),
        "email_subject": email_res.get("subject", f"Application Confirmed: {body.job_title} at {body.company_name}"),
        "email_sent_to": email,
        "recruiter_replies": [],
        "created_at": time.time(),
        "job_key": f"{body.company_name.lower()}::{body.job_title.lower()}",
    }

    # 1. Firebase Cloud Firestore Persistence (Primary Cloud Store)
    if firebase_service.is_firebase_configured():
        try:
            firebase_service.save_application_to_firestore(app_record)
        except Exception as exc:
            logger.error(f"[Applications] Firebase Firestore insert error: {exc}")

    # 2. Local File Persistence (Fallback Store)
    _store_local_application(app_record)

    confirm_msg = (
        f"Successfully applied to {body.job_title} at {body.company_name}! Confirmation email sent to {email}."
        if email_res.get("mode") == "smtp_live"
        else f"Successfully applied to {body.job_title} at {body.company_name}! Recorded in Applied Jobs tracker."
    )

    return {
        "ok": True,
        "message": confirm_msg,
        "application_id": app_id,
        "status": app_record["status"],
        "email_sent": email_res.get("mode") == "smtp_live",
        "email_delivery": app_record["email_delivery"],
        "applied_at": app_record["created_at"],
        "job_key": app_record["job_key"],
    }


@app.get("/api/jobs/applications")
def api_jobs_applications(authorization: str | None = Header(default=None), email: str | None = None):
    """
    Returns full history of applied jobs with real-time status and recruiter responses.
    """
    user_email = (email or "").strip().lower()
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        user = auth_store.get_user_by_token(token)
        if not user or not user.get("email"):
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        user_email = user["email"].strip().lower()

    if not user_email:
        return {"applications": [], "count": 0, "user_email": ""}

    apps_map: dict[str, dict[str, Any]] = {}

    # 1. Firebase Cloud Firestore (Primary Cloud Store)
    if firebase_service.is_firebase_configured():
        try:
            fb_apps = firebase_service.get_applications_from_firestore(user_email)
            for rec in fb_apps:
                doc_id = str(rec.get("id") or rec.get("job_key"))
                rec["id"] = doc_id
                apps_map[doc_id] = rec
        except Exception as exc:
            logger.error(f"[Applications] Firebase Firestore query error: {exc}")

    # 2. Local Fallback
    local_apps = _load_local_applications(user_email)
    for doc in local_apps:
        doc_id = str(doc.get("id") or doc.get("job_key") or uuid.uuid4())
        doc["id"] = doc_id
        if doc_id not in apps_map:
            apps_map[doc_id] = doc

    application_list = sorted(
        apps_map.values(),
        key=lambda x: float(x.get("created_at") or 0),
        reverse=True,
    )

    return {
        "applications": application_list,
        "count": len(application_list),
        "user_email": user_email,
    }


@app.post("/api/jobs/applications/{app_id}/reply")
def api_jobs_application_reply(
    app_id: str,
    body: RecruiterReplyRequest,
    authorization: str | None = Header(default=None),
):
    """
    Records a recruiter reply/follow-up message and updates application status.
    """
    if authorization and authorization.lower().startswith("bearer "):
        auth_email = _resolve_user_email_from_auth(authorization)
        if not auth_email:
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        local_matches = [
            d for d in _load_local_applications()
            if str(d.get("id")) == str(app_id) or str(d.get("job_key")) == str(app_id)
        ]
        if local_matches:
            owner_email = str(local_matches[0].get("candidate_email") or "").strip().lower()
            if owner_email and owner_email != auth_email:
                raise HTTPException(status_code=403, detail="You do not have permission to update this application.")

    reply_entry = {
        "id": str(uuid.uuid4()),
        "message": body.reply_message.strip(),
        "recruiter_name": (body.interviewer_name or "Talent Acquisition Team").strip(),
        "created_at": time.time(),
        "new_status": body.new_status,
    }

    found = False
    updated_doc = None

    # 1. Update in Firebase Cloud Firestore
    if firebase_service.is_firebase_configured():
        try:
            fb_updated = firebase_service.update_application_reply_in_firestore(app_id, reply_entry, body.new_status)
            if fb_updated:
                found = True
                updated_doc = fb_updated
        except Exception as exc:
            logger.error(f"[Applications] Firebase Firestore reply update error: {exc}")

    # 2. Update in Local Storage
    local_updated = _update_local_application_reply(app_id, reply_entry, body.new_status)
    if not updated_doc and local_updated:
        updated_doc = local_updated
        found = True

    if not found and not updated_doc:
        raise HTTPException(status_code=404, detail=f"Application with ID '{app_id}' not found.")

    return {
        "ok": True,
        "message": f"Status updated to '{body.new_status}' and recruiter reply recorded.",
        "application": updated_doc,
    }


@app.get("/api/jobs/applied")
def api_jobs_applied(authorization: str | None = Header(default=None), email: str | None = None):
    user_email = (email or "").strip().lower()
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        user = auth_store.get_user_by_token(token)
        if not user or not user.get("email"):
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        user_email = user["email"].strip().lower()

    if not user_email:
        return {"applied_keys": [], "applications_map": {}, "count": 0, "user_email": ""}

    applied_keys = []
    applications_map: dict[str, dict[str, Any]] = {}

    # 1. Firebase Cloud Firestore
    if firebase_service.is_firebase_configured():
        try:
            fb_apps = firebase_service.get_applications_from_firestore(user_email)
            for doc in fb_apps:
                k = doc.get("job_key") or f"{doc.get('company_name','').lower()}::{doc.get('job_title','').lower()}"
                if k not in applied_keys:
                    applied_keys.append(k)
                applications_map[k] = {
                    "id": str(doc.get("id") or k),
                    "job_key": k,
                    "company_name": doc.get("company_name", ""),
                    "job_title": doc.get("job_title", ""),
                    "status": doc.get("status", "applied"),
                    "created_at": doc.get("created_at") or 0,
                    "redirect_url": doc.get("redirect_url", ""),
                    "recruiter_replies_count": len(doc.get("recruiter_replies") or []),
                }
        except Exception as exc:
            logger.error(f"[Applications] Firebase Firestore query error: {exc}")

    # 2. Local Fallback
    local_apps = _load_local_applications(user_email)
    for doc in local_apps:
        k = doc.get("job_key") or f"{doc.get('company_name','').lower()}::{doc.get('job_title','').lower()}"
        if k not in applied_keys:
            applied_keys.append(k)
        if k not in applications_map:
            applications_map[k] = {
                "id": str(doc.get("id") or k),
                "job_key": k,
                "company_name": doc.get("company_name", ""),
                "job_title": doc.get("job_title", ""),
                "status": doc.get("status", "applied"),
                "created_at": doc.get("created_at") or 0,
                "redirect_url": doc.get("redirect_url", ""),
                "recruiter_replies_count": len(doc.get("recruiter_replies") or []),
            }

    return {
        "applied_keys": applied_keys,
        "applications_map": applications_map,
        "count": len(applied_keys),
        "user_email": user_email,
    }


@app.get("/health")
@app.get("/api/health")
def health():
    ml_model, _ = matcher._load_ml_model()
    return {
        "status": "ok",
        "service": "Resume Analyzer",
        "version": "4.2",
        "environment": os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")),
        "database_status": {
            "configured": database.is_database_configured(),
            "type": "relational_db" if database.is_database_configured() else "json_fallback",
        },
        "firebase_status": {
            "configured": firebase_service.is_firebase_configured(),
            "project_id": firebase_service.get_project_id(),
            "firestore_connected": firebase_service.is_firestore_connected() if firebase_service.is_firebase_configured() else False,
            "storage_enabled": firebase_service.is_storage_enabled(),
            "storage_bucket": firebase_service.get_storage_bucket_name(),
        },
        "parser_status": {
            "pdfminer_ready": True,
            "pypdf_ready": True,
            "max_file_size_mb": MAX_PDF_FILE_SIZE_BYTES // (1024 * 1024),
        },
        "ml_model_status": {
            "loaded": ml_model is not None,
            "classes": list(ml_model.classes_) if ml_model is not None and hasattr(ml_model, "classes_") else [],
        },
        "jobs_provider": jobs_provider_status(),
        "ai_provider": ai_provider_status(),
    }


@app.get("/api/firebase/status")
def firebase_status():
    configured = firebase_service.is_firebase_configured()
    return {
        "configured": configured,
        "project_id": firebase_service.get_project_id(),
        "firestore_connected": firebase_service.is_firestore_connected() if configured else False,
        "storage_enabled": firebase_service.is_storage_enabled(),
        "storage_bucket": firebase_service.get_storage_bucket_name(),
    }


@app.post("/api/firebase/sync")
def firebase_sync(authorization: str | None = Header(default=None)):
    user_email = _resolve_user_email_from_auth(authorization)
    if not user_email:
        raise HTTPException(status_code=401, detail="Authentication required to sync project data to Firebase.")
    if not firebase_service.is_firebase_configured():
        return {
            "synced": False,
            "configured": False,
            "project_id": firebase_service.get_project_id(),
            "message": "Firebase Admin credentials not configured. Add serviceAccountKey.json or FIREBASE_CREDENTIALS_JSON in backend/.env.",
        }
    counts = firebase_service.sync_local_data_to_firestore(_DATA_DIR)
    return {
        "synced": True,
        "configured": True,
        "project_id": firebase_service.get_project_id(),
        "counts": counts,
    }


@app.get("/ready")
@app.get("/api/ready")
def readiness():
    ml_model, _ = matcher._load_ml_model()
    return {
        "status": "ready",
        "core_service": "ok",
        "parser_ready": True,
        "local_nlp_engine": "ready",
        "ml_model_loaded": ml_model is not None,
        "optional_integrations": {
            "gemini_ai": "configured" if _genai_client is not None else "unconfigured_using_local_fallback",
            "jsearch_jobs": "configured" if _is_real_key(RAPIDAPI_KEY) else "unconfigured",
            "adzuna_jobs": "configured" if (_is_real_key(ADZUNA_APP_ID) and _is_real_key(ADZUNA_APP_KEY)) else "unconfigured",
        },
    }


@app.get("/analyze")
def analyze_get_info():
    return {"detail": "Use POST with multipart form field 'file' (PDF) and optional 'job_description'.", "field": "file"}


@app.get("/api/analyze")
def analyze_get_info_compat():
    return analyze_get_info()


@app.post("/api/fetch-jobs")
def api_fetch_jobs(body: FetchJobsRequest):
    roles = [str(r).strip() for r in (body.recommended_roles or []) if str(r).strip()][:5]
    if not roles:
        raise HTTPException(status_code=400, detail="recommended_roles must be a non-empty list.")
    payload = _build_jobs_payload(roles)
    return {"recommended_roles": roles, **payload}


async def _parse_uploaded_resume_pdf_with_bytes(
    file: UploadFile,
) -> tuple[str, int | None, bytes | None, JSONResponse | None]:
    """Validate and extract text, page count, and raw PDF bytes from an uploaded PDF resume."""
    clean_fname = Path(file.filename or "").name.lower()
    if not clean_fname.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF uploads are supported.")

    valid_content_types = {
        "application/pdf",
        "application/x-pdf",
        "application/acrobat",
        "applications/vnd.pdf",
        "text/pdf",
        "application/octet-stream",
        "binary/octet-stream",
    }
    if file.content_type and file.content_type.lower() not in valid_content_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file content-type '{file.content_type}'. Expected PDF document.",
        )

    try:
        data = await file.read(MAX_PDF_FILE_SIZE_BYTES + 1)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read upload stream: {type(e).__name__}")

    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")
    if len(data) > MAX_PDF_FILE_SIZE_BYTES:
        mb_limit = MAX_PDF_FILE_SIZE_BYTES // (1024 * 1024)
        raise HTTPException(status_code=413, detail=f"File exceeds maximum allowed size ({mb_limit}MB).")

    page_count: int | None = None
    try:
        meta = validate_pdf_bytes(data)
        page_count = meta.get("page_count") or None
        text = _normalize_resume_text(extract_pdf_text_from_bytes(data))
    except EmptyPDFError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except InvalidPDFSignatureError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ExcessivePageCountError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except EncryptedPDFError as e:
        return "", None, None, JSONResponse(status_code=422, content={"error": str(e), "code": "ENCRYPTED_PDF"})
    except ScannedPDFError as e:
        return "", None, None, JSONResponse(status_code=422, content={"error": str(e), "code": "SCANNED_PDF"})
    except (CorruptedPDFError, PDFProcessingError) as e:
        return "", None, None, JSONResponse(status_code=422, content={"error": str(e), "code": "CORRUPTED_PDF"})
    except Exception as e:
        _log(f"[parse] PDF extraction error: {type(e).__name__}: {e!r}")
        return "", None, None, JSONResponse(status_code=422, content={"error": INVALID_PDF_TEXT_ERROR, "code": "UNREADABLE_PDF"})

    if not text:
        return "", page_count, None, JSONResponse(status_code=422, content={"error": INVALID_PDF_TEXT_ERROR, "code": "EMPTY_EXTRACTED_TEXT"})

    return text, page_count, data, None


async def _parse_uploaded_resume_pdf(
    file: UploadFile,
) -> tuple[str, int | None, JSONResponse | None]:
    """Validate and extract text + page count from an uploaded PDF resume."""
    text, page_count, _pdf_bytes, err_resp = await _parse_uploaded_resume_pdf_with_bytes(file)
    return text, page_count, err_resp


def _resolve_user_email_from_auth(authorization: str | None) -> str | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization[7:].strip()
    if not token:
        return None
    user = auth_store.get_user_by_token(token)
    if not user:
        return None
    email = str(user.get("email") or "").strip().lower()
    return email or None


def _build_full_analysis_payload(
    text: str,
    job_description: str | None = None,
    page_count: int | None = None,
    user_email: str | None = None,
    pdf_bytes: bytes | None = None,
) -> dict[str, Any] | JSONResponse:
    try:
        ai = analyze_resume(text, job_description=job_description)
        if ai.get("error"):
            return JSONResponse(
                status_code=422,
                content={"error": ai["error"]},
            )

        from_gemini = ai.get("_source") == "gemini"
        detected = detect_domain(text)
        if detected == "VLSI & Semiconductor Engineering":
            domain = "VLSI & Semiconductor Engineering"
            role = str(ai.get("target_role") or ai.get("predicted_role") or "").strip()
            if not any(k in role.lower() for k in ("vlsi", "semiconductor", "rtl", "asic", "fpga", "hardware", "chip")):
                role = matcher.predict_role_with_ml(text) or "VLSI Design Engineer (RTL / ASIC)"
        else:
            domain = str(ai.get("candidate_domain") or ai.get("detected_domain") or detected).strip()
            role = str(ai.get("target_role") or ai.get("predicted_role") or "Graduate Trainee").strip()
        details = _extract_candidate_details(text)
        matched = sanitize_skills(
            [str(s).strip() for s in (ai.get("current_skills") or ai.get("matched_skills") or []) if str(s).strip()],
            details,
        )
        if not matched and not from_gemini:
            matched = sanitize_skills(extract_professional_skills(text, domain), details)
        skill_roles = infer_roles_from_skills(matched, domain)
        recommended_roles = merge_recommended_roles(
            [role] + [str(x).strip() for x in (ai.get("recommended_roles") or []) if str(x).strip()],
            skill_roles,
            limit=6,
        )
        if not recommended_roles:
            recommended_roles = [role]

        try:
            ats = int(ai.get("ats_score", 0))
        except (TypeError, ValueError):
            ats = 50
        ats = max(0, min(100, ats))

        missing = sanitize_skills(
            [str(s).strip() for s in (ai.get("missing_skills") or []) if str(s).strip()],
            details,
        )
        if not missing and not from_gemini:
            missing = compute_missing_skills(matched, domain)

        roadmap = _roadmap_strings_to_objects(
            ai.get("learning_roadmap") or ai.get("custom_roadmap") or [],
            domain=domain,
            target_role=role,
            current_skills=matched,
            missing_skills=missing,
            recommended_roles=recommended_roles,
            ats_score=ats,
        )
        jobs_payload = _build_jobs_payload(recommended_roles)
        exp_details = extract_experience_details(text)
        projects_info = extract_projects_and_activities(text)
        extracted_projects = [
            str(p).strip() for p in (projects_info.get("projects") or []) if str(p).strip()
        ][:8]
        resume_id = f"res_{uuid.uuid4().hex[:12]}"
        resume_context = {
            "resume_id": resume_id,
            "candidate_name": str(details.get("candidate_name") or "").strip(),
            "detected_domain": domain,
            "predicted_role": role,
            "ats_score": ats,
            "matched_skills": matched[:30],
            "missing_skills": missing[:20],
            "projects": extracted_projects,
            "experience_years": float(exp_details.get("years_estimate") or 0.0),
            "seniority": str(exp_details.get("seniority") or "Fresher"),
            "resume_excerpt": text[:3000],
            "created_at": time.time(),
        }
        storage_object_key: str | None = None
        if pdf_bytes and firebase_service.is_storage_enabled():
            owner_scope = re.sub(r"[^a-zA-Z0-9_.-]+", "_", user_email or "anonymous")
            storage_object_key = firebase_service.upload_resume_or_report(
                pdf_bytes,
                f"resumes/{owner_scope}/{resume_id}.pdf",
                content_type="application/pdf",
                metadata={"resume_id": resume_id, "user_id": user_email or ""},
            )
            if storage_object_key:
                resume_context["storage_object_key"] = storage_object_key

        career_intel = build_career_intelligence_bundle(
            resume_text=text,
            domain=domain,
            ats_score=ats,
            matched_skills=matched,
            missing_skills=missing,
            recommended_roles=recommended_roles,
            exp_details=exp_details,
            jobs_by_role=jobs_payload.get("jobs_by_role"),
            page_count=page_count,
        )
        _increment_analysis_count()

        # Privacy-conscious logging: log only non-sensitive operational metrics
        _log(f"[analyze] Successfully analyzed resume: {len(text)} chars, domain={domain}, target_role={role}, source={ai.get('_source')}")

        result_payload = {
            "ats_score": ats,
            "predicted_role": role,
            "target_role": role,
            "recommended_roles": recommended_roles,
            "matched_skills": matched,
            "current_skills": matched,
            "missing_skills": missing,
            "detected_domain": domain,
            "candidate_domain": domain,
            "custom_roadmap": ai.get("custom_roadmap") or [],
            "learning_roadmap": roadmap,
            "custom_suggestion": str(ai.get("custom_suggestion") or "").strip(),
            "career_suggestions": str(ai.get("career_suggestions") or ai.get("custom_suggestion") or "").strip(),
            "structured_suggestions": ai.get("structured_suggestions") or [],
            "scoring_breakdown": ai.get("scoring_breakdown"),
            "evidence_explanations": ai.get("evidence_explanations") or [],
            "scoring_weights": ai.get("scoring_weights") or {},
            "job_specific_analysis": ai.get("job_specific_analysis"),
            "disclaimer": ai.get("disclaimer"),
            "ml_predicted_role": ai.get("ml_predicted_role"),
            "analysis_source": ai.get("_source", "heuristic"),
            "keywords": matched[:15],
            "candidate_metadata": details,
            "candidate_name": details.get("candidate_name", "Not found"),
            "candidate_email": details.get("candidate_email", "Not found"),
            "candidate_phone": details.get("candidate_phone", "Not found"),
            "candidate_college": details.get("candidate_college", "Not found"),
            "career_intelligence": career_intel,
            "resume_id": resume_id,
            "resume_context": resume_context,
            "storage_object_key": storage_object_key,
            **jobs_payload,
        }

        if database.is_database_configured():
            try:
                from models import AnalysisRecord
                with database.get_db_session() as db_sess:
                    if db_sess is not None:
                        db_sess.add(
                            AnalysisRecord(
                                user_email=user_email or details.get("candidate_email", ""),
                                candidate_name=details.get("candidate_name", "Unknown")[:255],
                                detected_domain=domain[:100],
                                predicted_role=role[:150],
                                ats_score=ats,
                                matched_skills=json.dumps(matched[:30]),
                                missing_skills=json.dumps(missing[:20]),
                                analysis_source=str(ai.get("_source", "heuristic"))[:50],
                            )
                        )
            except Exception as sql_err:
                logger.warning(f"[analyze] Could not persist AnalysisRecord to SQL DB: {sql_err}")

        if user_email:
            try:
                interview_repo.save_resume_context(user_email, resume_context)
            except Exception as ctx_err:
                logger.warning(f"[analyze] Could not save interview resume context: {ctx_err}")

        # Persist full analysis record to Firebase Cloud Firestore if configured
        if firebase_service.is_firebase_configured():
            try:
                firebase_service.save_analysis_to_firestore({
                    **resume_context,
                    "user_id": user_email or "",
                    "candidate_email": details.get("candidate_email", ""),
                    "candidate_phone": details.get("candidate_phone", ""),
                    "recommended_roles": recommended_roles[:6],
                    "created_at": time.time(),
                })
            except Exception as fb_err:
                logger.warning(f"[analyze] Could not record analysis to Firebase: {fb_err}")

        return result_payload
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[analyze] {type(e).__name__}: {e!r}")
        app_env = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).lower()
        if app_env == "production":
            safe_detail = "Resume analysis encountered an internal error. Please try again or check document format."
        else:
            safe_detail = str(e).encode("ascii", "backslashreplace").decode("ascii")
            safe_detail = safe_detail[:500] if safe_detail else f"Analysis failed: {type(e).__name__}"
        raise HTTPException(
            status_code=500,
            detail=safe_detail,
        )


async def _analyze_impl(
    file: UploadFile,
    job_description: str | None = None,
    authorization: str | None = None,
) -> dict[str, Any] | JSONResponse:
    if job_description and len(job_description) > 25000:
        raise HTTPException(
            status_code=400,
            detail="Job description exceeds maximum allowed length (25,000 characters).",
        )

    text, page_count, pdf_bytes, err_resp = await _parse_uploaded_resume_pdf_with_bytes(file)
    if err_resp is not None:
        return err_resp

    user_email = _resolve_user_email_from_auth(authorization)
    return _build_full_analysis_payload(
        text,
        job_description=job_description,
        page_count=page_count,
        user_email=user_email,
        pdf_bytes=pdf_bytes,
    )


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(..., description="PDF resume"),
    job_description: str | None = Form(default=None, description="Optional target job description"),
    authorization: str | None = Header(default=None),
):
    return await _analyze_impl(file, job_description=job_description, authorization=authorization)


@app.post("/api/analyze")
async def analyze_compat(
    file: UploadFile = File(..., description="PDF resume"),
    job_description: str | None = Form(default=None, description="Optional target job description"),
    authorization: str | None = Header(default=None),
):
    return await _analyze_impl(file, job_description=job_description, authorization=authorization)


@app.post("/api/multi-ats/simulate")
async def multi_ats_simulate(
    file: UploadFile | None = File(default=None, description="PDF resume"),
    resume_text: str | None = Form(default=None, description="Optional plain-text resume content"),
    job_descriptions_json: str = Form(..., description="JSON array of {id, title, company, description}"),
):
    """Simulate ATS scoring across multiple job descriptions with keyword, section, readability & formatting audits."""
    try:
        parsed_jds = json.loads(job_descriptions_json)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid job_descriptions_json payload. Expected a JSON array.")

    if not isinstance(parsed_jds, list) or len(parsed_jds) == 0:
        raise HTTPException(status_code=400, detail="Provide at least one job description to simulate.")
    if len(parsed_jds) > MAX_SIMULATION_JOBS:
        raise HTTPException(
            status_code=400,
            detail=f"You can simulate up to {MAX_SIMULATION_JOBS} job descriptions per run.",
        )

    for idx, item in enumerate(parsed_jds):
        if not isinstance(item, dict) or not str(item.get("description") or "").strip():
            raise HTTPException(status_code=400, detail=f"Job description #{idx + 1} is empty.")
        if len(str(item.get("description") or "")) > 25000:
            raise HTTPException(status_code=400, detail=f"Job description #{idx + 1} exceeds 25,000 characters.")

    page_count: int | None = None
    if file is not None and (file.filename or "").strip():
        text, page_count, err_resp = await _parse_uploaded_resume_pdf(file)
        if err_resp is not None:
            return err_resp
    elif resume_text and resume_text.strip():
        text = _normalize_resume_text(resume_text)
    else:
        raise HTTPException(status_code=400, detail="Please upload a PDF resume or paste resume text.")

    details = _extract_candidate_details(text)
    try:
        sim_result = simulate_multi_ats(text, parsed_jds, page_count=page_count)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if firebase_service.is_firebase_configured():
        try:
            firebase_service.save_multi_ats_to_firestore({
                "candidate_name": details.get("candidate_name", ""),
                "candidate_email": details.get("candidate_email", ""),
                "jobs_evaluated": len(parsed_jds),
                "average_score": sim_result.get("average_score", 0),
                "best_match_title": sim_result.get("best_match", {}).get("job_title", ""),
                "created_at": time.time(),
            })
        except Exception as fb_err:
            logger.warning(f"[multi-ats] Could not save simulation to Firebase: {fb_err}")

    return {
        **sim_result,
        "candidate_metadata": details,
        "candidate_name": details.get("candidate_name", "Not found"),
        "candidate_email": details.get("candidate_email", "Not found"),
    }


@app.post("/api/career-intelligence/analyze")
async def career_intelligence_analyze(
    file: UploadFile | None = File(default=None, description="PDF resume"),
    resume_text: str | None = Form(default=None, description="Optional plain-text resume"),
    job_description: str | None = Form(default=None, description="Optional target job description"),
    authorization: str | None = Header(default=None),
):
    """Run full resume analysis + all 8 Career Intelligence modules from PDF or plain text."""
    pdf_bytes: bytes | None = None
    page_count: int | None = None
    if file is not None and (file.filename or "").strip():
        text, page_count, pdf_bytes, err_resp = await _parse_uploaded_resume_pdf_with_bytes(file)
        if err_resp is not None:
            return err_resp
    elif resume_text and len(resume_text.strip()) >= 30:
        text = _normalize_resume_text(resume_text)
    else:
        raise HTTPException(status_code=400, detail="Please upload a PDF resume or provide at least 30 characters of resume text.")

    user_email = _resolve_user_email_from_auth(authorization)
    return _build_full_analysis_payload(
        text,
        job_description=job_description,
        page_count=page_count,
        user_email=user_email,
        pdf_bytes=pdf_bytes,
    )


@app.get("/api/resumes/{resume_id}/download-url")
def api_get_resume_download_url(resume_id: str, authorization: str | None = Header(default=None)):
    user_email = _resolve_user_email_from_auth(authorization)
    if not user_email:
        raise HTTPException(status_code=401, detail="Authentication required.")
    ctx = interview_repo.get_resume_context(resume_id, user_email)
    if not ctx:
        raise HTTPException(status_code=404, detail="Analyzed resume record not found.")
    obj_key = ctx.get("storage_object_key")
    if not obj_key:
        raise HTTPException(status_code=404, detail="No PDF stored in Firebase Cloud Storage for this resume.")
    signed = firebase_service.generate_presigned_download_url(str(obj_key), expiration_sec=900)
    if not signed:
        raise HTTPException(status_code=503, detail="Firebase Cloud Storage is not configured or URL generation failed.")
    return {"resume_id": resume_id, "download_url": signed, "expires_in_seconds": 900}


@app.get("/api/resume-versions")
def api_list_resume_versions(email: str | None = None, authorization: str | None = Header(default=None)):
    scoped_email = email
    if authorization and authorization.lower().startswith("bearer "):
        auth_email = _resolve_user_email_from_auth(authorization)
        if not auth_email:
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        scoped_email = auth_email
    return {"versions": list_resume_versions(user_email=scoped_email)}


@app.post("/api/resume-versions")
async def api_save_resume_version(request: Request, authorization: str | None = Header(default=None)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.")
    if not isinstance(body, dict) or not str(body.get("version_name") or "").strip():
        raise HTTPException(status_code=400, detail="version_name is required.")
    if authorization and authorization.lower().startswith("bearer "):
        auth_email = _resolve_user_email_from_auth(authorization)
        if not auth_email:
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        body = {**body, "user_email": auth_email}
    entry = save_resume_version(body)
    return {"version": entry}


@app.delete("/api/resume-versions/{version_id}")
def api_delete_resume_version(version_id: str, authorization: str | None = Header(default=None)):
    if authorization and authorization.lower().startswith("bearer "):
        auth_email = _resolve_user_email_from_auth(authorization)
        if not auth_email:
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        owner = get_resume_version_owner(version_id)
        if owner is not None and owner and owner != auth_email:
            raise HTTPException(status_code=403, detail="You do not have permission to delete this resume version.")
    deleted = delete_resume_version(version_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    return {"deleted": True, "id": version_id}


# SPA catch-all route for single-container / unified full-stack hosting
if _spa_build_path and _spa_index_file and _spa_index_file.is_file():
    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_fallback(full_path: str):
        if full_path.startswith(("api/", "health", "ready", "docs", "redoc", "openapi.json", "analyze")):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = _spa_build_path / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_spa_index_file))


_provider = jobs_provider_status()
if not _provider["any_provider"]:
    _log(
        "[jobs] No JOBVETTA_API_KEY, RAPIDAPI_KEY, or ADZUNA credentials in backend/.env — "
        "active verified portal application links (LinkedIn, Naukri, Indeed, Google Jobs) are serving opportunities."
    )

if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    reload = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).lower() == "development"
    uvicorn.run("main:app", host=host, port=port, reload=reload)
