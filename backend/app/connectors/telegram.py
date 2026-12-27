from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from app.connectors.base import BaseConnector
from app.core.config import get_settings


class TelegramConnector(BaseConnector):
    """Official Telegram Bot API connector (api.telegram.org)."""

    platform = "telegram"
    display_name = "Telegram"

    def _token(self, credentials: Optional[Dict[str, Any]] = None) -> str:
        if credentials and credentials.get("bot_token"):
            return str(credentials["bot_token"]).strip()
        return get_settings().telegram_bot_token.strip()

    async def check_status(self, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token = self._token(credentials)
        if not token:
            return {
                "status": "Missing Credentials",
                "is_live": False,
                "error": "TELEGRAM_BOT_TOKEN is not configured. Add an authorized @BotFather token to enable live Telegram connectivity.",
            }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(f"https://api.telegram.org/bot{token}/getMe")
                if r.status_code == 200 and r.json().get("ok"):
                    me = r.json()["result"]
                    return {
                        "status": "Connected",
                        "is_live": True,
                        "account_identifier": f"@{me.get('username', me.get('id'))}",
                        "display_name": me.get("first_name", "Telegram Bot"),
                        "error": None,
                    }
                return {"status": "Error", "is_live": False, "error": f"Telegram API returned HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"status": "Error", "is_live": False, "error": f"Network/API error reaching api.telegram.org: {exc}"}

    async def receive_messages(self, credentials: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        token = self._token(credentials)
        if not token:
            return []
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(f"https://api.telegram.org/bot{token}/getUpdates", params={"timeout": 1})
                if r.status_code != 200 or not r.json().get("ok"):
                    return []
                out = []
                for upd in r.json().get("result", []):
                    msg = upd.get("message") or {}
                    text = msg.get("text") or msg.get("caption")
                    if not text:
                        continue
                    frm = msg.get("from", {})
                    chat = msg.get("chat", {})
                    out.append({
                        "external_msg_id": str(msg.get("message_id")),
                        "remote_account_id": str(chat.get("id", frm.get("id"))),
                        "remote_display_name": f"{frm.get('first_name', '')} {frm.get('last_name', '')}".strip() or frm.get("username", "Telegram User"),
                        "content": text,
                        "attachments": [{"type": "photo", "ref": msg["photo"][-1]["file_id"]}] if msg.get("photo") else [],
                    })
                return out
        except Exception:
            return []

    async def send_message(self, recipient_id: str, text: str, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token = self._token(credentials)
        if not token:
            return {"ok": False, "status": "failed", "error": "Missing TELEGRAM_BOT_TOKEN; cannot send live message."}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": recipient_id, "text": text},
                )
                if r.status_code == 200 and r.json().get("ok"):
                    return {"ok": True, "status": "sent", "external_msg_id": str(r.json()["result"]["message_id"])}
                return {"ok": False, "status": "failed", "error": f"Telegram send error HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "error": str(exc)}

    def capabilities(self) -> Dict[str, bool]:
        return {
            "receive_incoming": True,
            "send_outgoing": True,
            "pull_history": False,  # Bot API only receives new updates
            "attachments": True,
            "webhooks": True,
            "outbound_init": False,  # Users must initiate chat with a Telegram bot
        }

    def outstanding_requirements(self) -> List[str]:
        return [
            "Authorized Telegram Bot Token from @BotFather (TELEGRAM_BOT_TOKEN).",
            "Webhook HTTPS endpoint or polling enabled for incoming updates.",
            "Note: Bot API cannot initiate unsolicited DMs; consenting test user must message the bot first.",
        ]
