from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.llm_client import llm_client
from app.api.deps import get_current_user, require_role
from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import Alert, Case, EvaluationRun, User
from app.services.evaluation import run_evaluation_suite
from app.services.events import record_audit

router = APIRouter(prefix="/api", tags=["Alerts, Evaluation & System"])


# --- Alerts ---

@router.get("/alerts")
def list_alerts(unread_only: bool = False, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Alert)
    if unread_only:
        q = q.filter(Alert.is_read == False)  # noqa: E712
    items = q.order_by(Alert.created_at.desc()).limit(100).all()
    return {
        "unread_count": db.query(Alert).filter(Alert.is_read == False).count(),  # noqa: E712
        "items": [
            {
                "id": a.id,
                "case_id": a.case_id,
                "severity": a.severity,
                "alert_type": a.alert_type,
                "title": a.title,
                "description": a.description,
                "source_ref": a.source_ref,
                "is_read": a.is_read,
                "created_at": a.created_at,
            }
            for a in items
        ],
    }


@router.post("/alerts/{alert_id}/read")
def mark_alert_read(alert_id: str, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.query(Alert).filter(Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found.")
    a.is_read = True
    db.commit()
    return {"ok": True}


@router.post("/alerts/mark-all-read")
def mark_all_alerts_read(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Alert).filter(Alert.is_read == False).update({"is_read": True})  # noqa: E712
    db.commit()
    return {"ok": True}


# --- AI Performance & Evaluation ---

class RunEvalRequest(BaseModel):
    run_name: str = "Multilingual Benchmark Run"


@router.get("/evaluation/runs")
def list_evaluation_runs(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    runs = db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(20).all()
    return {
        "items": [
            {
                "id": r.id,
                "run_name": r.run_name,
                "dataset_size": r.dataset_size,
                "extraction_precision": r.extraction_precision,
                "extraction_recall": r.extraction_recall,
                "extraction_f1": r.extraction_f1,
                "scam_accuracy": r.scam_accuracy,
                "false_positive_rate": r.false_positive_rate,
                "false_negative_rate": r.false_negative_rate,
                "avg_latency_ms": r.avg_latency_ms,
                "correlation_accuracy": r.correlation_accuracy,
                "evidence_verification_rate": r.evidence_verification_rate,
                "multilingual_metrics": r.multilingual_metrics,
                "connector_reliability": r.connector_reliability,
                "sample_results": r.sample_results,
                "created_by": r.created_by,
                "created_at": r.created_at,
            }
            for r in runs
        ]
    }


@router.post("/evaluation/run")
def trigger_evaluation(payload: RunEvalRequest, user: User = Depends(require_role("investigator")), db: Session = Depends(get_db)):
    run = run_evaluation_suite(db, payload.run_name, user.username)
    record_audit(db, actor=user.username, actor_role=user.role, action="evaluation_run_executed", resource_type="evaluation", resource_id=run.id, details={"f1": run.extraction_f1, "scam_accuracy": run.scam_accuracy})
    db.commit()
    return {"id": run.id, "extraction_f1": run.extraction_f1, "scam_accuracy": run.scam_accuracy}


# --- System Health, Privacy & Data Retention ---

@router.get("/system/status")
async def system_status(db: Session = Depends(get_db)):
    s = get_settings()
    ollama = await llm_client.check_health()
    db_engine = "postgresql" if s.database_url.startswith("postgres") else "sqlite_local"
    cutoff = datetime.now(timezone.utc) - timedelta(days=s.data_retention_days)
    expired_cases = db.query(Case).filter(Case.status == "closed", Case.updated_at < cutoff).count()
    return {
        "app_name": s.app_name,
        "version": s.app_version,
        "environment": s.environment,
        "database_backend": db_engine,
        "encryption_at_rest": "AES-256-GCM (credentials & MFA secrets)",
        "evidence_hashing": "SHA-256 + tamper-evident AuditLog hash chain",
        "allow_third_party_ai": s.allow_third_party_ai,
        "allowed_ecommerce_domains": s.allowed_domain_list,
        "data_retention_days": s.data_retention_days,
        "cases_eligible_for_retention_purge": expired_cases,
        "ollama": ollama,
        "languages_supported": ["English (en)", "Tamil (ta)", "Tanglish (code-mixed)"],
        "seed_demo_data": s.seed_demo_data,
    }


@router.post("/system/clear-demo-data")
def clear_demo_data(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    """Remove all demo/case records so the workspace starts clean for real-time live investigations."""
    from app.models.entities import (
        AIActionLog,
        AccountProfile,
        Alert,
        Conversation,
        CorrelationMatch,
        EvidenceAnnotation,
        EvidenceExport,
        ExtractedIndicator,
        Message,
        ScamAnalysis,
        WebsiteInteraction,
    )
    for model in [
        WebsiteInteraction,
        EvidenceAnnotation,
        CorrelationMatch,
        ExtractedIndicator,
        AIActionLog,
        ScamAnalysis,
        AccountProfile,
        Message,
        Conversation,
        EvidenceExport,
        Alert,
        Case,
    ]:
        db.query(model).delete()
    record_audit(db, actor=user.username, actor_role=user.role, action="demo_data_cleared_for_live_mode", resource_type="system")
    db.commit()
    return {"ok": True, "message": "Workspace cleared. Ready for real-time live cases and connected accounts."}
