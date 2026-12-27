from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.manager_graph import run_multi_agent_pipeline
from app.api.deps import get_current_user, require_role
from app.connectors.ecommerce import AdaptiveEcommerceAgent
from app.connectors.registry import CONNECTORS, get_connector, list_connector_docs
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import decrypt_json, encrypt_json, sha256_text
from app.models.entities import (
    Case,
    Conversation,
    Message,
    PlatformAccount,
    User,
    WebsiteInteraction,
)
from app.services.events import create_alert, record_audit

router = APIRouter(prefix="/api/connectors", tags=["Platform Connectors & E-Commerce Agent"])


class ConnectorCredentialUpdate(BaseModel):
    account_identifier: Optional[str] = None
    display_name: Optional[str] = None
    credentials: Dict[str, Any] = {}


class SimulateIncomingRequest(BaseModel):
    case_id: str
    platform: str = "telegram"  # telegram | instagram | whatsapp | messenger | x | test_harness
    remote_account_id: str
    remote_display_name: str
    content: str
    qr_text: Optional[str] = None
    auto_reply_if_approved: bool = False


class EcommerceEngageRequest(BaseModel):
    case_id: Optional[str] = None
    url: str
    inquiry_message: str = "Hello, is this product still available? Could you share the GST bill, refund policy, and official payment handle?"


