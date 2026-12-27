from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.agents.manager_graph import run_multi_agent_pipeline
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import decrypt_json, sha256_text
from app.models.entities import Case, Conversation, Message, PlatformAccount
from app.services.events import record_audit, ws_manager


def _get_telegram_token() -> Optional[str]:
    settings = get_settings()
    db = SessionLocal()
    try:
        acc = db.query(PlatformAccount).filter(PlatformAccount.platform == "telegram").first()
        if acc and acc.encrypted_credentials:
            creds = decrypt_json(acc.encrypted_credentials)
            tok = str(creds.get("bot_token", "")).strip()
            if tok:
                return tok
    finally:
        db.close()
    env_tok = settings.telegram_bot_token.strip()
    return env_tok or None


async def telegram_live_poller(stop_event: asyncio.Event) -> None:
    """
    Real-time background Telegram Bot API poller.
    When an authorized TELEGRAM_BOT_TOKEN is configured (via .env or encrypted UI settings),
    real incoming Telegram messages are ingested automatically within ~2 seconds — NO ngrok needed!
    """
    offset = 0
    last_token: Optional[str] = None

    while not stop_event.is_set():
        token = _get_telegram_token()
        if not token:
            await asyncio.sleep(3.0)
            continue

        if token != last_token:
            last_token = token
            offset = 0

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(
                    f"https://api.telegram.org/bot{token}/getUpdates",
                    params={"offset": offset, "timeout": 2},
                )
                if r.status_code != 200:
                    await asyncio.sleep(4.0)
                    continue
                data = r.json()
                if not data.get("ok"):
                    await asyncio.sleep(4.0)
                    continue

                for upd in data.get("result", []):
                    upd_id = int(upd.get("update_id", 0))
                    offset = max(offset, upd_id + 1)
                    msg_obj = upd.get("message") or upd.get("edited_message") or {}
                    text = msg_obj.get("text") or msg_obj.get("caption")
                    if not text:
                        continue

                    chat = msg_obj.get("chat") or {}
                    frm = msg_obj.get("from") or {}
                    chat_id = str(chat.get("id", frm.get("id", "")))
                    if not chat_id:
                        continue
                    ext_msg_id = str(msg_obj.get("message_id", upd_id))
                    display_name = (
                        f"{frm.get('first_name', '')} {frm.get('last_name', '')}".strip()
                        or frm.get("username")
                        or f"Telegram {chat_id}"
                    )
                    attachments = (
                        [{"type": "photo", "ref": msg_obj["photo"][-1]["file_id"]}]
                        if msg_obj.get("photo")
                        else []
                    )

                    event_payload = await _ingest_live_telegram_message(
                        chat_id=chat_id,
                        display_name=display_name,
                        ext_msg_id=ext_msg_id,
                        text=text,
                        attachments=attachments,
                        token=token,
                    )
                    if event_payload:
                        await ws_manager.broadcast_alert(event_payload)
                        if event_payload.get("case_id"):
                            await ws_manager.broadcast_case_event(event_payload["case_id"], event_payload)

        except Exception:
            await asyncio.sleep(4.0)
            continue

        await asyncio.sleep(1.0)


