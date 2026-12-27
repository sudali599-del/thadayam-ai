from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.correlation_agent import run_correlation_for_case
from app.api.deps import get_current_user, require_role
from app.core.database import get_db
from app.models.entities import (
    AIActionLog,
    AccountProfile,
    Case,
    Conversation,
    CorrelationMatch,
    EvidenceAnnotation,
    ExtractedIndicator,
    Message,
    ScamAnalysis,
    User,
)
from app.services.events import record_audit

router = APIRouter(prefix="/api/intelligence", tags=["Intelligence, Correlation & Profiling"])


class IndicatorReview(BaseModel):
    verification_status: str  # accepted | rejected | corrected
    corrected_value: Optional[str] = None
    note: Optional[str] = None


class CorrelationReview(BaseModel):
    status: str  # accepted | rejected
    reviewer_note: Optional[str] = None


class ProfileReview(BaseModel):
    verification_status: str  # accepted | rejected | pending
    investigator_remarks: Optional[str] = None


@router.get("/indicators")
def list_indicators(
    case_id: Optional[str] = None,
    category: Optional[str] = None,
    classification: Optional[str] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ExtractedIndicator)
    if case_id:
        q = q.filter(ExtractedIndicator.case_id == case_id)
    if category:
        q = q.filter(ExtractedIndicator.category == category)
    if classification:
        q = q.filter(ExtractedIndicator.classification == classification)
    inds = q.order_by(ExtractedIndicator.extracted_at.desc()).all()
    msgs = {m.id: m for m in db.query(Message).all()}
    return {
        "items": [
            {
                "id": i.id,
                "case_id": i.case_id,
                "conversation_id": i.conversation_id,
                "source_message_id": i.source_message_id,
                "source_message_text": msgs[i.source_message_id].content if i.source_message_id in msgs else "",
                "source_message_time": msgs[i.source_message_id].timestamp if i.source_message_id in msgs else None,
                "source_message_sha256": msgs[i.source_message_id].sha256_hash if i.source_message_id in msgs else "",
                "platform": i.platform,
                "category": i.category,
                "value": i.value,
                "normalized_value": i.normalized_value,
                "classification": i.classification,
                "confidence": i.confidence,
                "extraction_method": i.extraction_method,
                "explanation": i.explanation,
                "verification_status": i.verification_status,
                "corrected_value": i.corrected_value,
                "verified_by": i.verified_by,
                "extracted_at": i.extracted_at,
            }
            for i in inds
        ]
    }


