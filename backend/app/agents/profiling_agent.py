from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.entities import (
    AccountProfile,
    Conversation,
    CorrelationMatch,
    ExtractedIndicator,
    Message,
    ScamAnalysis,
)


def refresh_account_profile(db: Session, conversation: Conversation) -> AccountProfile:
    """Build or update an evidence-linked suspect account profile for a conversation."""
    indicators: List[ExtractedIndicator] = (
        db.query(ExtractedIndicator)
        .filter(ExtractedIndicator.conversation_id == conversation.id)
        .all()
    )
    matches: List[CorrelationMatch] = (
        db.query(CorrelationMatch)
        .filter(
            (CorrelationMatch.source_conversation_id == conversation.id)
            | (CorrelationMatch.target_conversation_id == conversation.id)
        )
        .all()
    )
    scam: ScamAnalysis | None = (
        db.query(ScamAnalysis)
        .filter(ScamAnalysis.conversation_id == conversation.id)
        .first()
    )
    messages: List[Message] = (
        db.query(Message)
        .filter(Message.conversation_id == conversation.id)
        .order_by(Message.timestamp.asc())
        .all()
    )

    names = sorted({i.value for i in indicators if i.category in {"name", "alias"}})
    locations = sorted({i.value for i in indicators if i.category == "location"})
    websites = sorted({i.value for i in indicators if i.category in {"url", "domain"}})
    contacts = [
        {"category": i.category, "value": i.value, "classification": i.classification, "source_message_id": i.source_message_id, "status": i.verification_status}
        for i in indicators
        if i.category in {"phone", "email", "social_handle", "telegram_id", "whatsapp_id"}
    ]
    financials = [
        {"category": i.category, "value": i.value, "classification": i.classification, "source_message_id": i.source_message_id, "status": i.verification_status}
        for i in indicators
        if i.category in {"upi", "bank_account", "crypto_wallet"}
    ]

    contradictions = [m.explanation for m in matches if m.match_type == "contradiction"]
    cross_matches = [
        {
            "match_id": m.id,
            "match_type": m.match_type,
            "shared_category": m.shared_category,
            "shared_value": m.shared_value,
            "strength": m.strength,
            "status": m.status,
        }
        for m in matches
        if m.match_type != "contradiction"
    ]

    present_cats = {i.category for i in indicators}
    unresolved: List[str] = []
    if not ({"upi", "bank_account", "crypto_wallet"} & present_cats):
        unresolved.append("Payment identifier (UPI/bank/wallet) not yet disclosed.")
    if "phone" not in present_cats:
        unresolved.append("Direct phone number not yet verified.")
    if not ({"url", "domain", "email"} & present_cats):
        unresolved.append("Official website or email address not yet provided.")
    if "location" not in present_cats:
        unresolved.append("Physical office or operational location undisclosed.")
    if contradictions:
        unresolved.append("Conflicting claims require investigator review and clarification.")

    fraud_type = scam.category if scam else (conversation.fraud_category or "Unclassified")
    evidence_refs = [m.id for m in messages[:30]]

    findings = (
        f"Account {conversation.remote_account_id} on {conversation.platform.title()} "
        f"({len(messages)} recorded message(s), primary language: {conversation.language_detected.upper()}). "
        f"Extracted {len(indicators)} indicator(s), including {len(financials)} financial and {len(contacts)} contact detail(s). "
        f"Flagged {len(cross_matches)} potential cross-platform lead(s) and {len(contradictions)} contradiction(s). "
        "Intelligence profile only — not conclusive identification of an individual."
    )

    profile = (
        db.query(AccountProfile)
        .filter(AccountProfile.conversation_id == conversation.id)
        .first()
    )
    if not profile:
        profile = AccountProfile(
            case_id=conversation.case_id,
            conversation_id=conversation.id,
            platform=conversation.platform,
            account_identifier=conversation.remote_account_id,
        )
        db.add(profile)

    profile.disclosed_names = names
    profile.contact_identifiers = contacts
    profile.financial_identifiers = financials
    profile.websites = websites
    profile.claimed_locations = locations
    profile.fraud_type = fraud_type
    profile.findings_summary = findings
    profile.cross_platform_matches = cross_matches
    profile.contradictions = contradictions
    profile.unresolved_questions = unresolved
    profile.evidence_refs = evidence_refs
    db.flush()
    return profile
