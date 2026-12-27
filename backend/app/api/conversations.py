from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.manager_graph import run_multi_agent_pipeline
from app.api.deps import get_current_user, require_role
from app.connectors.registry import get_connector
from app.core.database import get_db
from app.core.security import decrypt_json, sha256_text
from app.models.entities import (
    AIActionLog,
    Conversation,
    EvidenceAnnotation,
    ExtractedIndicator,
    Message,
    PlatformAccount,
    User,
)


def _load_platform_creds(db: Session, platform: str) -> Dict[str, Any]:
    acc = db.query(PlatformAccount).filter(PlatformAccount.platform == platform).first()
    if acc and acc.encrypted_credentials:
        return decrypt_json(acc.encrypted_credentials)
    return {}
from app.services.events import record_audit

router = APIRouter(prefix="/api/conversations", tags=["Conversations & Investigator Controls"])


class ManualReplyRequest(BaseModel):
    content: str
    send_via_connector: bool = True


class AnnotationRequest(BaseModel):
    target_type: str = "message"
    target_id: str
    annotation_type: str = "remark"
    content: str


class AIFeedbackRequest(BaseModel):
    feedback: str


def _serialize_conv(c: Conversation, db: Session) -> Dict[str, Any]:
    msg_count = db.query(Message).filter(Message.conversation_id == c.id).count()
    ind_count = db.query(ExtractedIndicator).filter(ExtractedIndicator.conversation_id == c.id).count()
    last_msg = db.query(Message).filter(Message.conversation_id == c.id).order_by(Message.timestamp.desc()).first()
    return {
        "id": c.id,
        "case_id": c.case_id,
        "platform": c.platform,
        "remote_account_id": c.remote_account_id,
        "remote_display_name": c.remote_display_name,
        "is_simulated": c.is_simulated,
        "status": c.status,
        "approval_status": c.approval_status,
        "approved_by": c.approved_by,
        "autonomous_enabled": c.autonomous_enabled,
        "turn_count": c.turn_count,
        "max_turns": c.max_turns,
        "objective": c.objective,
        "language_detected": c.language_detected,
        "fraud_category": c.fraud_category,
        "fraud_confidence": c.fraud_confidence,
        "message_count": msg_count,
        "indicator_count": ind_count,
        "last_message_preview": (last_msg.content[:110] if last_msg else ""),
        "last_message_at": c.last_message_at or c.created_at,
    }


@router.get("")
def list_conversations(
    case_id: Optional[str] = None,
    platform: Optional[str] = None,
    status: Optional[str] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Conversation)
    if case_id:
        q = q.filter(Conversation.case_id == case_id)
    if platform:
        q = q.filter(Conversation.platform == platform)
    if status:
        q = q.filter(Conversation.status == status)
    convs = q.order_by(Conversation.last_message_at.desc(), Conversation.created_at.desc()).all()
    return {"items": [_serialize_conv(c, db) for c in convs]}


