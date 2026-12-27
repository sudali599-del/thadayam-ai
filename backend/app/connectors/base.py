from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseConnector(ABC):
    """
    Standardized platform integration interface (Section B(n)).
    Keeps AI conversation & intelligence modules independent of platform APIs.
    """

    platform: str = "generic"
    display_name: str = "Generic Platform"
    is_simulated: bool = False

    @abstractmethod
    async def check_status(self, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Return honest status: Connected | Restricted | Pending Approval | Missing Credentials | Error | Simulated."""

    @abstractmethod
    async def send_message(
        self,
        recipient_id: str,
        text: str,
        credentials: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Send a permitted outgoing message through the official platform mechanism."""

    async def receive_messages(self, credentials: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Pull incoming messages where polling is supported; webhook platforms return []."""
        return []

    async def get_history(self, conversation_id: str, credentials: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Retrieve conversation history where authorized."""
        return []

    async def get_delivery_status(self, external_msg_id: str, credentials: Optional[Dict[str, Any]] = None) -> str:
        return "unknown"

    async def handle_attachment(self, attachment_ref: str, credentials: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {"supported": False, "reason": "Attachment fetch not supported or not authorized."}

    def capabilities(self) -> Dict[str, bool]:
        return {
            "receive_incoming": False,
            "send_outgoing": False,
            "pull_history": False,
            "attachments": False,
            "webhooks": False,
            "outbound_init": False,
        }

    def outstanding_requirements(self) -> List[str]:
        return []

    def documentation(self) -> Dict[str, Any]:
        return {
            "platform": self.platform,
            "display_name": self.display_name,
            "is_simulated": self.is_simulated,
            "capabilities": self.capabilities(),
            "outstanding_requirements": self.outstanding_requirements(),
        }
