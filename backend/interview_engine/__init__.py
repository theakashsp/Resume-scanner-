"""
AI Interview Preparation & Adaptive Interview Assessment System.

Integrates resume-aware interview generation, adaptive follow-up questioning,
structured rubric evaluation, Firestore persistence, and cross-session analytics
into the Resume Analyzer FastAPI application.
"""

from .router import router

__all__ = ["router"]
