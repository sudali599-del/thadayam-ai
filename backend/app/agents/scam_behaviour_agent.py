from __future__ import annotations

import re
from typing import Any, Dict, List

from app.agents.multilingual import normalize_multilingual_text

SCAM_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "Fake Employment & Recruitment Scam": {
        "keywords": ["job", "recruitment", "salary", "hr", "hiring", "work from home", "wfh", "part-time", "part time", "interview", "offer letter", "onboarding", "vacancy", "placement"],
        "weight": 1.0,
    },
    "Task-Based Scam": {
        "keywords": ["task", "youtube", "subscribe", "review", "rating", "like", "telegram group", "commission", "prepaid", "vip plan", "daily income", "earning"],
        "weight": 1.05,
    },
    "Online Investment & Trading Fraud": {
        "keywords": ["investment", "trading", "crypto", "usdt", "forex", "double", "guaranteed return", "profit", "stock tip", "portfolio", "withdraw", "wallet", "capital"],
        "weight": 1.05,
    },
    "Fraudulent E-Commerce Activity": {
        "keywords": ["flash sale", "discount", "product", "order", "cod", "shipping", "courier", "seller", "price", "laptop", "iphone", "pre-order", "advance payment", "deal", "mart", "bazaar"],
        "weight": 1.0,
    },
    "Customer-Care Impersonation": {
        "keywords": ["customer care", "helpline", "support team", "kyc", "account blocked", "refund team", "bank official", "verify account", "anydesk", "teamviewer"],
        "weight": 1.1,
    },
    "Loan & Financial-Service Fraud": {
        "keywords": ["instant loan", "loan", "approval", "processing fee", "credit score", "emi", "sanction", "disburse", "collateral", "low interest"],
        "weight": 1.05,
    },
}

BEHAVIOURAL_PATTERNS = [
    (
        "Upfront Payment / Fee Request",
        "high",
        r"\b(pay|send|deposit|transfer|registration fee|processing fee|advance|refundable|upi|gpay|phonepe|paytm)\b",
        "Sender requests money, deposit, or fee transfer before delivering promised job, product, or return.",
    ),
    (
        "Urgency & Time Pressure",
        "medium",
        r"\b(urgent|immediately|right now|today only|last slot|limited|hurry|quickly|within \d+ min|expir)\b",
        "Uses artificial urgency to push victim into acting without verification.",
    ),
    (
        "Platform Switching Attempt",
        "medium",
        r"\b(telegram|whatsapp|t\.me|wa\.me|dm me|move to|text me on|private chat|signal)\b",
        "Attempts to move the interaction to another messaging app where platform monitoring is weaker.",
    ),
    (
        "Unrealistic Returns / Guarantees",
        "high",
        r"\b(guarantee|100%|daily \d+|double your|easy money|risk[- ]?free|earn \d{4,}|fixed profit)\b",
        "Promises unusually high or guaranteed financial returns inconsistent with legitimate offers.",
    ),
    (
        "Sensitive Credential / OTP Mention",
        "critical",
        r"\b(otp|password|pin|cvv|anydesk|teamviewer|screen share|remote access)\b",
        "References sensitive credentials or remote-access tools. Investigator alert triggered (AI will never comply or solicit OTPs).",
    ),
]


def analyze_scam_and_behaviour(messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Analyze incoming suspect messages across English, Tamil, and Tanglish to
    classify suspected fraud category and highlight supporting behavioural patterns.
    """
    suspect_msgs = [m for m in messages if m.get("direction") == "in" or m.get("sender_type") == "suspect"]
    if not suspect_msgs:
        return {
            "category": "Unclassified",
            "confidence": 0.0,
            "behavioural_patterns": [],
            "supporting_message_ids": [],
            "explanation": "Insufficient incoming messages to assess fraud category.",
        }

    norm_pairs = [(m, normalize_multilingual_text(m.get("content", ""))) for m in suspect_msgs]

    best_cat = "Unclassified"
    best_score = 0.0
    best_hits: List[str] = []
    supporting_ids: List[str] = []

    for cat, cfg in SCAM_CATEGORIES.items():
        score = 0.0
        cat_hits: List[str] = []
        cat_msg_ids: List[str] = []
        for msg, norm_text in norm_pairs:
            for kw in cfg["keywords"]:
                if kw in norm_text:
                    score += 1.0 * cfg["weight"]
                    if kw not in cat_hits:
                        cat_hits.append(kw)
                    if msg["id"] not in cat_msg_ids:
                        cat_msg_ids.append(msg["id"])
        if score > best_score:
            best_score = score
            best_cat = cat
            best_hits = cat_hits
            supporting_ids = cat_msg_ids

    detected_patterns: List[Dict[str, Any]] = []
    for name, severity, pattern, description in BEHAVIOURAL_PATTERNS:
        regex = re.compile(pattern, re.IGNORECASE)
        matched_ids: List[str] = []
        matched_terms: List[str] = []
        for msg, norm_text in norm_pairs:
            m = regex.search(norm_text)
            if m:
                matched_ids.append(msg["id"])
                term = m.group(0).lower()
                if term not in matched_terms:
                    matched_terms.append(term)
        if matched_ids:
            detected_patterns.append(
                {
                    "pattern": name,
                    "severity": severity,
                    "description": description,
                    "matched_terms": matched_terms,
                    "supporting_message_ids": matched_ids,
                }
            )
            for mid in matched_ids:
                if mid not in supporting_ids:
                    supporting_ids.append(mid)

    # Check if payment + job/task/ecommerce co-occur to compute realistic confidence
    pattern_bonus = min(0.28, len(detected_patterns) * 0.09)
    if best_score == 0:
        if detected_patterns:
            best_cat = "Other Online Financial Fraud"
            confidence = round(min(0.65, 0.30 + pattern_bonus), 2)
            explanation = (
                f"No specific fraud template matched strongly, but behavioural patterns were detected: "
                f"{', '.join(p['pattern'] for p in detected_patterns)}. Subject to investigator verification."
            )
        else:
            best_cat = "Legitimate / No Fraud Signal"
            confidence = 0.15
            explanation = "No strong fraud indicators or suspicious payment patterns detected in current messages."
    else:
        confidence = round(min(0.95, 0.42 + best_score * 0.11 + pattern_bonus), 2)
        explanation = (
            f"Suggested category '{best_cat}' based on keywords ({', '.join(best_hits[:6])}) "
            f"and {len(detected_patterns)} behavioural pattern(s). Treat as investigative hypothesis pending human verification."
        )

    return {
        "category": best_cat,
        "confidence": confidence,
        "behavioural_patterns": detected_patterns,
        "supporting_message_ids": supporting_ids,
        "explanation": explanation,
    }
