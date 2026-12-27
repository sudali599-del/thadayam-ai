from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, List, TypedDict

from sqlalchemy.orm import Session

from app.agents.conversation_agent import generate_adaptive_followup_sync
from app.agents.correlation_agent import run_correlation_for_case
from app.agents.extraction_agent import extract_indicators_from_text
from app.agents.multilingual import detect_language
from app.agents.profiling_agent import refresh_account_profile
from app.agents.scam_behaviour_agent import analyze_scam_and_behaviour
from app.agents.verification_agent import verify_case_evidence
from app.models.entities import (
    AIActionLog,
    Conversation,
    CorrelationMatch,
    ExtractedIndicator,
    Message,
    ScamAnalysis,
)
from app.services.events import create_alert, record_audit

# Try real LangGraph StateGraph; seamlessly provide matching runner if optional pkg missing during unit test
try:
    from langgraph.graph import END, StateGraph
    LANGGRAPH_AVAILABLE = True
except Exception:
    LANGGRAPH_AVAILABLE = False


class PipelineState(TypedDict, total=False):
    db: Any
    case_id: str
    conversation_id: str
    trigger_message_id: str
    use_llm: bool
    extracted_count: int
    new_indicator_ids: List[str]
    new_correlation_ids: List[str]
    scam_category: str
    scam_confidence: float
    followup: Dict[str, Any]
    evidence_check: Dict[str, Any]
    agent_trace: List[Dict[str, Any]]


def _node_extract(state: PipelineState) -> PipelineState:
    t0 = time.perf_counter()
    db: Session = state["db"]
    conv = db.query(Conversation).filter(Conversation.id == state["conversation_id"]).first()
    msg = db.query(Message).filter(Message.id == state["trigger_message_id"]).first()
    if not conv or not msg:
        return state

    # Detect language on incoming message & update conversation primary language
    lang = detect_language(msg.content)
    msg.language = lang
    conv.language_detected = lang

    raw_items = extract_indicators_from_text(msg.content, msg.attachments)
    existing = {
        (i.category, i.normalized_value)
        for i in db.query(ExtractedIndicator).filter(ExtractedIndicator.source_message_id == msg.id).all()
    }
    new_ids: List[str] = []
    for item in raw_items:
        key = (item["category"], item["normalized_value"])
        if key in existing:
            continue
        ind = ExtractedIndicator(
            case_id=conv.case_id,
            conversation_id=conv.id,
            source_message_id=msg.id,
            platform=conv.platform,
            category=item["category"],
            value=item["value"],
            normalized_value=item["normalized_value"],
            classification=item["classification"],
            confidence=item["confidence"],
            extraction_method=item["extraction_method"],
            explanation=item["explanation"],
        )
        db.add(ind)
        db.flush()
        new_ids.append(ind.id)
        if item["category"] in {"upi", "phone", "bank_account", "crypto_wallet", "url", "email"}:
            create_alert(
                db,
                title=f"New {item['category'].upper()} captured ({item['classification']})",
                description=f"{item['value']} observed on {conv.platform.title()} ({conv.remote_account_id}).",
                alert_type="indicator_found",
                severity="high" if item["category"] in {"upi", "bank_account", "crypto_wallet"} else "medium",
                case_id=conv.case_id,
                source_ref=msg.id,
            )

    dt = round((time.perf_counter() - t0) * 1000, 1)
    db.add(AIActionLog(
        case_id=conv.case_id,
        conversation_id=conv.id,
        agent_name="Information Extraction Agent",
        action_type="extraction",
        prompt_message_ids=[msg.id],
        reasoning=f"Extracted {len(new_ids)} new indicator(s) from message {msg.id[:8]} (detected language: {lang}).",
        language=lang,
        executed=True,
        latency_ms=dt,
    ))
    trace = list(state.get("agent_trace", []))
    trace.append({"agent": "Information Extraction Agent", "new_indicators": len(new_ids), "language": lang, "latency_ms": dt})
    return {**state, "extracted_count": len(new_ids), "new_indicator_ids": new_ids, "agent_trace": trace}


