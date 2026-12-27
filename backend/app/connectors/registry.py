from __future__ import annotations

from typing import Dict, List

from app.connectors.base import BaseConnector
from app.connectors.ecommerce import AdaptiveEcommerceAgent, TestHarnessConnector
from app.connectors.social_connectors import (
    InstagramConnector,
    MessengerConnector,
    WhatsAppConnector,
    XTwitterConnector,
)
from app.connectors.telegram import TelegramConnector

CONNECTORS: Dict[str, BaseConnector] = {
    "telegram": TelegramConnector(),
    "instagram": InstagramConnector(),
    "whatsapp": WhatsAppConnector(),
    "messenger": MessengerConnector(),
    "x": XTwitterConnector(),
    "ecommerce": AdaptiveEcommerceAgent(),
    "test_harness": TestHarnessConnector(),
}


def get_connector(platform: str) -> BaseConnector:
    return CONNECTORS.get(platform.lower(), CONNECTORS["test_harness"])


def list_connector_docs() -> List[Dict]:
    return [c.documentation() for c in CONNECTORS.values()]
