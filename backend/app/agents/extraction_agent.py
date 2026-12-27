from __future__ import annotations

import re
from typing import Any, Dict, List, Set, Tuple
from urllib.parse import urlparse

# Comprehensive regex patterns for cybercrime investigative indicators
UPI_RE = re.compile(
    r"\b([a-zA-Z0-9._-]{2,64}@(?:okaxis|okhdfcbank|okicici|oksbi|ybl|ibl|axl|paytm|upi|apl|sbi|icici|hdfc|hdfcbank|kotak|pnb|bob|boi|barodampay|fbl|indus|airtel|jio|freecharge|slice|jupiter|niyo|postbank))\b",
    re.IGNORECASE,
)
EMAIL_RE = re.compile(r"\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,10})\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?([6-9]\d{4}[\s-]?\d{5})(?!\d)|(\+\d{1,3}[\s-]?\d{6,12})")
URL_RE = re.compile(r"\b((?:https?://|www\.)[^\s,;<>\"')]+)", re.IGNORECASE)
DOMAIN_HINT_RE = re.compile(r"\b([a-z0-9](?:[a-z0-9-]{0,40}[a-z0-9])?\.(?:in|com|org|net|xyz|top|shop|store|site|online|co|info|biz|io))\b", re.IGNORECASE)
IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
BANK_ACC_RE = re.compile(r"(?:a/c|acct?|account(?:\s*no\.?|\s*number)?|acc)\s*[:#=-]?\s*(\d{9,18})\b", re.IGNORECASE)
BTC_RE = re.compile(r"\b((?:bc1|[13])[a-zA-HJ-NP-Z0-9]{25,39})\b")
ETH_RE = re.compile(r"\b(0x[a-fA-F0-9]{40})\b")
TRC20_RE = re.compile(r"\b(T[A-Za-z1-9]{33})\b")
TELEGRAM_LINK_RE = re.compile(r"(?:t\.me/|telegram\.me/)([A-Za-z0-9_]{4,32})", re.IGNORECASE)
WHATSAPP_LINK_RE = re.compile(r"(?:wa\.me/|chat\.whatsapp\.com/)([A-Za-z0-9_+]{6,32})", re.IGNORECASE)
HANDLE_RE = re.compile(r"(?<![a-zA-Z0-9._%+-])@([a-zA-Z][a-zA-Z0-9._]{3,30})\b")
NAME_CLAIM_RE = re.compile(
    r"(?:my name is|i am|i'm|this is|call me|en peru|naan|என் பெயர்)\s+([A-Z][a-z]{2,20}(?:\s+[A-Z][a-z]{2,20})?)",
    re.IGNORECASE,
)
LOCATION_CLAIM_RE = re.compile(
    r"\b(?:from|based in|located in|office in|branch at|city|in)\s+(Chennai|Coimbatore|Madurai|Trichy|Salem|Erode|Tirunelveli|Bengaluru|Bangalore|Hyderabad|Mumbai|Delhi|Noida|Pune|Kolkata|Kochi|Vellore|Tiruppur|Dubai|Singapore)\b",
    re.IGNORECASE,
)
TAMIL_LOCATIONS = {
    "சென்னை": "Chennai",
    "கோவை": "Coimbatore",
    "கோயம்புத்தூர்": "Coimbatore",
    "மதுரை": "Madurai",
    "திருச்சி": "Trichy",
    "சேலம்": "Salem",
    "பெங்களூர்": "Bengaluru",
    "மும்பை": "Mumbai",
    "டெல்லி": "Delhi",
}
ORG_CLAIM_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&]{2,24}(?:\s+[A-Z][A-Za-z0-9&]{2,24}){0,2}\s+(?:Pvt\.?\s*Ltd\.?|Private\s+Limited|LLP|Solutions|Technologies|Enterprises|Careers|Mart|Bazaar|Trading|Finance|Academy|Global|India))\b"
)
PRODUCT_SCHEME_RE = re.compile(
    r"\b((?:part[- ]time|work[- ]from[- ]home|wfh|daily|online)\s+(?:job|task|income|earning|typing|review)\w*|"
    r"(?:vip|gold|starter|premium)\s+(?:plan|package|task|tier)|"
    r"(?:flash\s+sale|discount|pre[- ]order|bulk\s+order)\s+[A-Za-z0-9\s]{3,28}|"
    r"instant\s+(?:loan|approval|cash|profit|return)\w*)",
    re.IGNORECASE,
)

