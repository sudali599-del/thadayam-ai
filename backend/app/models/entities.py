from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False)
    email: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="investigator", nullable=False)  # admin, investigator, reviewer, viewer
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_secret_enc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_ref: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    cybercrime_category: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft, pending_approval, active, paused, closed
    priority: Mapped[str] = mapped_column(String(16), default="high")
    suspect_profile_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    suspect_phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    suspect_username: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    website_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    background_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    previous_references: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    selected_accounts: Mapped[List[str]] = mapped_column(JSON, default=list)

    # Investigator-defined engagement scope & limits
    engagement_objective: Mapped[str] = mapped_column(Text, default="Gather payment, contact, and website identifiers through authorized engagement.")
    permitted_scope: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "max_turns_per_conversation": 10,
            "allow_autonomous_replies": False,
            "allow_outbound_init": False,
            "allowed_platforms": ["telegram", "instagram", "ecommerce", "test_harness"],
            "allowed_domains": ["127.0.0.1", "localhost"],
            "forbid_otp_password_solicitation": True,
            "forbid_account_expansion": True,
            "languages": ["en", "ta", "tanglish"],
        },
    )
    approval_status: Mapped[str] = mapped_column(String(32), default="pending")  # pending, approved, revoked
    approved_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    data_retention_days: Mapped[int] = mapped_column(Integer, default=180)
    created_by: Mapped[str] = mapped_column(String(128), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    conversations: Mapped[List["Conversation"]] = relationship(back_populates="case", cascade="all, delete-orphan")


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    platform: Mapped[str] = mapped_column(String(40), index=True, nullable=False)  # telegram, whatsapp, messenger, instagram, x, ecommerce, test_harness
    account_identifier: Mapped[str] = mapped_column(String(160), nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    # Honest status: Connected | Restricted | Pending Approval | Missing Credentials | Error | Simulated
    status: Mapped[str] = mapped_column(String(40), default="Missing Credentials", nullable=False)
    is_live: Mapped[bool] = mapped_column(Boolean, default=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    encrypted_credentials: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capabilities: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    outstanding_requirements: Mapped[List[str]] = mapped_column(JSON, default=list)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    platform_account_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("platform_accounts.id", ondelete="SET NULL"), nullable=True)
    platform: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    remote_account_id: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    remote_display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    external_conversation_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    # Pending Approval | Active | Paused | Takeover | Completed | Failed
    status: Mapped[str] = mapped_column(String(32), default="Pending Approval", nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending")
    approved_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    autonomous_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    max_turns: Mapped[int] = mapped_column(Integer, default=10)
    objective: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    language_detected: Mapped[str] = mapped_column(String(32), default="en")
    fraud_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    fraud_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped["Case"] = relationship(back_populates="conversations")
    messages: Mapped[List["Message"]] = relationship(back_populates="conversation", cascade="all, delete-orphan", order_by="Message.timestamp")


class Message(Base):
    """IMMUTABLE original communication record. Separate from AI summaries and annotations."""
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    external_msg_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)  # in | out
    sender_type: Mapped[str] = mapped_column(String(24), nullable=False)  # suspect | ai | investigator | system
    sender_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(24), default="en")
    attachments: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    delivery_status: Mapped[str] = mapped_column(String(32), default="recorded")  # recorded | sent | delivered | failed | pending
    error_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class EvidenceAnnotation(Base):
    """Separate annotation/correction layer so original messages remain immutable."""
    __tablename__ = "evidence_annotations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)  # message | indicator | correlation | profile
    target_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    annotation_type: Mapped[str] = mapped_column(String(32), nullable=False)  # summary | remark | correction | verification
    content: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str] = mapped_column(String(128), nullable=False)
    author_type: Mapped[str] = mapped_column(String(24), default="investigator")  # investigator | ai
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExtractedIndicator(Base):
    __tablename__ = "extracted_indicators"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    source_message_id: Mapped[str] = mapped_column(String(36), ForeignKey("messages.id", ondelete="CASCADE"), index=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)
    # name | alias | phone | email | upi | bank_account | crypto_wallet | social_handle | telegram_id | whatsapp_id | url | domain | location | organisation | product_scheme | other
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(500), index=True, nullable=False)
    # seen (directly observed) | stated (unverified claim) | inferred (AI-generated inference)
    classification: Mapped[str] = mapped_column(String(24), default="seen", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.9)
    extraction_method: Mapped[str] = mapped_column(String(40), default="rule_ner")
    explanation: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(24), default="pending")  # pending | accepted | rejected | corrected
    corrected_value: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    verified_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CorrelationMatch(Base):
    __tablename__ = "correlation_matches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    target_case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    source_conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    target_conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    source_indicator_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("extracted_indicators.id", ondelete="SET NULL"), nullable=True)
    target_indicator_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("extracted_indicators.id", ondelete="SET NULL"), nullable=True)
    shared_category: Mapped[str] = mapped_column(String(40), nullable=False)
    shared_value: Mapped[str] = mapped_column(String(500), nullable=False)
    # exact_identifier | domain_overlap | username_similarity | narrative_similarity | contradiction
    match_type: Mapped[str] = mapped_column(String(40), nullable=False)
    strength: Mapped[str] = mapped_column(String(16), default="high")  # high | medium | low
    confidence: Mapped[float] = mapped_column(Float, default=0.95)
    explanation: Mapped[str] = mapped_column(Text, default="")
    # Investigative lead disclaimer always preserved
    is_lead_only: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(24), default="pending")  # pending | accepted | rejected
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewer_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AIActionLog(Base):
    """Stores 'Why this question?' explanations and multi-agent decision traces."""
    __tablename__ = "ai_action_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)  # follow_up_question | extraction | correlation | classification | pause_escalation | safety_block | profiling | verification
    prompt_message_ids: Mapped[List[str]] = mapped_column(JSON, default=list)
    proposed_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    gap_identified: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contradiction_detected: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(24), default="en")
    safety_checks: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    safety_passed: Mapped[bool] = mapped_column(Boolean, default=True)
    executed: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    llm_backend: Mapped[str] = mapped_column(String(40), default="rule_agent")
    investigator_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScamAnalysis(Base):
    __tablename__ = "scam_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    behavioural_patterns: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    supporting_message_ids: Mapped[List[str]] = mapped_column(JSON, default=list)
    explanation: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(24), default="pending")
    verified_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AccountProfile(Base):
    __tablename__ = "account_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), unique=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)
    account_identifier: Mapped[str] = mapped_column(String(160), nullable=False)
    disclosed_names: Mapped[List[str]] = mapped_column(JSON, default=list)
    contact_identifiers: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    financial_identifiers: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    websites: Mapped[List[str]] = mapped_column(JSON, default=list)
    claimed_locations: Mapped[List[str]] = mapped_column(JSON, default=list)
    fraud_type: Mapped[str] = mapped_column(String(100), default="Unclassified")
    findings_summary: Mapped[str] = mapped_column(Text, default="")
    cross_platform_matches: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    contradictions: Mapped[List[str]] = mapped_column(JSON, default=list)
    unresolved_questions: Mapped[List[str]] = mapped_column(JSON, default=list)
    evidence_refs: Mapped[List[str]] = mapped_column(JSON, default=list)
    verification_status: Mapped[str] = mapped_column(String(24), default="pending")
    investigator_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="info")  # critical | high | medium | info
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False)  # indicator_found | cross_platform_match | contradiction | pending_approval | integration_error | security
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_ref: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class AuditLog(Base):
    """Tamper-evident hash-chained audit trail of all AI and investigator actions."""
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), default="system")
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    prev_hash: Mapped[str] = mapped_column(String(64), default="0" * 64)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class EvidenceExport(Base):
    __tablename__ = "evidence_exports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    export_type: Mapped[str] = mapped_column(String(24), nullable=False)  # pdf | csv | xlsx | json_bundle
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    exported_by: Mapped[str] = mapped_column(String(128), nullable=False)
    exported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WebsiteInteraction(Base):
    __tablename__ = "website_interactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=True)
    conversation_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=True)
    url: Mapped[str] = mapped_column(String(600), nullable=False)
    site_label: Mapped[str] = mapped_column(String(120), default="Authorized Test Site")
    page_type: Mapped[str] = mapped_column(String(48), default="unknown")  # product | seller | contact | home | protected
    page_title: Mapped[str] = mapped_column(String(255), default="")
    detected_elements: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    action_taken: Mapped[str] = mapped_column(String(120), nullable=False)
    message_sent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reply_received: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="ok")  # ok | blocked | captcha_detected | auth_required | error
    blocked_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    screenshot_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_name: Mapped[str] = mapped_column(String(160), nullable=False)
    dataset_size: Mapped[int] = mapped_column(Integer, default=0)
    extraction_precision: Mapped[float] = mapped_column(Float, default=0.0)
    extraction_recall: Mapped[float] = mapped_column(Float, default=0.0)
    extraction_f1: Mapped[float] = mapped_column(Float, default=0.0)
    scam_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    false_positive_rate: Mapped[float] = mapped_column(Float, default=0.0)
    false_negative_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    correlation_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_verification_rate: Mapped[float] = mapped_column(Float, default=0.0)
    multilingual_metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    connector_reliability: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    sample_results: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    created_by: Mapped[str] = mapped_column(String(128), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