@router.post("/indicators/{indicator_id}/review")
def review_indicator(
    indicator_id: str,
    payload: IndicatorReview,
    user: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    ind = db.query(ExtractedIndicator).filter(ExtractedIndicator.id == indicator_id).first()
    if not ind:
        raise HTTPException(status_code=404, detail="Indicator not found.")
    if payload.verification_status not in {"accepted", "rejected", "corrected"}:
        raise HTTPException(status_code=400, detail="Invalid verification status.")
    ind.verification_status = payload.verification_status
    ind.verified_by = user.username
    ind.verified_at = datetime.now(timezone.utc)
    if payload.corrected_value:
        ind.corrected_value = payload.corrected_value
    if payload.note:
        db.add(EvidenceAnnotation(
            case_id=ind.case_id,
            target_type="indicator",
            target_id=ind.id,
            annotation_type="correction" if payload.verification_status == "corrected" else "verification",
            content=payload.note,
            author=user.username,
        ))
    record_audit(db, actor=user.username, actor_role=user.role, action="indicator_reviewed", resource_type="indicator", resource_id=ind.id, details={"status": payload.verification_status, "corrected_value": payload.corrected_value})
    db.commit()
    return {"ok": True, "id": ind.id, "verification_status": ind.verification_status, "corrected_value": ind.corrected_value}


@router.get("/correlations")
def list_correlations(
    case_id: Optional[str] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(CorrelationMatch)
    if case_id:
        q = q.filter((CorrelationMatch.source_case_id == case_id) | (CorrelationMatch.target_case_id == case_id))
    items = q.order_by(CorrelationMatch.created_at.desc()).all()
    convs = {c.id: c for c in db.query(Conversation).all()}
    cases = {c.id: c.case_ref for c in db.query(Case).all()}
    return {
        "disclaimer": "Shared indicators are investigative leads to verify — they do not establish that multiple accounts belong to the same person.",
        "items": [
            {
                "id": m.id,
                "source_case_id": m.source_case_id,
                "source_case_ref": cases.get(m.source_case_id, ""),
                "target_case_id": m.target_case_id,
                "target_case_ref": cases.get(m.target_case_id, ""),
                "source_conversation_id": m.source_conversation_id,
                "target_conversation_id": m.target_conversation_id,
                "source_platform": convs[m.source_conversation_id].platform if m.source_conversation_id in convs else "",
                "source_account": convs[m.source_conversation_id].remote_account_id if m.source_conversation_id in convs else "",
                "target_platform": convs[m.target_conversation_id].platform if m.target_conversation_id in convs else "",
                "target_account": convs[m.target_conversation_id].remote_account_id if m.target_conversation_id in convs else "",
                "shared_category": m.shared_category,
                "shared_value": m.shared_value,
                "match_type": m.match_type,
                "strength": m.strength,
                "confidence": m.confidence,
                "explanation": m.explanation,
                "is_lead_only": m.is_lead_only,
                "status": m.status,
                "reviewed_by": m.reviewed_by,
                "reviewer_note": m.reviewer_note,
                "created_at": m.created_at,
            }
            for m in items
        ],
    }


@router.post("/correlations/recompute/{case_id}")
def recompute_correlations(case_id: str, user: User = Depends(require_role("investigator")), db: Session = Depends(get_db)):
    new_matches = run_correlation_for_case(db, case_id)
    record_audit(db, actor=user.username, actor_role=user.role, action="correlations_recomputed", resource_type="case", resource_id=case_id, details={"new_matches": len(new_matches)})
    db.commit()
    return {"ok": True, "new_matches": len(new_matches)}


@router.post("/correlations/{match_id}/review")
def review_correlation(
    match_id: str,
    payload: CorrelationReview,
    user: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    m = db.query(CorrelationMatch).filter(CorrelationMatch.id == match_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Correlation match not found.")
    if payload.status not in {"accepted", "rejected"}:
        raise HTTPException(status_code=400, detail="Status must be accepted or rejected.")
    m.status = payload.status
    m.reviewed_by = user.username
    m.reviewed_at = datetime.now(timezone.utc)
    m.reviewer_note = payload.reviewer_note
    record_audit(db, actor=user.username, actor_role=user.role, action=f"correlation_{payload.status}", resource_type="correlation", resource_id=m.id, details={"note": payload.reviewer_note})
    db.commit()
    return {"ok": True, "id": m.id, "status": m.status}


@router.get("/graph")
def relationship_graph(case_id: Optional[str] = None, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Build interactive React Flow nodes & edges linking Accounts, Cases, and Shared Identifiers."""
    convs = db.query(Conversation).all()
    cases = {c.id: c for c in db.query(Case).all()}
    inds = db.query(ExtractedIndicator).filter(
        ExtractedIndicator.category.in_(["upi", "phone", "email", "domain", "bank_account", "crypto_wallet", "telegram_id"])
    ).all()
    matches = db.query(CorrelationMatch).all()
    if case_id:
        matches = [m for m in matches if m.source_case_id == case_id or m.target_case_id == case_id]
        conv_ids = {m.source_conversation_id for m in matches} | {m.target_conversation_id for m in matches}
        convs = [c for c in convs if c.case_id == case_id or c.id in conv_ids]
        inds = [i for i in inds if i.conversation_id in {c.id for c in convs}]

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    added_nodes = set()

    # Position accounts in left/top arc, shared indicators in center
    for idx, c in enumerate(convs):
        nid = f"conv:{c.id}"
        if nid not in added_nodes:
            added_nodes.add(nid)
            nodes.append({
                "id": nid,
                "type": "account",
                "position": {"x": 80 + (idx % 2) * 560, "y": 80 + (idx // 2) * 190},
                "data": {
                    "label": c.remote_account_id,
                    "subtitle": f"{c.platform.upper()} · {cases[c.case_id].case_ref if c.case_id in cases else ''}",
                    "platform": c.platform,
                    "status": c.status,
                    "kind": "account",
                },
            })

    ind_groups: Dict[str, List[ExtractedIndicator]] = {}
    for i in inds:
        key = f"{i.category}:{i.normalized_value}"
        ind_groups.setdefault(key, []).append(i)

    # Show indicators shared across >= 2 conversations OR key financial indicators
    shared_keys = [k for k, v in ind_groups.items() if len({x.conversation_id for x in v}) >= 2 or v[0].category in {"upi", "crypto_wallet", "phone"}]
    for idx, key in enumerate(shared_keys[:18]):
        group = ind_groups[key]
        rep = group[0]
        is_shared = len({x.conversation_id for x in group}) >= 2
        nid = f"ind:{key}"
        if nid not in added_nodes:
            added_nodes.add(nid)
            nodes.append({
                "id": nid,
                "type": "indicator",
                "position": {"x": 360, "y": 60 + idx * 96},
                "data": {
                    "label": rep.value,
                    "subtitle": f"{rep.category.upper()} · {rep.classification.upper()}{' · SHARED LEAD' if is_shared else ''}",
                    "category": rep.category,
                    "is_shared": is_shared,
                    "kind": "indicator",
                },
            })
        linked_convs = {x.conversation_id for x in group}
        for cid in linked_convs:
            src_nid = f"conv:{cid}"
            if src_nid in added_nodes:
                edges.append({
                    "id": f"e:{src_nid}->{nid}",
                    "source": src_nid,
                    "target": nid,
                    "label": rep.classification,
                    "animated": is_shared,
                    "style": {
                        "stroke": "#f59e0b" if is_shared else "#64748b",
                        "strokeWidth": 2.4 if is_shared else 1.2,
                    },
                })

    # Add weak similarity / contradiction dashed edges between accounts
    for m in matches:
        if m.match_type in {"narrative_similarity", "username_similarity"}:
            s_id = f"conv:{m.source_conversation_id}"
            t_id = f"conv:{m.target_conversation_id}"
            if s_id in added_nodes and t_id in added_nodes and s_id != t_id:
                edges.append({
                    "id": f"m:{m.id}",
                    "source": s_id,
                    "target": t_id,
                    "label": f"{m.match_type.replace('_', ' ')} ({m.strength})",
                    "style": {"stroke": "#38bdf8", "strokeDasharray": "5,5", "strokeWidth": 1.6},
                })

    return {
        "disclaimer": "Graph visualizes investigative leads only. Shared edges do not prove common individual ownership.",
        "nodes": nodes,
        "edges": edges,
    }


@router.get("/scam-analyses")
def list_scam_analyses(case_id: Optional[str] = None, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(ScamAnalysis)
    if case_id:
        q = q.filter(ScamAnalysis.case_id == case_id)
    convs = {c.id: c for c in db.query(Conversation).all()}
    return {
        "items": [
            {
                "id": s.id,
                "case_id": s.case_id,
                "conversation_id": s.conversation_id,
                "platform": convs[s.conversation_id].platform if s.conversation_id in convs else "",
                "account": convs[s.conversation_id].remote_account_id if s.conversation_id in convs else "",
                "category": s.category,
                "confidence": s.confidence,
                "behavioural_patterns": s.behavioural_patterns,
                "supporting_message_ids": s.supporting_message_ids,
                "explanation": s.explanation,
                "verification_status": s.verification_status,
                "verified_by": s.verified_by,
                "updated_at": s.updated_at,
            }
            for s in q.all()
        ]
    }


@router.post("/scam-analyses/{analysis_id}/verify")
def verify_scam_analysis(analysis_id: str, status: str = "accepted", user: User = Depends(require_role("reviewer")), db: Session = Depends(get_db)):
    s = db.query(ScamAnalysis).filter(ScamAnalysis.id == analysis_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Scam analysis not found.")
    s.verification_status = status
    s.verified_by = user.username
    record_audit(db, actor=user.username, actor_role=user.role, action="scam_analysis_verified", resource_type="scam_analysis", resource_id=s.id, details={"status": status})
    db.commit()
    return {"ok": True, "verification_status": s.verification_status}


@router.get("/profiles")
def list_profiles(case_id: Optional[str] = None, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(AccountProfile)
    if case_id:
        q = q.filter(AccountProfile.case_id == case_id)
    return {
        "disclaimer": "Profiles are structured investigative intelligence, not conclusive identification of an individual.",
        "items": [
            {
                "id": p.id,
                "case_id": p.case_id,
                "conversation_id": p.conversation_id,
                "platform": p.platform,
                "account_identifier": p.account_identifier,
                "disclosed_names": p.disclosed_names,
                "contact_identifiers": p.contact_identifiers,
                "financial_identifiers": p.financial_identifiers,
                "websites": p.websites,
                "claimed_locations": p.claimed_locations,
                "fraud_type": p.fraud_type,
                "findings_summary": p.findings_summary,
                "cross_platform_matches": p.cross_platform_matches,
                "contradictions": p.contradictions,
                "unresolved_questions": p.unresolved_questions,
                "evidence_refs": p.evidence_refs,
                "verification_status": p.verification_status,
                "investigator_remarks": p.investigator_remarks,
                "updated_at": p.updated_at,
            }
            for p in q.all()
        ],
    }


@router.post("/profiles/{profile_id}/review")
def review_profile(profile_id: str, payload: ProfileReview, user: User = Depends(require_role("reviewer")), db: Session = Depends(get_db)):
    p = db.query(AccountProfile).filter(AccountProfile.id == profile_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Profile not found.")
    p.verification_status = payload.verification_status
    p.investigator_remarks = payload.investigator_remarks
    record_audit(db, actor=user.username, actor_role=user.role, action="profile_reviewed", resource_type="profile", resource_id=p.id, details={"status": payload.verification_status})
    db.commit()
    return {"ok": True, "id": p.id, "verification_status": p.verification_status}


@router.get("/ai-explanations")
def list_ai_explanations(case_id: Optional[str] = None, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(AIActionLog)
    if case_id:
        q = q.filter(AIActionLog.case_id == case_id)
    logs = q.order_by(AIActionLog.created_at.desc()).limit(60).all()
    return {
        "items": [
            {
                "id": a.id,
                "case_id": a.case_id,
                "conversation_id": a.conversation_id,
                "agent_name": a.agent_name,
                "action_type": a.action_type,
                "prompt_message_ids": a.prompt_message_ids,
                "proposed_text": a.proposed_text,
                "reasoning": a.reasoning,
                "gap_identified": a.gap_identified,
                "contradiction_detected": a.contradiction_detected,
                "language": a.language,
                "safety_passed": a.safety_passed,
                "safety_checks": a.safety_checks,
                "executed": a.executed,
                "latency_ms": a.latency_ms,
                "llm_backend": a.llm_backend,
                "created_at": a.created_at,
            }
            for a in logs
        ]
    }