def _node_scam_behaviour(state: PipelineState) -> PipelineState:
    t0 = time.perf_counter()
    db: Session = state["db"]
    conv = db.query(Conversation).filter(Conversation.id == state["conversation_id"]).first()
    if not conv:
        return state
    msgs = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.timestamp.asc()).all()
    msg_dicts = [{"id": m.id, "direction": m.direction, "sender_type": m.sender_type, "content": m.content} for m in msgs]
    res = analyze_scam_and_behaviour(msg_dicts)

    scam = db.query(ScamAnalysis).filter(ScamAnalysis.conversation_id == conv.id).first()
    if not scam:
        scam = ScamAnalysis(case_id=conv.case_id, conversation_id=conv.id, category=res["category"])
        db.add(scam)
    scam.category = res["category"]
    scam.confidence = res["confidence"]
    scam.behavioural_patterns = res["behavioural_patterns"]
    scam.supporting_message_ids = res["supporting_message_ids"]
    scam.explanation = res["explanation"]
    conv.fraud_category = res["category"]
    conv.fraud_confidence = res["confidence"]
    db.flush()

    dt = round((time.perf_counter() - t0) * 1000, 1)
    trace = list(state.get("agent_trace", []))
    trace.append({"agent": "Scam & Behaviour Agent", "category": res["category"], "confidence": res["confidence"], "patterns": len(res["behavioural_patterns"]), "latency_ms": dt})
    return {**state, "scam_category": res["category"], "scam_confidence": res["confidence"], "agent_trace": trace}


def _node_correlate(state: PipelineState) -> PipelineState:
    t0 = time.perf_counter()
    db: Session = state["db"]
    new_matches = run_correlation_for_case(db, state["case_id"])
    for m in new_matches:
        sev = "critical" if m.match_type == "contradiction" or m.strength == "high" else "medium"
        atype = "contradiction" if m.match_type == "contradiction" else "cross_platform_match"
        create_alert(
            db,
            title=f"{'Contradiction' if atype == 'contradiction' else 'Cross-Platform Lead'}: {m.shared_value[:60]}",
            description=m.explanation,
            alert_type=atype,
            severity=sev,
            case_id=state["case_id"],
            source_ref=m.id,
        )
    dt = round((time.perf_counter() - t0) * 1000, 1)
    trace = list(state.get("agent_trace", []))
    trace.append({"agent": "Intelligence Correlation Agent", "new_matches": len(new_matches), "latency_ms": dt})
    return {**state, "new_correlation_ids": [m.id for m in new_matches], "agent_trace": trace}


def _node_conversation(state: PipelineState) -> PipelineState:
    db: Session = state["db"]
    conv = db.query(Conversation).filter(Conversation.id == state["conversation_id"]).first()
    if not conv:
        return state
    msgs = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.timestamp.asc()).all()
    inds = db.query(ExtractedIndicator).filter(ExtractedIndicator.conversation_id == conv.id).all()
    contras = (
        db.query(CorrelationMatch)
        .filter(CorrelationMatch.source_conversation_id == conv.id, CorrelationMatch.match_type == "contradiction")
        .all()
    )

    msg_dicts = [{"id": m.id, "direction": m.direction, "sender_type": m.sender_type, "content": m.content} for m in msgs]
    ind_dicts = [{"category": i.category, "value": i.value} for i in inds]
    contra_dicts = [{"shared_category": c.shared_category, "shared_value": c.shared_value} for c in contras]

    followup = generate_adaptive_followup_sync(
        messages=msg_dicts,
        indicators=ind_dicts,
        contradictions=contra_dicts,
        fraud_category=conv.fraud_category or "Unclassified",
        platform=conv.platform,
        objective=conv.objective or "Gather verifiable investigative leads.",
        turn_count=conv.turn_count,
        max_turns=conv.max_turns,
        conversation_status=conv.status,
        use_llm=state.get("use_llm", True),
    )

    action_log = AIActionLog(
        case_id=conv.case_id,
        conversation_id=conv.id,
        agent_name="Conversation Management Agent",
        action_type="follow_up_question",
        prompt_message_ids=followup["prompt_message_ids"],
        proposed_text=followup["proposed_text"],
        reasoning=followup["reasoning"],
        gap_identified=followup["gap_identified"],
        contradiction_detected=followup["contradiction_detected"],
        language=followup["language"],
        safety_checks=followup["safety"]["checks"],
        safety_passed=followup["safety"]["passed"],
        executed=False,
        latency_ms=followup["latency_ms"],
        llm_backend=followup["llm_backend"],
    )
    db.add(action_log)
    db.flush()
    followup["action_log_id"] = action_log.id

    if followup.get("escalate_recommended"):
        create_alert(
            db,
            title=f"Investigator review needed on {conv.platform.title()} chat",
            description=f"Conversation with {conv.remote_account_id} flagged for review ({followup['gap_identified']}).",
            alert_type="pending_approval",
            severity="high",
            case_id=conv.case_id,
            source_ref=conv.id,
        )

    trace = list(state.get("agent_trace", []))
    trace.append({"agent": "Conversation Management Agent", "gap": followup["gap_identified"], "safety_passed": followup["safety"]["passed"], "latency_ms": followup["latency_ms"]})
    return {**state, "followup": followup, "agent_trace": trace}


