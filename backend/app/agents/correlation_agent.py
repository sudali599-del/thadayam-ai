from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any, Dict, List, Set, Tuple

from sqlalchemy.orm import Session

from app.agents.multilingual import cross_lingual_similarity
from app.models.entities import Conversation, CorrelationMatch, ExtractedIndicator, Message

EXACT_MATCH_CATEGORIES = {
    "upi", "phone", "email", "bank_account", "crypto_wallet", "url", "domain", "telegram_id", "whatsapp_id",
}


def run_correlation_for_case(db: Session, case_id: str) -> List[CorrelationMatch]:
    """
    Compare extracted indicators and conversation narratives across ALL conversations & cases.
    Distinguishes exact identifier matches from weaker similarities and flags contradictions.
    ALWAYS marks matches as investigative leads (is_lead_only=True), NOT proof of identity.
    """
    all_indicators: List[ExtractedIndicator] = db.query(ExtractedIndicator).all()
    case_indicators = [i for i in all_indicators if i.case_id == case_id]
    all_conversations: Dict[str, Conversation] = {c.id: c for c in db.query(Conversation).all()}

    existing_keys: Set[Tuple[str, str, str, str]] = set()
    for m in db.query(CorrelationMatch).all():
        a, b = sorted([m.source_conversation_id, m.target_conversation_id])
        existing_keys.add((a, b, m.shared_category, m.shared_value.lower()))

    created: List[CorrelationMatch] = []

    def add_match(
        src_conv: Conversation,
        tgt_conv: Conversation,
        src_ind: ExtractedIndicator | None,
        tgt_ind: ExtractedIndicator | None,
        category: str,
        value: str,
        match_type: str,
        strength: str,
        confidence: float,
        explanation: str,
    ) -> None:
        a, b = sorted([src_conv.id, tgt_conv.id])
        key = (a, b, category, value.lower())
        if key in existing_keys:
            return
        existing_keys.add(key)
        match = CorrelationMatch(
            source_case_id=src_conv.case_id,
            target_case_id=tgt_conv.case_id,
            source_conversation_id=src_conv.id,
            target_conversation_id=tgt_conv.id,
            source_indicator_id=src_ind.id if src_ind else None,
            target_indicator_id=tgt_ind.id if tgt_ind else None,
            shared_category=category,
            shared_value=value,
            match_type=match_type,
            strength=strength,
            confidence=round(confidence, 2),
            explanation=explanation + " Note: Lead for investigator verification only — does not prove both accounts belong to one person.",
            is_lead_only=True,
            status="pending",
        )
        db.add(match)
        db.flush()
        created.append(match)

    # 1. Exact identifier matches across different conversations (same or cross-case)
    for si in case_indicators:
        if si.category not in EXACT_MATCH_CATEGORIES:
            continue
        src_conv = all_conversations.get(si.conversation_id)
        if not src_conv:
            continue
        for ti in all_indicators:
            if ti.conversation_id == si.conversation_id:
                continue
            if ti.category != si.category:
                continue
            if si.normalized_value == ti.normalized_value:
                tgt_conv = all_conversations.get(ti.conversation_id)
                if not tgt_conv:
                    continue
                cross_case_tag = " [CROSS-CASE]" if src_conv.case_id != tgt_conv.case_id else ""
                mtype = "domain_overlap" if si.category == "domain" else "exact_identifier"
                strength = "medium" if si.category == "domain" else "high"
                conf = 0.85 if si.category == "domain" else 0.96
                add_match(
                    src_conv,
                    tgt_conv,
                    si,
                    ti,
                    si.category,
                    si.value,
                    mtype,
                    strength,
                    conf,
                    f"Exact {si.category.upper()} match '{si.value}'{cross_case_tag} observed on both {src_conv.platform.title()} ({src_conv.remote_account_id}) and {tgt_conv.platform.title()} ({tgt_conv.remote_account_id}).",
                )

    # 2. Username / handle similarity (weaker similarity)
    conv_list = list(all_conversations.values())
    case_convs = [c for c in conv_list if c.case_id == case_id]
    for sc in case_convs:
        for tc in conv_list:
            if sc.id == tc.id:
                continue
            h1 = sc.remote_account_id.lstrip("@").lower()
            h2 = tc.remote_account_id.lstrip("@").lower()
            if len(h1) >= 4 and len(h2) >= 4:
                sim = SequenceMatcher(None, h1, h2).ratio()
                if 0.68 <= sim < 1.0:
                    add_match(
                        sc,
                        tc,
                        None,
                        None,
                        "username",
                        f"{sc.remote_account_id} ~ {tc.remote_account_id}",
                        "username_similarity",
                        "low",
                        round(sim, 2),
                        f"Similar account handle pattern ({int(sim * 100)}% lexical similarity) across {sc.platform.title()} and {tc.platform.title()}.",
                    )

    # 3. Cross-lingual narrative similarity across conversations
    msgs_by_conv: Dict[str, str] = {}
    for conv in conv_list:
        in_msgs = (
            db.query(Message)
            .filter(Message.conversation_id == conv.id, Message.direction == "in")
            .all()
        )
        msgs_by_conv[conv.id] = " ".join(m.content for m in in_msgs)

    for sc in case_convs:
        text_a = msgs_by_conv.get(sc.id, "")
        if len(text_a) < 25:
            continue
        for tc in conv_list:
            if sc.id == tc.id:
                continue
            text_b = msgs_by_conv.get(tc.id, "")
            if len(text_b) < 25:
                continue
            sim = cross_lingual_similarity(text_a, text_b)
            if sim >= 0.28:
                add_match(
                    sc,
                    tc,
                    None,
                    None,
                    "narrative",
                    f"{int(sim * 100)}% concept overlap",
                    "narrative_similarity",
                    "medium" if sim >= 0.45 else "low",
                    min(0.82, 0.45 + sim * 0.6),
                    f"Cross-lingual fraud narrative similarity ({int(sim * 100)}%) detected between {sc.platform.title()} ({sc.language_detected}) and {tc.platform.title()} ({tc.language_detected}).",
                )

    # 4. Contradiction detection within the SAME conversation (location / org / name shifts)
    for sc in case_convs:
        conv_inds = [i for i in case_indicators if i.conversation_id == sc.id]
        for check_cat, label in [("location", "claimed location"), ("organisation", "claimed organization"), ("name", "claimed name")]:
            vals = {}
            for ind in conv_inds:
                if ind.category == check_cat:
                    vals[ind.normalized_value] = ind
            if len(vals) >= 2:
                items = list(vals.values())
                pair_str = " vs ".join(i.value for i in items[:3])
                add_match(
                    sc,
                    sc,
                    items[0],
                    items[1],
                    check_cat,
                    pair_str,
                    "contradiction",
                    "high",
                    0.88,
                    f"Conflicting {label} disclosed within {sc.platform.title()} account {sc.remote_account_id}: {pair_str}. Recommend follow-up verification.",
                )

    return created
