"""
User-Scoped Firebase Firestore + Local JSON Fallback Repository
for Company Application Confirmation & Audit Logs.

Firestore structure:
  - users/{userId}/applications/{appId}
  - application_audit_logs/{logId}
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import firebase_service
from logger import logger

_LOCK = threading.Lock()
_DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _store_path() -> Path:
    data_dir = Path(os.getenv("DATA_DIR", str(_DEFAULT_DATA_DIR)))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "applications_v2_store.json"


def _empty_store() -> dict[str, Any]:
    return {"applications": {}, "audit_logs": []}


def _load_local() -> dict[str, Any]:
    p = _store_path()
    if not p.is_file():
        return _empty_store()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            base = _empty_store()
            if isinstance(data.get("applications"), dict):
                base["applications"] = data["applications"]
            if isinstance(data.get("audit_logs"), list):
                base["audit_logs"] = data["audit_logs"]
            return base
    except Exception as exc:
        logger.warning(f"[ApplicationsRepo] Could not read local store: {exc}")
    return _empty_store()


def _save_local(store: dict[str, Any]) -> None:
    try:
        _store_path().write_text(json.dumps(store, indent=2, default=str), encoding="utf-8")
    except Exception as exc:
        logger.warning(f"[ApplicationsRepo] Could not write local store: {exc}")


def build_job_id(company: str, job_title: str, explicit_job_id: str = "") -> str:
    clean_id = str(explicit_job_id or "").strip()
    if clean_id:
        return clean_id
    return f"{company.strip().lower()}::{job_title.strip().lower()}"


class ApplicationRepository:
    """Persists candidate job applications strictly scoped per userId."""

    def save_application(self, user_id: str, record: dict[str, Any]) -> dict[str, Any]:
        uid = str(user_id).strip().lower()
        doc = {**record, "userId": uid}
        app_id = str(doc["id"])

        col = firebase_service.get_user_applications_col(uid)
        if col is not None:
            try:
                col.document(app_id).set(doc)
            except Exception as exc:
                logger.warning(f"[ApplicationsRepo] Firestore user application write error: {exc}")

        with _LOCK:
            store = _load_local()
            store["applications"][app_id] = doc
            _save_local(store)
        return doc

    def get_application(self, app_id: str, user_id: str) -> dict[str, Any] | None:
        uid = str(user_id).strip().lower()
        col = firebase_service.get_user_applications_col(uid)
        if col is not None:
            try:
                snap = col.document(app_id).get()
                if snap.exists:
                    d = snap.to_dict() or {}
                    if str(d.get("userId", "")).strip().lower() == uid:
                        return d
            except Exception as exc:
                logger.warning(f"[ApplicationsRepo] Firestore get application error: {exc}")

        with _LOCK:
            store = _load_local()
            d = store["applications"].get(app_id)
            if d and str(d.get("userId", "")).strip().lower() == uid:
                return dict(d)
        return None

    def get_raw_application_any_user(self, app_id: str) -> dict[str, Any] | None:
        """Internal lookup from local store to distinguish 404 vs 403 ownership violations."""
        with _LOCK:
            store = _load_local()
            d = store["applications"].get(app_id)
            return dict(d) if d else None

    def list_applications(self, user_id: str) -> list[dict[str, Any]]:
        uid = str(user_id).strip().lower()
        by_id: dict[str, dict[str, Any]] = {}

        col = firebase_service.get_user_applications_col(uid)
        if col is not None:
            try:
                for snap in col.stream():
                    d = snap.to_dict() or {}
                    aid = str(d.get("id") or snap.id)
                    if str(d.get("userId", uid)).strip().lower() == uid:
                        by_id[aid] = d
            except Exception as exc:
                logger.warning(f"[ApplicationsRepo] Firestore list applications error: {exc}")

        with _LOCK:
            store = _load_local()
            for aid, d in store["applications"].items():
                if str(d.get("userId", "")).strip().lower() == uid and aid not in by_id:
                    by_id[aid] = dict(d)

        items = list(by_id.values())
        items.sort(key=lambda x: float(x.get("createdAt") or 0), reverse=True)
        return items

    def find_duplicate(self, user_id: str, company: str, job_title: str, explicit_job_id: str = "") -> dict[str, Any] | None:
        uid = str(user_id).strip().lower()
        target_jid = build_job_id(company, job_title, explicit_job_id).lower()
        fallback_key = f"{company.strip().lower()}::{job_title.strip().lower()}"
        for rec in self.list_applications(uid):
            rec_jid = str(rec.get("jobId") or "").strip().lower()
            rec_key = f"{str(rec.get('company') or '').strip().lower()}::{str(rec.get('jobTitle') or '').strip().lower()}"
            if rec_jid == target_jid or rec_key == fallback_key:
                return rec
        return None

    def find_by_provider_application_id(self, provider_app_id: str) -> dict[str, Any] | None:
        target = str(provider_app_id or "").strip()
        if not target:
            return None

        # Local store search first (also acts as fast index)
        with _LOCK:
            store = _load_local()
            for d in store["applications"].values():
                if str(d.get("providerApplicationId") or "") == target:
                    return dict(d)

        # Firestore collectionGroup query if configured
        db = firebase_service.get_firestore_client()
        if db is not None:
            try:
                matches = db.collection_group("applications").where("providerApplicationId", "==", target).limit(1).stream()
                for snap in matches:
                    d = snap.to_dict() or {}
                    if d:
                        return d
            except Exception as exc:
                logger.warning(f"[ApplicationsRepo] Firestore webhook lookup error: {exc}")
        return None

    def record_audit_log(
        self,
        *,
        user_id: str,
        application_id: str,
        action: str,
        actor: str,
        detail: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = {
            "logId": uuid.uuid4().hex[:14],
            "userId": str(user_id).strip().lower(),
            "applicationId": application_id,
            "action": action,
            "actor": actor,
            "detail": detail,
            "metadata": metadata or {},
            "timestamp": time.time(),
        }
        col = firebase_service.get_application_audit_logs_col()
        if col is not None:
            try:
                col.document(entry["logId"]).set(entry)
            except Exception as exc:
                logger.warning(f"[ApplicationsRepo] Firestore audit log error: {exc}")

        with _LOCK:
            store = _load_local()
            store["audit_logs"].append(entry)
            store["audit_logs"] = store["audit_logs"][-500:]
            _save_local(store)
        return entry


repository = ApplicationRepository()