def _node_profile_and_verify(state: PipelineState) -> PipelineState:
    t0 = time.perf_counter()
    db: Session = state["db"]
    conv = db.query(Conversation).filter(Conversation.id == state["conversation_id"]).first()
    if conv:
        refresh_account_profile(db, conv)
    check = verify_case_evidence(db, state["case_id"])
    dt = round((time.perf_counter() - t0) * 1000, 1)
    trace = list(state.get("agent_trace", []))
    trace.append({"agent": "Profiling & Evidence Verification Agents", "integrity_valid": check["integrity_valid"], "latency_ms": dt})
    return {**state, "evidence_check": check, "agent_trace": trace}


def _build_graph():
    if not LANGGRAPH_AVAILABLE:
        return None
    wf = StateGraph(PipelineState)
    wf.add_node("extract", _node_extract)
    wf.add_node("scam_behaviour", _node_scam_behaviour)
    wf.add_node("correlate", _node_correlate)
    wf.add_node("conversation", _node_conversation)
    wf.add_node("profile_verify", _node_profile_and_verify)
    wf.set_entry_point("extract")
    wf.add_edge("extract", "scam_behaviour")
    wf.add_edge("scam_behaviour", "correlate")
    wf.add_edge("correlate", "conversation")
    wf.add_edge("conversation", "profile_verify")
    wf.add_edge("profile_verify", END)
    return wf.compile()


_COMPILED_GRAPH = _build_graph()


def run_multi_agent_pipeline(
    db: Session,
    case_id: str,
    conversation_id: str,
    trigger_message_id: str,
    use_llm: bool = True,
) -> Dict[str, Any]:
    """Execute the full coordinated Multi-Agent pipeline orchestrated via LangGraph."""
    initial: PipelineState = {
        "db": db,
        "case_id": case_id,
        "conversation_id": conversation_id,
        "trigger_message_id": trigger_message_id,
        "use_llm": use_llm,
        "agent_trace": [],
    }
    if _COMPILED_GRAPH is not None:
        result = _COMPILED_GRAPH.invoke(initial)
        orchestrator = "langgraph"
    else:
        s = _node_extract(initial)
        s = _node_scam_behaviour(s)
        s = _node_correlate(s)
        s = _node_conversation(s)
        result = _node_profile_and_verify(s)
        orchestrator = "sequential_fallback"

    record_audit(
        db,
        actor="multi_agent_orchestrator",
        actor_role="system",
        action="pipeline_executed",
        resource_type="conversation",
        resource_id=conversation_id,
        details={
            "orchestrator": orchestrator,
            "new_indicators": result.get("extracted_count", 0),
            "new_correlations": len(result.get("new_correlation_ids", [])),
            "scam_category": result.get("scam_category"),
        },
    )
    db.flush()
    return {
        "orchestrator": orchestrator,
        "extracted_count": result.get("extracted_count", 0),
        "new_indicator_ids": result.get("new_indicator_ids", []),
        "new_correlation_ids": result.get("new_correlation_ids", []),
        "scam_category": result.get("scam_category"),
        "scam_confidence": result.get("scam_confidence"),
        "followup": result.get("followup", {}),
        "evidence_check": result.get("evidence_check", {}),
        "agent_trace": result.get("agent_trace", []),
    }
