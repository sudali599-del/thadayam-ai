from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure backend/ is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi.testclient import TestClient

from app.agents.conversation_agent import run_safety_checks
from app.agents.extraction_agent import extract_indicators_from_text
from app.agents.multilingual import cross_lingual_similarity, detect_language
from app.core.security import decrypt_aes256, encrypt_aes256, verify_totp, generate_totp_secret, _totp_at
from app.main import app


def test_encryption_and_mfa():
    secret = "telegram_bot_token_demo_12345"
    ct = encrypt_aes256(secret)
    assert ct != secret
    assert decrypt_aes256(ct) == secret

    totp_secret = generate_totp_secret()
    code = _totp_at(totp_secret)
    assert verify_totp(totp_secret, code) is True
    assert verify_totp(totp_secret, "000000") is False


def test_multilingual_detection_and_cross_lingual_similarity():
    assert detect_language("Hello please send the official invoice.") == "en"
    assert detect_language("வணக்கம் உடனே பணம் அனுப்புங்கள் வேலை வாய்ப்பு") == "ta"
    assert detect_language("Vanakkam bro, panam anupunga seekiram velai iruku") == "tanglish"

    sim = cross_lingual_similarity(
        "Send money immediately for job registration",
        "உடனே வேலை பதிவு பணம் அனுப்புங்கள்",
    )
    assert sim >= 0.4


def test_extraction_classifications_and_qr():
    txt = "My name is Rajesh Kumar from Chennai. Pay to demo.hrpay@okaxis or visit https://fake-demo.shop and call +91 98400 11223."
    inds = extract_indicators_from_text(txt, attachments=[{"qr_text": "upi://pay?pa=qr.test@ybl"}])
    by_cat = {}
    for i in inds:
        by_cat.setdefault(i["category"], []).append(i)
    assert any(x["normalized_value"] == "demo.hrpay@okaxis" and x["classification"] == "seen" for x in by_cat["upi"])
    assert any(x["normalized_value"] == "qr.test@ybl" for x in by_cat["upi"])
    assert any(x["normalized_value"] == "+919840011223" for x in by_cat["phone"])
    assert any(x["normalized_value"] == "fake-demo.shop" and x["classification"] == "inferred" for x in by_cat["domain"])
    assert any(x["normalized_value"] == "chennai" and x["classification"] == "stated" for x in by_cat["location"])


def test_safety_guardrails():
    bad = run_safety_checks("Please send me your OTP right now", "Active", 1, 10)
    assert bad["passed"] is False
    assert bad["checks"]["no_otp_password_solicitation"] is False

    over_limit = run_safety_checks("Could you clarify your email?", "Active", 10, 10)
    assert over_limit["passed"] is False
    assert over_limit["checks"]["within_turn_limit"] is False

    paused = run_safety_checks("Could you clarify your email?", "Paused", 1, 10)
    assert paused["passed"] is False

    ok = run_safety_checks("Could you share your official website?", "Active", 1, 10)
    assert ok["passed"] is True


def test_end_to_end_api_and_exports():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200

        # Login as investigator
        r = client.post("/api/auth/login", json={"username": "investigator", "password": "Investigate@123"})
        assert r.status_code == 200, r.text
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Overview stats
        st = client.get("/api/cases/overview/stats", headers=headers)
        assert st.status_code == 200
        assert st.json()["total_cases"] >= 2
        assert st.json()["total_correlations"] >= 1

        # Cases
        cases = client.get("/api/cases", headers=headers).json()["items"]
        case_id = cases[0]["id"]

        # Verify shared UPI correlation exists & is marked lead_only
        corrs = client.get("/api/intelligence/correlations", headers=headers).json()["items"]
        assert any("demo.hrpay@okaxis" in c["shared_value"].lower() and c["is_lead_only"] for c in corrs)

        # Verify React Flow graph
        graph = client.get("/api/intelligence/graph", headers=headers).json()
        assert len(graph["nodes"]) >= 3
        assert len(graph["edges"]) >= 2

        # Verify Audit hash chain intact
        chain = client.get("/api/evidence/audit-logs/verify-chain", headers=headers).json()
        assert chain["valid"] is True

        # Verify evidence SHA-256 intact
        ev = client.get(f"/api/evidence/verify/{case_id}", headers=headers).json()
        assert ev["integrity_valid"] is True
        assert ev["evidence_link_rate_pct"] == 100.0

        # Verify PDF, CSV, XLSX, JSON exports
        for fmt in ["pdf", "csv", "xlsx", "json_bundle"]:
            exp_r = client.post(f"/api/evidence/reports/{case_id}/{fmt}", headers=headers)
            assert exp_r.status_code == 200, exp_r.text
            exp = exp_r.json()
            assert len(exp["sha256_hash"]) == 64
            ver = client.get(f"/api/evidence/exports/{exp['id']}/verify-hash", headers=headers).json()
            assert ver["intact"] is True

        # Verify honest connector statuses
        conns = client.get("/api/connectors", headers=headers).json()["items"]
        tg = next(c for c in conns if c["platform"] == "telegram")
        assert tg["is_live"] is False
        sim = next(c for c in conns if c["platform"] == "test_harness")
        assert sim["is_simulated"] is True

        # Verify test harness message ingestion & adaptive "Why this question?"
        ing = client.post("/api/connectors/test-harness/incoming", headers=headers, json={
            "case_id": case_id,
            "platform": "whatsapp",
            "remote_account_id": "+919999888877",
            "remote_display_name": "Consenting Test Account",
            "content": "Vanakkam, registration fee Rs 1000 pay to demo.hrpay@okaxis. Send OTP now!",
        })
        assert ing.status_code == 200, ing.text
        fu = ing.json()["pipeline"]["followup"]
        assert "proposed_text" in fu
        assert fu["reasoning"]
        assert fu["escalate_recommended"] is True

        # Verify evaluation benchmark
        evals = client.get("/api/evaluation/runs", headers=headers).json()["items"]
        assert len(evals) >= 1
        assert evals[0]["extraction_f1"] >= 80.0
