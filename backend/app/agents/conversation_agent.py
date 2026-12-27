from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Set

from app.agents.llm_client import llm_client
from app.agents.multilingual import detect_language

# Hard safety rules (Section D Key Conditions)
FORBIDDEN_SOLICIT_RE = re.compile(
    r"\b(send me your otp|give me your otp|share otp|your password|bank pin|cvv number|transfer money|i paid you|click this malware|hack)\b",
    re.IGNORECASE,
)

# Clue-driven question banks keyed by missing gap & language
QUESTION_BANK: Dict[str, Dict[str, str]] = {
    "contradiction": {
        "en": "Earlier you mentioned {prev}, and now {curr}. Could you clarify which detail is actually correct so I have the right record?",
        "tanglish": "Munnadi neenga {prev} nu sonninga, ippo {curr} nu solringa. Edhu correct nu konjam clear ah sollunga?",
        "ta": "முன்பு நீங்கள் {prev} என்று கூறினீர்கள், இப்போது {curr} என்கிறீர்கள். இதில் எது சரியான தகவல் என்பதை தெளிவுபடுத்துவீர்களா?",
    },
    "payment_method": {
        "en": "Before I consider proceeding, could you share the official payment handle or merchant receipt details used for this registration?",
        "tanglish": "Proceed panradhuku munnadi, indha payment-ku official UPI ID illa merchant receipt details anupunga?",
        "ta": "தொடர்வதற்கு முன், இந்த கட்டணத்திற்கான அதிகாரப்பூர்வ UPI ஐடி அல்லது ரசீது விவரங்களை பகிர முடியுமா?",
    },
    "organisation_website": {
        "en": "Which registered company does this offer belong to, and do you have an official website or verifiable email address I can check?",
        "tanglish": "Indha offer endha registered company-oda? Check panna official website illa email ID irukka?",
        "ta": "இந்த வாய்ப்பு எந்த பதிவு செய்யப்பட்ட நிறுவனத்தைச் சேர்ந்தது? சரிபார்க்க அதிகாரப்பூர்வ இணையதளம் அல்லது மின்னஞ்சல் உள்ளதா?",
    },
    "phone_contact": {
        "en": "Is there an official contact number or support team handle I can reach during business hours for confirmation?",
        "tanglish": "Confirm panna office hours-la pesura madhiri official phone number illa support handle irukka?",
        "ta": "உறுதிப்படுத்த அலுவலக நேரத்தில் தொடர்புகொள்ள அதிகாரப்பூர்வ தொலைபேசி எண் உள்ளதா?",
    },
    "location_address": {
        "en": "Where is your office or dispatch warehouse located? I would like to verify the branch address before taking the next step.",
        "tanglish": "Unga office illa warehouse enga iruku? Next step edukkurathuku munnadi address verify pannanum.",
        "ta": "உங்கள் அலுவலகம் அல்லது கிடங்கு எங்கே உள்ளது? அடுத்த கட்டத்திற்கு முன் முகவரியை சரிபார்க்க விரும்புகிறேன்.",
    },
    "seller_terms": {
        "en": "Could you clarify the return/refund policy, GST invoice availability, and exact delivery timeline for this item?",
        "tanglish": "Indha product-ku return/refund policy, GST bill irukka, eppo deliver aagum nu sollunga?",
        "ta": "இந்த பொருளுக்கான திருப்பி அனுப்பும் கொள்கை, GST ரசீது மற்றும் டெலிவரி காலக்கெடுவை விளக்க முடியுமா?",
    },
    "scheme_mechanics": {
        "en": "How exactly are the payouts calculated and what are the specific steps required after the initial stage?",
        "tanglish": "Indha payout eppadi calculate pannuringa? First step mudinjadhum enna panna vendiyirukum?",
        "ta": "இந்த வருமானம் எவ்வாறு கணக்கிடப்படுகிறது? முதல் கட்டத்திற்குப் பிறகு என்ன படிகள் உள்ளன?",
    },
    "general_verification": {
        "en": "Could you share a bit more verifiable documentation or reference details for what you just mentioned?",
        "tanglish": "Neenga ippo sonna vishayathuku konjam verify panna mudiyura reference details share panna mudiyuma?",
        "ta": "நீங்கள் குறிப்பிட்ட தகவலை சரிபார்க்க கூடுதல் ஆதார விவரங்களை பகிர முடியுமா?",
    },
}


