from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.security import sha256_text
from app.models.entities import ExtractedIndicator, Message


def verify_case_evidence(db: Session, case_id: str) -> Dict[str, Any]:
    """
    Verify integrity of immutable original messages (SHA-256 recomputation)
    and check that every extracted indicator links to an intact source message.
    """
    messages: List[Message] = db.query(Message).filter(Message.case_id == case_id).all()
    indicators: List[ExtractedIndicator] = db.query(ExtractedIndicator).filter(ExtractedIndicator.case_id == case_id).all()

    msg_map = {m.id: m for m in messages}
    tampered_messages: List[str] = []
    for m in messages:
        expected = sha256_text(f"{m.conversation_id}|{m.direction}|{m.sender_type}|{m.content}")
        if m.sha256_hash != expected:
            tampered_messages.append(m.id)

    orphan_indicators = [i.id for i in indicators if i.source_message_id not in msg_map]
    unverified_indicators = sum(1 for i in indicators if i.verification_status == "pending")

    valid_links = len(indicators) - len(orphan_indicators)
    link_rate = round((valid_links / len(indicators)) * 100, 1) if indicators else 100.0
    integrity_ok = len(tampered_messages) == 0 and len(orphan_indicators) == 0

    return {
        "case_id": case_id,
        "integrity_valid": integrity_ok,
        "total_messages": len(messages),
        "tampered_message_ids": tampered_messages,
        "total_indicators": len(indicators),
        "orphan_indicator_ids": orphan_indicators,
        "evidence_link_rate_pct": link_rate,
        "unverified_indicators": unverified_indicators,
    }
