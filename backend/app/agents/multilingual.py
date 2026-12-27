from __future__ import annotations

import re
from typing import Dict, List, Set

# Tamil Unicode block: U+0B80 to U+0BFF
TAMIL_UNICODE_RE = re.compile(r"[\u0B80-\u0BFF]")

# Common Tanglish (Romanized Tamil) lexical markers & canonical English mapping
TANGLISH_LEXICON: Dict[str, str] = {
    "vanakkam": "hello",
    "anna": "brother",
    "akka": "sister",
    "bro": "brother",
    "thambi": "brother",
    "pa": "friend",
    "panam": "money",
    "kaasu": "money",
    "kattu": "pay",
    "kattunga": "pay",
    "kattanum": "must pay",
    "anupu": "send",
    "anupunga": "send",
    "anupitu": "after sending",
    "anupren": "i will send",
    "pannunga": "do",
    "panniten": "i did",
    "pannuven": "i will do",
    "pannungo": "do",
    "pannalaam": "can do",
    "pannanum": "must do",
    "velai": "job",
    "vela": "job",
    "sambalam": "salary",
    "laabam": "profit",
    "labam": "profit",
    "tharen": "i will give",
    "tharaen": "i will give",
    "kidaikum": "will receive",
    "kedaikum": "will receive",
    "varum": "will come",
    "udane": "immediately",
    "seekiram": "quickly",
    "sikiram": "quickly",
    "ippo": "now",
    "ippove": "right now",
    "nambi": "trust",
    "nambunga": "trust",
    "unmai": "truth",
    "poi": "lie",
    "illa": "no",
    "illai": "no",
    "aama": "yes",
    "ama": "yes",
    "seri": "okay",
    "sari": "okay",
    "sollunga": "tell me",
    "sollu": "tell",
    "enaku": "to me",
    "enakku": "to me",
    "ungaluku": "to you",
    "unga": "your",
    "naan": "i",
    "na": "i",
    "neenga": "you",
    "iruku": "is there",
    "irukku": "is there",
    "iruken": "i am",
    "romba": "very",
    "konjam": "little",
    "kudunga": "give",
    "kudu": "give",
    "kedaikuma": "is it available",
    "enna": "what",
    "eppadi": "how",
    "epdi": "how",
    "enga": "where",
    "yaaru": "who",
    "yen": "why",
    "mudiyum": "possible",
    "mudiyadhu": "not possible",
    "namba": "trust",
    "intha": "this",
    "antha": "that",
    "oru": "one",
    "ratham": "urgent",
    "kandippa": "definitely",
    "kandipa": "definitely",
    "vasool": "collect",
    "vaangi": "buy",
    "vaangunga": "buy",
    "porul": "product",
    "vilai": "price",
    "offer": "offer",
    "vanga": "come",
    "vaanga": "come",
    "chennai": "chennai",
    "coimbatore": "coimbatore",
    "madurai": "madurai",
    "trichy": "trichy",
    "salem": "salem",
    "register": "register",
    "registration": "registration",
    "deposit": "deposit",
    "refund": "refund",
    "proof": "proof",
    "receipt": "receipt",
    "number": "number",
    "account": "account",
}

# Tamil Unicode keyword canonicalization for cross-lingual matching
TAMIL_TO_EN_CONCEPTS: Dict[str, str] = {
    "வேலை": "job",
    "பணம்": "money",
    "காசு": "money",
    "அனுப்பு": "send",
    "அனுப்புங்கள்": "send",
    "கட்டு": "pay",
    "கட்டுங்கள்": "pay",
    "கட்டணம்": "fee",
    "முன்பணம்": "deposit",
    "பதிவு": "registration",
    "சம்பளம்": "salary",
    "லாபம்": "profit",
    "உடனே": "immediately",
    "சீக்கிரம்": "quickly",
    "நம்புங்கள்": "trust",
    "திருப்பி": "refund",
    "வங்கி": "bank",
    "கணக்கு": "account",
    "எண்": "number",
    "முகவரி": "address",
    "சென்னை": "chennai",
    "மதுரை": "madurai",
    "கோவை": "coimbatore",
    "கோயம்புத்தூர்": "coimbatore",
    "திருச்சி": "trichy",
    "வணக்கம்": "hello",
    "பொருள்": "product",
    "விலை": "price",
    "கடன்": "loan",
    "முதலீடு": "investment",
    "நிறுவனம்": "company",
    "போலி": "fake",
    "ஏமாற்று": "scam",
    "ரசீது": "receipt",
    "ஆதாரம்": "proof",
    "உறுதி": "guarantee",
}

