from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from app.connectors.base import BaseConnector
from app.core.config import get_settings


class WhatsAppConnector(BaseConnector):
    """Official Meta WhatsApp Business Cloud API connector."""

    platform = "whatsapp"
    display_name = "WhatsApp"

    def _creds(self, credentials: Optional[Dict[str, Any]] = None):
        s = get_settings()
        token = (credentials or {}).get("access_token") or s.whatsapp_access_token
        phone_id = (credentials or {}).get("phone_number_id") or s.whatsapp_phone_number_id
        return str(token).strip(), str(phone_id).strip(), s.whatsapp_api_version

    async def check_status(self, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token, phone_id, ver = self._creds(credentials)
        if not token or not phone_id:
            return {
                "status": "Missing Credentials",
                "is_live": False,
                "error": "WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID are required for WhatsApp Business Cloud API.",
            }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(
                    f"https://graph.facebook.com/{ver}/{phone_id}",
                    headers={"Authorization": f"Bearer {token}"},
                )
                if r.status_code == 200:
                    data = r.json()
                    return {
                        "status": "Connected",
                        "is_live": True,
                        "account_identifier": data.get("display_phone_number", phone_id),
                        "display_name": data.get("verified_name", "WhatsApp Business Test"),
                        "error": None,
                    }
                return {"status": "Restricted", "is_live": False, "error": f"Graph API HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"status": "Error", "is_live": False, "error": str(exc)}

    async def send_message(self, recipient_id: str, text: str, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token, phone_id, ver = self._creds(credentials)
        if not token or not phone_id:
            return {"ok": False, "status": "failed", "error": "Missing WhatsApp Cloud API credentials."}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    f"https://graph.facebook.com/{ver}/{phone_id}/messages",
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                    json={"messaging_product": "whatsapp", "to": recipient_id, "type": "text", "text": {"body": text}},
                )
                if r.status_code in (200, 201):
                    msgs = r.json().get("messages", [{}])
                    return {"ok": True, "status": "sent", "external_msg_id": msgs[0].get("id")}
                return {"ok": False, "status": "failed", "error": f"HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "error": str(exc)}

    def capabilities(self) -> Dict[str, bool]:
        return {
            "receive_incoming": True,
            "send_outgoing": True,
            "pull_history": False,
            "attachments": True,
            "webhooks": True,
            "outbound_init": False,  # Requires approved template outside 24h window
        }

    def outstanding_requirements(self) -> List[str]:
        return [
            "Meta Business App with WhatsApp Cloud API enabled.",
            "Permanent System User Access Token & Test Phone Number ID.",
            "Verified HTTPS webhook URL (/api/connectors/webhooks/whatsapp) with WHATSAPP_VERIFY_TOKEN.",
            "Free-form AI replies are permitted only within the 24-hour customer-care window.",
        ]


class MessengerConnector(BaseConnector):
    """Official Meta Facebook Messenger Graph API connector."""

    platform = "messenger"
    display_name = "Facebook Messenger"

    def _token(self, credentials: Optional[Dict[str, Any]] = None) -> str:
        return ((credentials or {}).get("page_access_token") or get_settings().messenger_page_access_token).strip()

    async def check_status(self, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token = self._token(credentials)
        if not token:
            return {
                "status": "Missing Credentials",
                "is_live": False,
                "error": "MESSENGER_PAGE_ACCESS_TOKEN not configured. Meta Page & App Review required for production.",
            }
        try:
            ver = get_settings().whatsapp_api_version
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(f"https://graph.facebook.com/{ver}/me", params={"access_token": token})
                if r.status_code == 200:
                    d = r.json()
                    return {"status": "Connected", "is_live": True, "account_identifier": d.get("id"), "display_name": d.get("name"), "error": None}
                return {"status": "Restricted", "is_live": False, "error": f"Graph API HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"status": "Error", "is_live": False, "error": str(exc)}

    async def send_message(self, recipient_id: str, text: str, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token = self._token(credentials)
        if not token:
            return {"ok": False, "status": "failed", "error": "Missing MESSENGER_PAGE_ACCESS_TOKEN."}
        ver = get_settings().whatsapp_api_version
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    f"https://graph.facebook.com/{ver}/me/messages",
                    params={"access_token": token},
                    json={"recipient": {"id": recipient_id}, "message": {"text": text}},
                )
                if r.status_code == 200:
                    return {"ok": True, "status": "sent", "external_msg_id": r.json().get("message_id")}
                return {"ok": False, "status": "failed", "error": f"HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "error": str(exc)}

    def capabilities(self) -> Dict[str, bool]:
        return {
            "receive_incoming": True,
            "send_outgoing": True,
            "pull_history": True,
            "attachments": True,
            "webhooks": True,
            "outbound_init": False,
        }

    def outstanding_requirements(self) -> List[str]:
        return [
            "Meta Developer App with Messenger product & pages_messaging permission.",
            "Authorized Facebook Test Page & Page Access Token.",
            "HTTPS webhook (/api/connectors/webhooks/messenger) subscribed to messages event.",
            "Respects Meta 24-hour standard messaging window.",
        ]


class InstagramConnector(BaseConnector):
    """Official Meta Instagram Direct Messaging Graph API connector."""

    platform = "instagram"
    display_name = "Instagram DM"

    def _creds(self, credentials: Optional[Dict[str, Any]] = None):
        s = get_settings()
        token = (credentials or {}).get("access_token") or s.instagram_access_token
        ig_id = (credentials or {}).get("business_account_id") or s.instagram_business_account_id
        return str(token).strip(), str(ig_id).strip(), s.whatsapp_api_version

    async def check_status(self, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token, ig_id, ver = self._creds(credentials)
        if not token or not ig_id:
            return {
                "status": "Pending Approval",
                "is_live": False,
                "error": "INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_BUSINESS_ACCOUNT_ID required (Meta App Review for instagram_manage_messages).",
            }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(
                    f"https://graph.facebook.com/{ver}/{ig_id}",
                    params={"fields": "id,username", "access_token": token},
                )
                if r.status_code == 200:
                    d = r.json()
                    return {"status": "Connected", "is_live": True, "account_identifier": f"@{d.get('username', ig_id)}", "display_name": d.get("username"), "error": None}
                return {"status": "Restricted", "is_live": False, "error": f"Graph API HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"status": "Error", "is_live": False, "error": str(exc)}

    async def send_message(self, recipient_id: str, text: str, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        token, ig_id, ver = self._creds(credentials)
        if not token or not ig_id:
            return {"ok": False, "status": "failed", "error": "Missing Instagram Graph API credentials."}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    f"https://graph.facebook.com/{ver}/{ig_id}/messages",
                    params={"access_token": token},
                    json={"recipient": {"id": recipient_id}, "message": {"text": text}},
                )
                if r.status_code == 200:
                    return {"ok": True, "status": "sent", "external_msg_id": r.json().get("message_id")}
                return {"ok": False, "status": "failed", "error": f"HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "error": str(exc)}

    def capabilities(self) -> Dict[str, bool]:
        return {
            "receive_incoming": True,
            "send_outgoing": True,
            "pull_history": True,
            "attachments": True,
            "webhooks": True,
            "outbound_init": False,
        }

    def outstanding_requirements(self) -> List[str]:
        return [
            "Instagram Professional/Business account linked to a Facebook Page.",
            "Meta App Review approval for instagram_basic and instagram_manage_messages.",
            "HTTPS webhook (/api/connectors/webhooks/instagram) for real-time DMs.",
            "Personal Instagram accounts are unsupported by official APIs.",
        ]


class XTwitterConnector(BaseConnector):
    """Official X (Twitter) API v2 Direct Messages connector."""

    platform = "x"
    display_name = "X (Twitter)"

    def _bearer(self, credentials: Optional[Dict[str, Any]] = None) -> str:
        return ((credentials or {}).get("bearer_token") or get_settings().x_bearer_token).strip()

    async def check_status(self, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        bearer = self._bearer(credentials)
        if not bearer:
            return {
                "status": "Missing Credentials",
                "is_live": False,
                "error": "X_BEARER_TOKEN not configured. Official X API v2 Basic/Pro tier required for DM endpoints.",
            }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(
                    "https://api.twitter.com/2/users/me",
                    headers={"Authorization": f"Bearer {bearer}"},
                )
                if r.status_code == 200:
                    d = r.json().get("data", {})
                    return {"status": "Connected", "is_live": True, "account_identifier": f"@{d.get('username')}", "display_name": d.get("name"), "error": None}
                return {"status": "Restricted", "is_live": False, "error": f"X API HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"status": "Error", "is_live": False, "error": str(exc)}

    async def send_message(self, recipient_id: str, text: str, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        bearer = self._bearer(credentials)
        if not bearer:
            return {"ok": False, "status": "failed", "error": "Missing X API v2 DM credentials."}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    f"https://api.twitter.com/2/dm_conversations/with/{recipient_id}/messages",
                    headers={"Authorization": f"Bearer {bearer}", "Content-Type": "application/json"},
                    json={"text": text},
                )
                if r.status_code in (200, 201):
                    d = r.json().get("data", {})
                    return {"ok": True, "status": "sent", "external_msg_id": d.get("dm_event_id")}
                return {"ok": False, "status": "failed", "error": f"HTTP {r.status_code}: {r.text[:160]}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "error": str(exc)}

    def capabilities(self) -> Dict[str, bool]:
        return {
            "receive_incoming": True,
            "send_outgoing": True,
            "pull_history": True,
            "attachments": False,
            "webhooks": True,
            "outbound_init": False,
        }

    def outstanding_requirements(self) -> List[str]:
        return [
            "X Developer Portal Basic or Pro tier access with dm.read and dm.write scopes.",
            "OAuth 2.0 User Context token for authorized test account.",
            "Account Activity API (Enterprise/Pro) for push webhooks; otherwise polled REST.",
        ]