UPI_HANDLES = {
    "okaxis", "okhdfcbank", "okicici", "oksbi", "ybl", "ibl", "axl", "paytm", "upi", "apl",
    "sbi", "icici", "hdfc", "hdfcbank", "kotak", "pnb", "bob", "boi", "barodampay", "fbl",
    "indus", "airtel", "jio", "freecharge", "slice", "jupiter", "niyo", "postbank",
}

COMMON_NON_NAMES = {
    "Here", "Available", "Online", "Urgent", "Calling", "Sending", "Working", "Looking",
    "Interest", "Interested", "Ready", "Sure", "Okay", "Sorry", "Happy", "Thanks", "Paying",
    "Not", "From", "This", "That", "Your", "Please", "Bro", "Sir", "Madam", "Team",
}


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 11 and digits.startswith("0"):
        return f"+91{digits[1:]}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    return f"+{digits}" if digits else raw.strip()


def extract_domain(url: str) -> str:
    u = url if url.startswith(("http://", "https://")) else f"http://{url}"
    try:
        host = urlparse(u).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        return host.split(":")[0]
    except Exception:
        return ""


def extract_indicators_from_text(text: str, attachments: List[Dict[str, Any]] | None = None) -> List[Dict[str, Any]]:
    """
    Extract investigative indicators from a message and any QR/attachment metadata.
    Each indicator is labeled as:
      - 'seen'     (directly observed digital identifier in the message/QR)
      - 'stated'   (unverified claim made by the sender, e.g., name, location, org)
      - 'inferred' (AI-generated inference, e.g., inferred scheme or derived domain)
    """
    combined = text or ""
    # Include decoded QR payload text from attachments if provided
    if attachments:
        for att in attachments:
            if att.get("qr_text"):
                combined += f"\n[QR_DECODED]: {att['qr_text']}"

    found: List[Dict[str, Any]] = []
    seen_keys: Set[Tuple[str, str]] = set()

    def add(
        category: str,
        value: str,
        normalized: str,
        classification: str,
        confidence: float,
        explanation: str,
        method: str = "rule_ner",
    ) -> None:
        v = value.strip().rstrip(".,;:)")
        n = normalized.strip().lower()
        if not v or not n:
            return
        key = (category, n)
        if key in seen_keys:
            return
        seen_keys.add(key)
        found.append(
            {
                "category": category,
                "value": v,
                "normalized_value": n,
                "classification": classification,
                "confidence": round(confidence, 2),
                "extraction_method": method,
                "explanation": explanation,
            }
        )

    # 1. UPI IDs (directly observed)
    upi_values: Set[str] = set()
    for m in UPI_RE.finditer(combined):
        val = m.group(1)
        upi_values.add(val.lower())
        add(
            "upi",
            val,
            val.lower(),
            "seen",
            0.97,
            f"Directly observed UPI VPA handle matching Indian PSP suffix '@{val.split('@')[1]}'.",
        )

    # 2. Email addresses (exclude UPI IDs)
    for m in EMAIL_RE.finditer(combined):
        val = m.group(1)
        domain_part = val.split("@")[1].lower()
        if val.lower() in upi_values or domain_part in UPI_HANDLES:
            continue
        add(
            "email",
            val,
            val.lower(),
            "seen",
            0.95,
            "Directly observed email address format in message content.",
        )

    # 3. Phone numbers
    for m in PHONE_RE.finditer(combined):
        raw = m.group(1) or m.group(2)
        if not raw:
            continue
        norm = normalize_phone(raw)
        if len(re.sub(r"\D", "", norm)) >= 10:
            add(
                "phone",
                raw.strip(),
                norm,
                "seen",
                0.94,
                f"Directly observed phone number normalized to E.164 format ({norm}).",
            )

    # 4. URLs & derived domains
    url_domains: Set[str] = set()
    for m in URL_RE.finditer(combined):
        url = m.group(1).rstrip(".,;:)")
        add("url", url, url.lower(), "seen", 0.96, "Directly observed hyperlink/URL shared in communication.")
        dom = extract_domain(url)
        if dom:
            url_domains.add(dom)
            add("domain", dom, dom, "inferred", 0.93, f"Domain name derived from observed URL '{url}'.", method="derived_parser")

    # Standalone domains not already captured in emails/URLs
    for m in DOMAIN_HINT_RE.finditer(combined):
        dom = m.group(1).lower()
        start = m.start()
        if start > 0 and combined[start - 1] == "@":
            continue
        if dom not in url_domains and not any(dom in u for u in url_domains):
            add("domain", dom, dom, "seen", 0.84, "Standalone web domain reference observed in message text.")

    # 5. Telegram / WhatsApp / Social handles
    for m in TELEGRAM_LINK_RE.finditer(combined):
        h = m.group(1)
        add("telegram_id", f"@{h}", f"@{h.lower()}", "seen", 0.95, "Telegram profile/channel handle parsed from t.me link.")
    for m in WHATSAPP_LINK_RE.finditer(combined):
        h = m.group(1)
        add("whatsapp_id", h, h.lower(), "seen", 0.95, "WhatsApp identifier/invite parsed from official WhatsApp link.")
    for m in HANDLE_RE.finditer(combined):
        h = m.group(1)
        full = f"@{h}"
        if h.lower() in UPI_HANDLES:
            continue
        # avoid email/UPI suffix false positives
        prev_char = combined[m.start() - 1] if m.start() > 0 else " "
        if prev_char.isalnum() or prev_char in "._-":
            continue
        add("social_handle", full, full.lower(), "seen", 0.86, "Social media or messaging @handle directly observed in text.")

    # 6. Bank account & IFSC
    for m in IFSC_RE.finditer(combined):
        val = m.group(1)
        add("bank_account", f"IFSC:{val}", f"ifsc:{val.lower()}", "seen", 0.92, "Voluntarily disclosed Indian bank IFSC code.")
    for m in BANK_ACC_RE.finditer(combined):
        val = m.group(1)
        add("bank_account", val, val, "seen", 0.91, "Voluntarily disclosed bank account number contextually linked to 'account/a/c'.")

    # 7. Crypto wallets
    for m in ETH_RE.finditer(combined):
        add("crypto_wallet", m.group(1), m.group(1).lower(), "seen", 0.96, "Ethereum/EVM wallet address format detected.")
    for m in TRC20_RE.finditer(combined):
        add("crypto_wallet", m.group(1), m.group(1), "seen", 0.93, "TRON/TRC-20 wallet address format detected (frequently used in USDT scams).")
    for m in BTC_RE.finditer(combined):
        cand = m.group(1)
        if not cand.startswith("http"):
            add("crypto_wallet", cand, cand, "seen", 0.90, "Bitcoin wallet address format detected.")

    # 8. Claimed names (unverified claim -> 'stated')
    for m in NAME_CLAIM_RE.finditer(combined):
        name = m.group(1).strip()
        first_word = name.split()[0].title()
        if first_word in COMMON_NON_NAMES:
            continue
        if len(name) >= 3 and name.lower() not in {"here", "from", "ready", "safe", "real"}:
            add("name", name, name.lower(), "stated", 0.78, "Self-reported name claimed by sender; treat as unverified claim.")

    # 9. Claimed geographical locations ('stated')
    for m in LOCATION_CLAIM_RE.finditer(combined):
        loc = m.group(1).title()
        add("location", loc, loc.lower(), "stated", 0.80, "Geographical location claimed in conversation; unverified.")
    for ta_loc, en_loc in TAMIL_LOCATIONS.items():
        if ta_loc in combined:
            add("location", en_loc, en_loc.lower(), "stated", 0.82, f"Tamil location term '{ta_loc}' normalized to '{en_loc}' (unverified claim).")

    # 10. Claimed organizations ('stated')
    for m in ORG_CLAIM_RE.finditer(combined):
        org = m.group(1).strip()
        add("organisation", org, org.lower(), "stated", 0.76, "Company or organization name referenced by sender; unverified claim.")

    # 11. Advertised products / schemes ('inferred')
    for m in PRODUCT_SCHEME_RE.finditer(combined):
        scheme = m.group(1).strip()
        add("product_scheme", scheme, re.sub(r"\s+", " ", scheme.lower()), "inferred", 0.79, "Inferred fraud-relevant scheme/product phrase from conversation context.", method="context_phrase")

    # 12. QR note boost
    if "[QR_DECODED]" in combined:
        for item in found:
            if item["category"] in {"upi", "url", "crypto_wallet"}:
                item["explanation"] += " (Recovered from attached QR payload reference.)"

    return found