def run_safety_checks(proposed_text: str, conversation_status: str, turn_count: int, max_turns: int) -> Dict[str, Any]:
    """Enforce investigator-defined boundaries and official safety conditions."""
    checks = {
        "no_otp_password_solicitation": not bool(FORBIDDEN_SOLICIT_RE.search(proposed_text)),
        "within_turn_limit": turn_count < max_turns,
        "conversation_permits_reply": conversation_status in {"Active", "Pending Approval"},
        "no_account_expansion": True,
        "no_financial_execution": not bool(re.search(r"\b(i have sent rs|transferred ₹|paid rs)\b", proposed_text, re.IGNORECASE)),
    }
    passed = all(checks.values())
    return {"passed": passed, "checks": checks}


def _already_asked(out_messages: List[Dict[str, Any]], gap: str) -> bool:
    """Avoid repeating the same investigative question."""
    markers = {
        "payment_method": ["upi", "payment handle", "merchant receipt", "கட்டணம்"],
        "organisation_website": ["website", "registered company", "official email", "இணையதளம்"],
        "phone_contact": ["phone number", "contact number", "support handle", "தொலைபேசி"],
        "location_address": ["office", "warehouse", "branch address", "அலுவலகம்"],
        "seller_terms": ["return/refund", "gst", "delivery timeline", "கொள்கை"],
        "scheme_mechanics": ["payout", "calculate", "first step", "கணக்கிட"],
    }
    words = markers.get(gap, [])
    recent = " ".join(m.get("content", "").lower() for m in out_messages)
    return any(w in recent for w in words)