async def _ingest_live_telegram_message(
    chat_id: str,
    display_name: str,
    ext_msg_id: str,
    text: str,
    attachments: list,
    token: str,
) -> Optional[dict]:
    db = SessionLocal()
    try:
        # Ensure idempotency
        existing_msg = (
            db.query(Message)
            .filter(Message.external_msg_id == f"tg-{chat_id}-{ext_msg_id}")
            .first()
        )
        if existing_msg:
            return None

        # Attach to active case, or auto-create a live intake case so nothing is lost
        case = (
            db.query(Case)
            .filter(Case.status == "active")
            .order_by(Case.updated_at.desc())
            .first()
        )
        if not case:
            case = Case(
                case_ref=f"LIVE-TG-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M')}",
                title="Live Telegram Incoming Investigation",
                cybercrime_category="Unclassified (Live Intake)",
                status="active",
                priority="high",
                engagement_objective="Capture disclosed contact, payment, and website indicators safely via authorized Telegram bot.",
                approval_status="pending",
                created_by="telegram_live_poller",
            )
            db.add(case)
            db.flush()

        conv = (
            db.query(Conversation)
            .filter(
                Conversation.platform == "telegram",
                Conversation.remote_account_id == chat_id,
            )
            .first()
        )
        if not conv:
            conv = Conversation(
                case_id=case.id,
                platform="telegram",
                remote_account_id=chat_id,
                remote_display_name=display_name,
                external_conversation_id=chat_id,
                is_simulated=False,
                status="Pending Approval",
                approval_status="pending",
                autonomous_enabled=False,
                max_turns=int(case.permitted_scope.get("max_turns_per_conversation", 10)),
                objective=case.engagement_objective,
            )
            db.add(conv)
            db.flush()

        msg = Message(
            case_id=conv.case_id,
            conversation_id=conv.id,
            external_msg_id=f"tg-{chat_id}-{ext_msg_id}",
            direction="in",
            sender_type="suspect",
            sender_name=display_name,
            content=text,
            attachments=attachments,
            delivery_status="recorded",
            sha256_hash=sha256_text(f"{conv.id}|in|suspect|{text}"),
        )
        db.add(msg)
        conv.last_message_at = datetime.now(timezone.utc)
        db.flush()

        # Run full LangGraph pipeline in worker thread so Ollama NEVER blocks FastAPI's event loop!
        result = await asyncio.to_thread(
            run_multi_agent_pipeline, db, conv.case_id, conv.id, msg.id, True
        )

        # Auto-send reply ONLY if investigator explicitly approved & enabled autonomous mode + safety passed
        auto_sent = False
        followup = result.get("followup", {})
        if (
            conv.approval_status == "approved"
            and conv.autonomous_enabled
            and conv.status == "Active"
            and followup.get("safety", {}).get("passed")
            and followup.get("proposed_text")
        ):
            async with httpx.AsyncClient(timeout=8.0) as client:
                sr = await client.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": followup["proposed_text"]},
                )
                if sr.status_code == 200 and sr.json().get("ok"):
                    sent_id = str(sr.json()["result"]["message_id"])
                    db.add(Message(
                        case_id=conv.case_id,
                        conversation_id=conv.id,
                        external_msg_id=f"tg-{chat_id}-{sent_id}",
                        direction="out",
                        sender_type="ai",
                        sender_name="Thadayam AI",
                        content=followup["proposed_text"],
                        language=followup.get("language", "en"),
                        delivery_status="sent",
                        sha256_hash=sha256_text(f"{conv.id}|out|ai|{followup['proposed_text']}"),
                    ))
                    conv.turn_count += 1
                    auto_sent = True

        # Update connector status honestly as Connected live
        acc = db.query(PlatformAccount).filter(PlatformAccount.platform == "telegram").first()
        if acc:
            acc.status = "Connected"
            acc.is_live = True
            acc.last_error = None
            acc.last_checked_at = datetime.now(timezone.utc)

        record_audit(
            db,
            actor="telegram_live_poller",
            actor_role="system",
            action="live_telegram_message_ingested",
            resource_type="conversation",
            resource_id=conv.id,
            details={"is_simulated": False, "auto_sent": auto_sent, "new_indicators": result.get("extracted_count", 0)},
        )
        db.commit()

        return {
            "event": "live_message",
            "platform": "telegram",
            "case_id": conv.case_id,
            "conversation_id": conv.id,
            "sender": display_name,
            "preview": text[:100],
            "new_indicators": result.get("extracted_count", 0),
            "new_correlations": len(result.get("new_correlation_ids", [])),
            "auto_replied": auto_sent,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        db.close()