TANGLISH_DISTINCT_WORDS: Set[str] = {
    "vanakkam", "panam", "kaasu", "kattu", "kattunga", "kattanum", "anupu", "anupunga",
    "anupitu", "anupren", "pannunga", "panniten", "pannuven", "pannalaam", "pannanum",
    "velai", "sambalam", "laabam", "labam", "tharen", "tharaen", "kidaikum", "kedaikum",
    "udane", "seekiram", "sikiram", "ippove", "nambunga", "sollunga", "enakku", "enaku",
    "ungaluku", "neenga", "iruku", "irukku", "iruken", "romba", "konjam", "kudunga",
    "kedaikuma", "eppadi", "epdi", "mudiyum", "mudiyadhu", "kandippa", "kandipa",
    "vaangunga", "porul", "vilai", "naan", "intha", "antha", "seri", "sari", "aama",
    "illai", "enga", "yaaru", "anna", "thambi", "naalaiku", "nalaiku", "vanga", "vaanga",
    "sandhikkalam", "eduthutu", "pesalaam", "paaru", "paarunga", "kettukonga", "theriyum",
}

STOPWORDS: Set[str] = {
    "the", "is", "are", "a", "an", "to", "for", "of", "in", "on", "at", "and", "or",
    "we", "you", "i", "me", "my", "your", "this", "that", "it", "be", "will", "can",
    "with", "from", "by", "as", "if", "do", "please", "sir", "madam", "hi", "hello",
    "bro", "ok", "okay", "one", "now", "here", "there", "very", "just", "only",
}


def detect_language(text: str) -> str:
    """Detect English ('en'), Tamil ('ta'), or Tanglish ('tanglish')."""
    if not text:
        return "en"
    tamil_chars = len(TAMIL_UNICODE_RE.findall(text))
    ascii_letters = len(re.findall(r"[A-Za-z]", text))
    words = re.findall(r"[a-z]+", text.lower())
    tanglish_hits = sum(1 for w in words if w in TANGLISH_DISTINCT_WORDS)

    if tamil_chars > 0 and ascii_letters > tamil_chars * 1.5 and tanglish_hits >= 1:
        return "tanglish"
    if tamil_chars >= 3:
        return "ta"
    if tanglish_hits >= 2 or (tanglish_hits >= 1 and len(words) <= 6):
        return "tanglish"
    return "en"


def normalize_multilingual_text(text: str) -> str:
    """Canonicalize Tamil, English, and Tanglish into normalized English concept tokens."""
    normalized = text.lower()
    # Replace Tamil script terms
    for ta_word, en_word in TAMIL_TO_EN_CONCEPTS.items():
        if ta_word in normalized:
            normalized = normalized.replace(ta_word, f" {en_word} ")
    # Normalize common Tanglish spelling variations
    normalized = re.sub(r"([a-z])\1{2,}", r"\1\1", normalized)  # pleeease -> pleease
    tokens = re.findall(r"[a-z0-9@._:/-]+", normalized)
    mapped: List[str] = []
    for tok in tokens:
        if tok in TANGLISH_LEXICON:
            mapped.extend(TANGLISH_LEXICON[tok].split())
        else:
            mapped.append(tok)
    return " ".join(mapped)


def concept_tokens(text: str) -> Set[str]:
    norm = normalize_multilingual_text(text)
    toks = re.findall(r"[a-z0-9]{3,}", norm)
    return {t for t in toks if t not in STOPWORDS}


def cross_lingual_similarity(text_a: str, text_b: str) -> float:
    """Compute Jaccard similarity across normalized EN/TA/Tanglish concept tokens."""
    ta = concept_tokens(text_a)
    tb = concept_tokens(text_b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    union = len(ta | tb)
    return round(inter / union, 3) if union else 0.0