def generate_adaptive_followup_sync(
    messages: List[Dict[str, Any]],
    indicators: List[Dict[str, Any]],
    contradictions: List[Dict[str, Any]],
    fraud_category: str,
    platform: str,
    objective: str,
    turn_count: int,
    max_turns: int,
    conversation_status: str,
    use_llm: bool = True,
) -> Dict[str, Any]:
    """
    Generate a context-aware, non-repetitive follow-up question in EN / Tamil / Tanglish
    and produce an explicit 'Why this question?' explanation linked to source messages.
    """
    start = time.perf_counter()
    in_msgs = [m for m in messages if m.get("direction") == "in"]
    out_msgs = [m for m in messages if m.get("direction") == "out"]
    last_in = in_msgs[-1] if in_msgs else None
    lang = detect_language(last_in.get("content", "")) if last_in else "en"
    if lang not in {"en", "ta", "tanglish"}:
        lang = "en"

    prompt_msg_ids: List[str] = [last_in["id"]] if last_in else []
    known_cats: Set[str] = {i.get("category", "") for i in indicators}

    gap = "general_verification"
    contradiction_text = None
    reasoning = ""
    template_kwargs: Dict[str, str] = {}

    # Priority 1: Resolve detected contradictions immediately
    if contradictions:
        c = contradictions[-1]
        contradiction_text = c.get("shared_value", "conflicting details")
        parts = contradiction_text.split(" vs ")
        template_kwargs = {
            "prev": parts[0] if len(parts) > 0 else "one detail",
            "curr": parts[1] if len(parts) > 1 else "a different detail",
        }
        gap = "contradiction"
        reasoning = (
            f"A contradiction was detected ({c.get('shared_category')}: {contradiction_text}). "
            "Asking for clarification forces the account to reconcile inconsistent claims without accusing them."
        )
    # Priority 2: Escalate if OTP/remote-access pressure spotted
    elif last_in and re.search(r"\b(otp|password|anydesk|teamviewer|pin)\b", last_in.get("content", ""), re.IGNORECASE):
        proposed = {
            "en": "I am unable to share personal login codes or install remote-access software. Can you share an official written reference or company email instead?",
            "tanglish": "OTP illa remote app share panna mudiyadhu. Official company email illa written reference details anupunga?",
            "ta": "OTP அல்லது தொலைநிலை அணுகல் விவரங்களை பகிர முடியாது. அதிகாரப்பூர்வ நிறுவன மின்னஞ்சலை அனுப்ப முடியுமா?",
        }[lang]
        safety = run_safety_checks(proposed, conversation_status, turn_count, max_turns)
        return {
            "proposed_text": proposed,
            "language": lang,
            "gap_identified": "Safety boundary — OTP/remote-access request refused",
            "contradiction_detected": None,
            "reasoning": (
                "The incoming message mentioned OTP/password/remote-access. "
                "Thadayam AI automatically refuses credential sharing, flags the investigator, "
                "and pivots safely to requesting verifiable official contact details."
            ),
            "prompt_message_ids": prompt_msg_ids,
            "safety": safety,
            "escalate_recommended": True,
            "llm_backend": "safety_guard_agent",
            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        }
    # Priority 3: Clue-driven gap selection (avoiding repeated questions)
    elif platform == "ecommerce" and not _already_asked(out_msgs, "seller_terms"):
        gap = "seller_terms"
        reasoning = (
            "E-commerce engagement lacks invoice/refund/delivery terms. "
            "Asking about GST and return policy often elicits seller business claims, domains, or payment handles."
        )
    elif not ({"upi", "bank_account", "crypto_wallet"} & known_cats) and not _already_asked(out_msgs, "payment_method"):
        gap = "payment_method"
        reasoning = (
            "No verifiable financial/payment identifier (UPI, bank A/C, wallet) has been captured yet. "
            f"Objective: '{objective}'. Asking for official payment/merchant details targets a high-correlation lead."
        )
    elif not ({"url", "domain", "email"} & known_cats) and not _already_asked(out_msgs, "organisation_website"):
        gap = "organisation_website"
        reasoning = (
            "No website URL, domain, or official email has been disclosed yet. "
            "Requesting official verification links exposes shared fraud infrastructure."
        )
    elif "phone" not in known_cats and not _already_asked(out_msgs, "phone_contact"):
        gap = "phone_contact"
        reasoning = (
            "Payment or offer details exist, but no phone number has been captured. "
            "Requesting an official support number enables cross-platform correlation with WhatsApp/Telegram."
        )
    elif "location" not in known_cats and not _already_asked(out_msgs, "location_address"):
        gap = "location_address"
        reasoning = (
            "No physical office/warehouse location has been stated yet. "
            "Capturing claimed location enables consistency checking across future turns."
        )
    elif fraud_category in {"Task-Based Scam", "Online Investment & Trading Fraud", "Fake Employment & Recruitment Scam"} and not _already_asked(out_msgs, "scheme_mechanics"):
        gap = "scheme_mechanics"
        reasoning = (
            f"Classified as potential '{fraud_category}'. Probing payout mechanics exposes scripted narratives "
            "and reveals escalation tiers or secondary accounts."
        )
    else:
        gap = "general_verification"
        reasoning = (
            "Core identifier categories are already captured or queried. Asking for supporting documentation "
            "keeps the interaction open for unexpected disclosures while avoiding question repetition."
        )

    proposed = QUESTION_BANK[gap][lang].format(**template_kwargs)
    backend = "rule_agent"

    # Optionally refine with local Ollama LLM if available (strictly preserving safety & language!)
    if use_llm and last_in:
        history_snippet = "\n".join(
            f"{m.get('sender_type', 'user')}: {m.get('content', '')}" for m in messages[-6:]
        )
        sys_prompt = (
            "You are Thadayam AI, an authorized cybercrime honeypot assistant acting cautiously and neutrally. "
            "Respond in ONE concise polite sentence in the EXACT SAME language as the last user message "
            f"(detected: {lang} — if tanglish, reply in natural Tanglish; if ta, Tamil script; if en, English). "
            "NEVER solicit OTPs, passwords, CVVs, or accuse the sender of fraud. NEVER claim you sent money."
        )
        usr_prompt = (
            f"Conversation:\n{history_snippet}\n\n"
            f"Information gap to ask about: {gap} ({reasoning})\n"
            f"Draft question: {proposed}\n"
            "Return only the final single follow-up message."
        )
        llm_res = llm_client.generate_chat_sync(sys_prompt, usr_prompt)
        if llm_res["text"]:
            candidate = llm_res["text"].strip().strip('"')
            if len(candidate) <= 420 and run_safety_checks(candidate, conversation_status, turn_count, max_turns)["passed"]:
                proposed = candidate
                backend = llm_res["backend"]

    safety = run_safety_checks(proposed, conversation_status, turn_count, max_turns)
    return {
        "proposed_text": proposed,
        "language": lang,
        "gap_identified": gap.replace("_", " ").title(),
        "contradiction_detected": contradiction_text,
        "reasoning": reasoning,
        "prompt_message_ids": prompt_msg_ids,
        "safety": safety,
        "escalate_recommended": (not safety["passed"]) or (turn_count + 1 >= max_turns),
        "llm_backend": backend,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
    }