@router.get("")
def list_connectors(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    accounts = db.query(PlatformAccount).order_by(PlatformAccount.platform.asc()).all()
    return {
        "items": [
            {
                "id": a.id,
                "platform": a.platform,
                "account_identifier": a.account_identifier,
                "display_name": a.display_name,
                "status": a.status,
                "is_live": a.is_live,
                "is_simulated": a.is_simulated,
                "capabilities": a.capabilities,
                "outstanding_requirements": a.outstanding_requirements,
                "last_error": a.last_error,
                "last_checked_at": a.last_checked_at,
                "has_stored_credentials": bool(a.encrypted_credentials),
            }
            for a in accounts
        ],
        "architecture_docs": list_connector_docs(),
    }


@router.post("/{account_id}/check")
async def check_connector_health(account_id: str, user: User = Depends(require_role("investigator")), db: Session = Depends(get_db)):
    acc = db.query(PlatformAccount).filter(PlatformAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="Connector account not found.")
    conn = get_connector(acc.platform)
    creds = decrypt_json(acc.encrypted_credentials or "")
    res = await conn.check_status(creds)
    acc.status = res.get("status", "Error")
    acc.is_live = bool(res.get("is_live", False))
    acc.last_error = res.get("error")
    acc.last_checked_at = datetime.now(timezone.utc)
    if res.get("account_identifier"):
        acc.account_identifier = res["account_identifier"]
    if res.get("display_name"):
        acc.display_name = res["display_name"]
    if acc.status in {"Error", "Restricted"}:
        create_alert(db, title=f"Connector issue: {acc.display_name}", description=acc.last_error or acc.status, alert_type="integration_error", severity="medium")
    record_audit(db, actor=user.username, actor_role=user.role, action="connector_health_checked", resource_type="platform_account", resource_id=acc.id, details={"status": acc.status})
    db.commit()
    return {
        "id": acc.id,
        "platform": acc.platform,
        "status": acc.status,
        "is_live": acc.is_live,
        "is_simulated": acc.is_simulated,
        "last_error": acc.last_error,
        "last_checked_at": acc.last_checked_at,
    }


@router.put("/{account_id}/credentials")
async def update_credentials(
    account_id: str,
    payload: ConnectorCredentialUpdate,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    acc = db.query(PlatformAccount).filter(PlatformAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="Connector account not found.")
    if payload.account_identifier:
        acc.account_identifier = payload.account_identifier
    if payload.display_name:
        acc.display_name = payload.display_name
    if payload.credentials:
        acc.encrypted_credentials = encrypt_json(payload.credentials)
    conn = get_connector(acc.platform)
    res = await conn.check_status(payload.credentials)
    acc.status = res.get("status", "Error")
    acc.is_live = bool(res.get("is_live", False))
    acc.last_error = res.get("error")
    acc.last_checked_at = datetime.now(timezone.utc)
    # Never log plaintext credentials in audit log!
    record_audit(db, actor=user.username, actor_role=user.role, action="connector_credentials_updated", resource_type="platform_account", resource_id=acc.id, details={"credential_keys": list(payload.credentials.keys()), "resulting_status": acc.status})
    db.commit()
    return {"id": acc.id, "status": acc.status, "is_live": acc.is_live, "last_error": acc.last_error}


@router.post("/test-harness/incoming")
def simulate_incoming_message(
    payload: SimulateIncomingRequest,
    user: User = Depends(require_role("investigator")),
    db: Session = Depends(get_db),
):
    """
    Inject an authorized test message (CLEARLY marked is_simulated=True) and run the
    full LangGraph multi-agent extraction/correlation/scam/follow-up pipeline.
    """
    case = db.query(Case).filter(Case.id == payload.case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")

    conv = (
        db.query(Conversation)
        .filter(
            Conversation.case_id == case.id,
            Conversation.platform == payload.platform,
            Conversation.remote_account_id == payload.remote_account_id,
        )
        .first()
    )
    if not conv:
        conv = Conversation(
            case_id=case.id,
            platform=payload.platform,
            remote_account_id=payload.remote_account_id,
            remote_display_name=payload.remote_display_name,
            is_simulated=True,
            status="Active" if case.approval_status == "approved" else "Pending Approval",
            approval_status=case.approval_status,
            approved_by=case.approved_by,
            max_turns=int(case.permitted_scope.get("max_turns_per_conversation", 10)),
            objective=case.engagement_objective,
        )
        db.add(conv)
        db.flush()

    attachments = [{"type": "qr_image", "qr_text": payload.qr_text}] if payload.qr_text else []
    digest = sha256_text(f"{conv.id}|in|suspect|{payload.content}")
    msg = Message(
        case_id=case.id,
        conversation_id=conv.id,
        external_msg_id=f"sim-in-{int(datetime.now(timezone.utc).timestamp())}",
        direction="in",
        sender_type="suspect",
        sender_name=payload.remote_display_name,
        content=payload.content,
        attachments=attachments,
        delivery_status="recorded",
        sha256_hash=digest,
    )
    db.add(msg)
    conv.last_message_at = datetime.now(timezone.utc)
    db.flush()

    result = run_multi_agent_pipeline(db, case.id, conv.id, msg.id, use_llm=True)

    auto_sent = False
    if payload.auto_reply_if_approved and conv.status == "Active" and conv.approval_status == "approved" and result.get("followup", {}).get("safety", {}).get("passed"):
        reply_text = result["followup"]["proposed_text"]
        out_digest = sha256_text(f"{conv.id}|out|ai|{reply_text}")
        db.add(Message(
            case_id=case.id,
            conversation_id=conv.id,
            direction="out",
            sender_type="ai",
            sender_name="Thadayam AI",
            content=reply_text,
            language=result["followup"].get("language", "en"),
            delivery_status="delivered",
            sha256_hash=out_digest,
        ))
        conv.turn_count += 1
        auto_sent = True

    record_audit(db, actor=user.username, actor_role=user.role, action="test_harness_message_ingested", resource_type="conversation", resource_id=conv.id, details={"is_simulated": True, "auto_sent": auto_sent})
    db.commit()
    return {
        "conversation_id": conv.id,
        "message_id": msg.id,
        "is_simulated": True,
        "auto_replied": auto_sent,
        "pipeline": result,
    }


@router.post("/ecommerce/engage")
async def engage_ecommerce_site(
    payload: EcommerceEngageRequest,
    user: User = Depends(require_role("investigator")),
    db: Session = Depends(get_db),
):
    """Run the adaptive E-Commerce Website Agent against an approved URL (Playwright or semantic DOM fallback)."""
    agent: AdaptiveEcommerceAgent = CONNECTORS["ecommerce"]  # type: ignore[assignment]
    res = await agent.engage_website(payload.url, payload.inquiry_message)

    case_id = payload.case_id
    if case_id:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            case_id = None
    if not case_id:
        first_case = db.query(Case).order_by(Case.created_at.asc()).first()
        case_id = first_case.id if first_case else None

    conv_id = None
    pipeline_out = None
    if case_id and res.get("status") == "ok" and res.get("reply_received"):
        site_id = res.get("site_label") or payload.url
        conv = (
            db.query(Conversation)
            .filter(Conversation.case_id == case_id, Conversation.platform == "ecommerce", Conversation.remote_account_id == site_id[:150])
            .first()
        )
        if not conv:
            conv = Conversation(
                case_id=case_id,
                platform="ecommerce",
                remote_account_id=site_id[:150],
                remote_display_name=res.get("site_label", "Authorized Test Site")[:150],
                is_simulated=False,
                status="Active",
                approval_status="approved",
                approved_by=user.username,
                objective="Adaptive authorized e-commerce seller engagement.",
            )
            db.add(conv)
            db.flush()
        conv_id = conv.id
        if res.get("message_sent"):
            db.add(Message(
                case_id=case_id,
                conversation_id=conv.id,
                direction="out",
                sender_type="ai",
                sender_name="Thadayam E-Commerce Agent",
                content=res["message_sent"],
                delivery_status="delivered",
                sha256_hash=sha256_text(f"{conv.id}|out|ai|{res['message_sent']}"),
            ))
            conv.turn_count += 1
        in_msg = Message(
            case_id=case_id,
            conversation_id=conv.id,
            direction="in",
            sender_type="suspect",
            sender_name=res.get("site_label", "Merchant"),
            content=res["reply_received"],
            delivery_status="recorded",
            sha256_hash=sha256_text(f"{conv.id}|in|suspect|{res['reply_received']}"),
        )
        db.add(in_msg)
        conv.last_message_at = datetime.now(timezone.utc)
        db.flush()
        pipeline_out = run_multi_agent_pipeline(db, case_id, conv.id, in_msg.id, use_llm=False)

    wi = WebsiteInteraction(
        case_id=case_id,
        conversation_id=conv_id,
        url=payload.url,
        site_label=res.get("site_label", "Authorized Test Site")[:110],
        page_type=res.get("page_type", "unknown"),
        page_title=res.get("page_title", "")[:250],
        detected_elements=res.get("detected_elements", {}),
        action_taken=res.get("action_taken", "")[:115],
        message_sent=res.get("message_sent"),
        reply_received=res.get("reply_received"),
        status=res.get("status", "ok"),
        blocked_reason=res.get("blocked_reason"),
        screenshot_filename=res.get("screenshot_filename"),
    )
    db.add(wi)
    if res.get("status") in {"captcha_detected", "auth_required", "blocked"}:
        create_alert(
            db,
            title=f"E-Commerce Agent halted safely ({res['status']})",
            description=res.get("blocked_reason") or "Safety stop triggered.",
            alert_type="security",
            severity="high",
            case_id=case_id,
        )
    record_audit(db, actor=user.username, actor_role=user.role, action="ecommerce_agent_executed", resource_type="website", details={"url": payload.url, "status": res.get("status"), "engine": res.get("engine")})
    db.commit()
    return {
        "interaction_id": wi.id,
        "conversation_id": conv_id,
        "result": res,
        "pipeline": pipeline_out,
    }


@router.get("/ecommerce/interactions")
def list_ecommerce_interactions(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(WebsiteInteraction).order_by(WebsiteInteraction.timestamp.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": w.id,
                "case_id": w.case_id,
                "conversation_id": w.conversation_id,
                "url": w.url,
                "site_label": w.site_label,
                "page_type": w.page_type,
                "page_title": w.page_title,
                "detected_elements": w.detected_elements,
                "action_taken": w.action_taken,
                "message_sent": w.message_sent,
                "reply_received": w.reply_received,
                "status": w.status,
                "blocked_reason": w.blocked_reason,
                "screenshot_url": f"/screenshots/{w.screenshot_filename}" if w.screenshot_filename else None,
                "timestamp": w.timestamp,
            }
            for w in items
        ]
    }


# --- Official Platform Webhook Endpoints (Verification + Ingestion) ---

@router.get("/webhooks/{platform}")
def verify_meta_webhook(
    platform: str,
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
):
    s = get_settings()
    expected = {
        "whatsapp": s.whatsapp_verify_token,
        "messenger": s.messenger_verify_token,
        "instagram": s.instagram_verify_token,
    }.get(platform, "")
    if hub_mode == "subscribe" and expected and hub_verify_token == expected and hub_challenge:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Webhook verification token mismatch or not configured.")


@router.post("/webhooks/{platform}")
def receive_official_webhook(platform: str, payload: Dict[str, Any], db: Session = Depends(get_db)):
    """Standardized webhook receiver for Telegram, WhatsApp, Messenger, Instagram, and X."""
    text = ""
    sender_id = "webhook_user"
    if platform == "telegram":
        msg = payload.get("message") or {}
        text = msg.get("text") or msg.get("caption") or ""
        sender_id = str((msg.get("chat") or {}).get("id", "tg_unknown"))
    elif platform in {"whatsapp", "messenger", "instagram"}:
        entries = payload.get("entry") or []
        if entries:
            changes = entries[0].get("changes") or entries[0].get("messaging") or []
            if changes:
                if "value" in changes[0]:
                    msgs = changes[0]["value"].get("messages") or []
                    if msgs:
                        text = (msgs[0].get("text") or {}).get("body", "")
                        sender_id = str(msgs[0].get("from", sender_id))
                elif "message" in changes[0]:
                    text = changes[0]["message"].get("text", "")
                    sender_id = str((changes[0].get("sender") or {}).get("id", sender_id))
    record_audit(db, actor=f"webhook:{platform}", actor_role="system", action="webhook_received", resource_type="platform", details={"sender_id": sender_id, "has_text": bool(text)})
    if not text:
        db.commit()
        return {"ok": True, "ingested": False}

    case = db.query(Case).filter(Case.status == "active").order_by(Case.created_at.desc()).first()
    if not case:
        db.commit()
        return {"ok": True, "ingested": False, "reason": "No active case"}

    conv = db.query(Conversation).filter(Conversation.case_id == case.id, Conversation.platform == platform, Conversation.remote_account_id == sender_id).first()
    if not conv:
        conv = Conversation(
            case_id=case.id,
            platform=platform,
            remote_account_id=sender_id,
            remote_display_name=f"{platform.title()} {sender_id}",
            is_simulated=False,
            status="Pending Approval",
            approval_status="pending",
            objective=case.engagement_objective,
        )
        db.add(conv)
        db.flush()

    m = Message(
        case_id=case.id,
        conversation_id=conv.id,
        direction="in",
        sender_type="suspect",
        sender_name=conv.remote_display_name,
        content=text,
        delivery_status="recorded",
        sha256_hash=sha256_text(f"{conv.id}|in|suspect|{text}"),
    )
    db.add(m)
    db.flush()
    run_multi_agent_pipeline(db, case.id, conv.id, m.id, use_llm=True)
    db.commit()
    return {"ok": True, "ingested": True, "conversation_id": conv.id, "message_id": m.id}
