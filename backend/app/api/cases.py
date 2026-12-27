from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.database import get_db
from app.models.entities import (
    Alert,
    Case,
    Conversation,
    CorrelationMatch,
    EvidenceExport,
    ExtractedIndicator,
    Message,
    PlatformAccount,
    ScamAnalysis,
    User,
)
from app.services.events import create_alert, record_audit

router = APIRouter(prefix="/api/cases", tags=["Case Management"])


class CaseCreate(BaseModel):
    case_ref: str
    title: str
    cybercrime_category: str
    priority: str = "high"
    suspect_profile_url: Optional[str] = None
    suspect_phone: Optional[str] = None
    suspect_username: Optional[str] = None
    website_url: Optional[str] = None
    background_info: Optional[str] = None
    previous_references: Optional[str] = None
    selected_accounts: List[str] = []
    engagement_objective: str = "Identify disclosed payment, contact, and website identifiers through authorized engagement."
    permitted_scope: Optional[Dict[str, Any]] = None
    data_retention_days: int = 180


class CaseUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    engagement_objective: Optional[str] = None
    permitted_scope: Optional[Dict[str, Any]] = None
    background_info: Optional[str] = None


@router.get("/overview/stats")
def dashboard_stats(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cases = db.query(Case).all()
    convs = db.query(Conversation).all()
    inds = db.query(ExtractedIndicator).all()
    corrs = db.query(CorrelationMatch).all()
    accounts = db.query(PlatformAccount).all()
    unread_alerts = db.query(Alert).filter(Alert.is_read == False).count()  # noqa: E712
    scams = db.query(ScamAnalysis).all()

    scam_dist: Dict[str, int] = {}
    for s in scams:
        scam_dist[s.category] = scam_dist.get(s.category, 0) + 1

    platform_dist: Dict[str, int] = {}
    for c in convs:
        platform_dist[c.platform] = platform_dist.get(c.platform, 0) + 1

    ind_dist: Dict[str, int] = {}
    for i in inds:
        ind_dist[i.category] = ind_dist.get(i.category, 0) + 1

    return {
        "total_cases": len(cases),
        "active_cases": sum(1 for c in cases if c.status == "active"),
        "total_conversations": len(convs),
        "active_conversations": sum(1 for c in convs if c.status == "Active"),
        "paused_conversations": sum(1 for c in convs if c.status == "Paused"),
        "pending_approvals": sum(1 for c in convs if c.approval_status == "pending") + sum(1 for m in corrs if m.status == "pending"),
        "total_messages": db.query(Message).count(),
        "total_indicators": len(inds),
        "total_correlations": len(corrs),
        "pending_correlations": sum(1 for m in corrs if m.status == "pending"),
        "total_exports": db.query(EvidenceExport).count(),
        "unread_alerts": unread_alerts,
        "connectors_summary": {
            "total": len(accounts),
            "connected_live": sum(1 for a in accounts if a.status == "Connected" and a.is_live),
            "simulated": sum(1 for a in accounts if a.is_simulated),
            "unavailable_or_pending": sum(1 for a in accounts if a.status in {"Missing Credentials", "Pending Approval", "Restricted", "Error"}),
        },
        "scam_distribution": [{"name": k, "count": v} for k, v in scam_dist.items()],
        "platform_distribution": [{"name": k, "count": v} for k, v in platform_dist.items()],
        "indicator_distribution": [{"name": k, "count": v} for k, v in ind_dist.items()],
    }


def _serialize_case(c: Case, db: Session) -> Dict[str, Any]:
    conv_count = db.query(Conversation).filter(Conversation.case_id == c.id).count()
    ind_count = db.query(ExtractedIndicator).filter(ExtractedIndicator.case_id == c.id).count()
    corr_count = db.query(CorrelationMatch).filter((CorrelationMatch.source_case_id == c.id) | (CorrelationMatch.target_case_id == c.id)).count()
    return {
        "id": c.id,
        "case_ref": c.case_ref,
        "title": c.title,
        "cybercrime_category": c.cybercrime_category,
        "status": c.status,
        "priority": c.priority,
        "suspect_profile_url": c.suspect_profile_url,
        "suspect_phone": c.suspect_phone,
        "suspect_username": c.suspect_username,
        "website_url": c.website_url,
        "background_info": c.background_info,
        "previous_references": c.previous_references,
        "selected_accounts": c.selected_accounts,
        "engagement_objective": c.engagement_objective,
        "permitted_scope": c.permitted_scope,
        "approval_status": c.approval_status,
        "approved_by": c.approved_by,
        "approved_at": c.approved_at,
        "data_retention_days": c.data_retention_days,
        "created_by": c.created_by,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
        "conversation_count": conv_count,
        "indicator_count": ind_count,
        "correlation_count": corr_count,
    }


@router.get("")
def list_cases(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cases = db.query(Case).order_by(Case.created_at.desc()).all()
    return {"items": [_serialize_case(c, db) for c in cases]}


@router.get("/{case_id}")
def get_case(case_id: str, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    return _serialize_case(c, db)


@router.post("")
def create_case(payload: CaseCreate, user: User = Depends(require_role("investigator")), db: Session = Depends(get_db)):
    if db.query(Case).filter(Case.case_ref == payload.case_ref).first():
        raise HTTPException(status_code=409, detail="Case reference already exists.")
    scope = payload.permitted_scope or {
        "max_turns_per_conversation": 10,
        "allow_autonomous_replies": False,
        "allow_outbound_init": False,
        "allowed_platforms": ["telegram", "instagram", "ecommerce", "test_harness"],
        "allowed_domains": ["127.0.0.1", "localhost"],
        "forbid_otp_password_solicitation": True,
        "forbid_account_expansion": True,
        "languages": ["en", "ta", "tanglish"],
    }
    case = Case(
        case_ref=payload.case_ref,
        title=payload.title,
        cybercrime_category=payload.cybercrime_category,
        status="pending_approval",
        priority=payload.priority,
        suspect_profile_url=payload.suspect_profile_url,
        suspect_phone=payload.suspect_phone,
        suspect_username=payload.suspect_username,
        website_url=payload.website_url,
        background_info=payload.background_info,
        previous_references=payload.previous_references,
        selected_accounts=payload.selected_accounts,
        engagement_objective=payload.engagement_objective,
        permitted_scope=scope,
        data_retention_days=payload.data_retention_days,
        created_by=user.username,
    )
    db.add(case)
    db.flush()
    create_alert(
        db,
        title=f"New case awaiting approval: {case.case_ref}",
        description=f"{case.title} requires investigator scope approval before any engagement starts.",
        alert_type="pending_approval",
        severity="medium",
        case_id=case.id,
    )
    record_audit(db, actor=user.username, actor_role=user.role, action="case_created", resource_type="case", resource_id=case.id, details={"case_ref": case.case_ref})
    db.commit()
    return _serialize_case(case, db)


@router.post("/{case_id}/approve")
def approve_case(case_id: str, user: User = Depends(require_role("investigator")), db: Session = Depends(get_db)):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    c.approval_status = "approved"
    c.status = "active"
    c.approved_by = user.username
    c.approved_at = datetime.now(timezone.utc)
    record_audit(db, actor=user.username, actor_role=user.role, action="case_scope_approved", resource_type="case", resource_id=c.id)
    db.commit()
    return _serialize_case(c, db)


@router.patch("/{case_id}")
def update_case(case_id: str, payload: CaseUpdate, user: User = Depends(require_role("investigator")), db: Session = Depends(get_db)):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    if payload.status:
        c.status = payload.status
    if payload.priority:
        c.priority = payload.priority
    if payload.engagement_objective:
        c.engagement_objective = payload.engagement_objective
    if payload.permitted_scope is not None:
        c.permitted_scope = payload.permitted_scope
    if payload.background_info is not None:
        c.background_info = payload.background_info
    record_audit(db, actor=user.username, actor_role=user.role, action="case_updated", resource_type="case", resource_id=c.id, details=payload.model_dump(exclude_none=True))
    db.commit()
    return _serialize_case(c, db)