@router.get("/{conversation_id}")
def get_conversation_detail(conversation_id: str, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = db.query(Message).filter(Message.conversation_id == c.id).order_by(Message.timestamp.asc()).all()
    inds = db.query(ExtractedIndicator).filter(ExtractedIndicator.conversation_id == c.id).all()
    ai_logs = (
        db.query(AIActionLog)
        .filter(AIActionLog.conversation_id == c.id)
        .order_by(AIActionLog.created_at.desc())
        .limit(20)
        .all()
    )
    msg_ids = [m.id for m in msgs]
    annotations = (
        db.query(EvidenceAnnotation)
        .filter(EvidenceAnnotation.target_id.in_(msg_ids))
        .order_by(EvidenceAnnotation.created_at.asc())
        .all()
        if msg_ids else []
    )
    return {
        "conversation": _serialize_conv(c, db),
        "messages": [
            {
                "id": m.id,
                "external_msg_id": m.external_msg_id,
                "direction": m.direction,
                "sender_type": m.sender_type,
                "sender_name": m.sender_name,
                "content": m.content,
                "language": m.language,
                "attachments": m.attachments,
                "delivery_status": m.delivery_status,
                "error_detail": m.error_detail,
                "sha256_hash": m.sha256_hash,
                "timestamp": m.timestamp,
            }
            for m in msgs
        ],
        "indicators": [
            {
                "id": i.id,
                "source_message_id": i.source_message_id,
                "category": i.category,
                "value": i.value,
                "corrected_value": i.corrected_value,
                "classification": i.classification,
                "confidence": i.confidence,
                "explanation": i.explanation,
                "verification_status": i.verification_status,
            }
            for i in inds
        ],
        "ai_actions": [
            {
                "id": a.id,
                "agent_name": a.agent_name,
                "action_type": a.action_type,
                "prompt_message_ids": a.prompt_message_ids,
                "proposed_text": a.proposed_text,
                "reasoning": a.reasoning,
                "gap_identified": a.gap_identified,
                "contradiction_detected": a.contradiction_detected,
                "language": a.language,
                "safety_checks": a.safety_checks,
                "safety_passed": a.safety_passed,
                "executed": a.executed,
                "latency_ms": a.latency_ms,
                "llm_backend": a.llm_backend,
                "investigator_feedback": a.investigator_feedback,
                "created_at": a.created_at,
            }
            for a in ai_logs
        ],
        "annotations": [
            {
                "id": an.id,
                "target_type": an.target_type,
                "target_id": an.target_id,
                "annotation_type": an.annotation_type,
                "content": an.content,
                "author": an.author,
                "created_at": an.created_at,
            }
            for an in annotations
        ],
    }


@router.post("/{conversation_id}/control/{action}")
def control_conversation(
    conversation_id: str,
    action: str,  # approve | pause | resume | takeover | terminate | toggle_auto
    user: User = Depends(require_role("investigator")),
    db: Session = Depends(get_db),
):
    c = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if action == "approve":
        c.approval_status = "approved"
        c.approved_by = user.username
        c.status = "Active"
    elif action == "pause":
        c.status = "Paused"
        c.autonomous_enabled = False
    elif action == "resume":
        if c.approval_status != "approved":
            raise HTTPException(status_code=400, detail="Conversation must be approved before resuming.")
        c.status = "Active"
    elif action == "takeover":
        c.status = "Takeover"
        c.autonomous_enabled = False
    elif action == "terminate":
        c.status = "Completed"
        c.autonomous_enabled = False
    elif action == "toggle_auto":
        if c.approval_status != "approved":
            raise HTTPException(status_code=400, detail="Approve engagement first.")
        c.autonomous_enabled = not c.autonomous_enabled
    else:
        raise HTTPException(status_code=400, detail=f"Unknown control action: {action}")
    record_audit(db, actor=user.username, actor_role=user.role, action=f"conversation_{action}", resource_type="conversation", resource_id=c.id)
    db.commit()
    return _serialize_conv(c, db)


@router.post("/{conversation_id}/manual-reply")
async def send_manual_reply(
    conversation_id: str,
    payload: ManualReplyRequest,
    user: User = Depends(require_role("investigator")),
    db: Session = Depends(get_db),
):
    c = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if c.status == "Completed":
        raise HTTPException(status_code=400, detail="Conversation is terminated.")

    delivery_status = "recorded"
    err = None
    ext_id = None
    if payload.send_via_connector:
        if c.is_simulated:
            res = await get_connector("test_harness").send_message(c.remote_account_id, payload.content)
        else:
            creds = _load_platform_creds(db, c.platform)
            res = await get_connector(c.platform).send_message(c.remote_account_id, payload.content, credentials=creds)
        delivery_status = res.get("status", "failed")
        err = res.get("error")
        ext_id = res.get("external_msg_id")

    m = Message(
        case_id=c.case_id,
        conversation_id=c.id,
        external_msg_id=ext_id,
        direction="out",
        sender_type="investigator",
        sender_name=user.full_name,
        content=payload.content,
        delivery_status=delivery_status,
        error_detail=err,
        sha256_hash=sha256_text(f"{c.id}|out|investigator|{payload.content}"),
    )
    db.add(m)
    c.turn_count += 1
    c.last_message_at = datetime.now(timezone.utc)
    record_audit(db, actor=user.username, actor_role=user.role, action="manual_reply_sent", resource_type="conversation", resource_id=c.id, details={"delivery_status": delivery_status})
    db.commit()
    return {"message_id": m.id, "delivery_status": delivery_status, "error": err}


@router.post("/{conversation_id}/ai-suggest")
def trigger_ai_suggestion(
    conversation_id: str,
    user: User = Depends(require_role("investigator")),
    db: Session = Depends(get_db),
):
    c = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    last_in = (
        db.query(Message)
        .filter(Message.conversation_id == c.id, Message.direction == "in")
        .order_by(Message.timestamp.desc())
        .first()
    )
    if not last_in:
        raise HTTPException(status_code=400, detail="No incoming message to analyze.")
    out = run_multi_agent_pipeline(db, c.case_id, c.id, last_in.id, use_llm=True)
    db.commit()
    return out


@router.post("/{conversation_id}/ai-actions/{action_log_id}/approve-send")
async def approve_and_send_ai_reply(
    conversation_id: str,
    action_log_id: str,
    user: User = Depends(require_role("investigator")),
    db: Session = Depends(get_db),
):
    c = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    log = db.query(AIActionLog).filter(AIActionLog.id == action_log_id, AIActionLog.conversation_id == conversation_id).first()
    if not c or not log or not log.proposed_text:
        raise HTTPException(status_code=404, detail="Conversation or AI proposal not found.")
    if c.status not in {"Active", "Pending Approval"}:
        raise HTTPException(status_code=400, detail=f"Cannot send while conversation status is '{c.status}'.")
    if not log.safety_passed:
        raise HTTPException(status_code=400, detail="AI proposal failed safety checks and cannot be sent automatically.")

    c.status = "Active"
    c.approval_status = "approved"
    c.approved_by = user.username
    conn = get_connector("test_harness" if c.is_simulated else c.platform)
    creds = {} if c.is_simulated else _load_platform_creds(db, c.platform)
    send_res = await conn.send_message(c.remote_account_id, log.proposed_text, credentials=creds)
    m = Message(
        case_id=c.case_id,
        conversation_id=c.id,
        external_msg_id=send_res.get("external_msg_id"),
        direction="out",
        sender_type="ai",
        sender_name="Thadayam AI",
        content=log.proposed_text,
        language=log.language,
        delivery_status=send_res.get("status", "delivered"),
        error_detail=send_res.get("error"),
        sha256_hash=sha256_text(f"{c.id}|out|ai|{log.proposed_text}"),
    )
    db.add(m)
    log.executed = True
    c.turn_count += 1
    c.last_message_at = datetime.now(timezone.utc)
    record_audit(db, actor=user.username, actor_role=user.role, action="ai_reply_approved_sent", resource_type="conversation", resource_id=c.id, details={"action_log_id": log.id})
    db.commit()
    return {"ok": True, "message_id": m.id, "delivery_status": m.delivery_status}


@router.post("/{conversation_id}/ai-actions/{action_log_id}/feedback")
def save_ai_feedback(
    conversation_id: str,
    action_log_id: str,
    payload: AIFeedbackRequest,
    user: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    log = db.query(AIActionLog).filter(AIActionLog.id == action_log_id, AIActionLog.conversation_id == conversation_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="AI action log not found.")
    log.investigator_feedback = payload.feedback
    record_audit(db, actor=user.username, actor_role=user.role, action="ai_feedback_recorded", resource_type="ai_action", resource_id=log.id)
    db.commit()
    return {"ok": True}


@router.post("/{conversation_id}/annotations")
def add_annotation(
    conversation_id: str,
    payload: AnnotationRequest,
    user: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    c = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    an = EvidenceAnnotation(
        case_id=c.case_id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        annotation_type=payload.annotation_type,
        content=payload.content,
        author=user.username,
        author_type="investigator",
    )
    db.add(an)
    record_audit(db, actor=user.username, actor_role=user.role, action="annotation_added", resource_type=payload.target_type, resource_id=payload.target_id)
    db.commit()
    return {"id": an.id, "content": an.content, "author": an.author, "created_at": an.created_at}
