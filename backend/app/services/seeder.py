from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.agents.manager_graph import run_multi_agent_pipeline
from app.connectors.registry import CONNECTORS
from app.core.security import hash_password, sha256_text
from app.models.entities import (
    Case,
    Conversation,
    EvidenceAnnotation,
    Message,
    PlatformAccount,
    User,
)
from app.services.evaluation import run_evaluation_suite
from app.services.events import record_audit


def _add_message(
    db: Session,
    case_id: str,
    conv: Conversation,
    direction: str,
    sender_type: str,
    sender_name: str,
    content: str,
    minutes_ago: int,
    attachments=None,
    ext_id: str = "",
) -> Message:
    ts = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    digest = sha256_text(f"{conv.id}|{direction}|{sender_type}|{content}")
    msg = Message(
        case_id=case_id,
        conversation_id=conv.id,
        external_msg_id=ext_id or f"demo-{minutes_ago}",
        direction=direction,
        sender_type=sender_type,
        sender_name=sender_name,
        content=content,
        attachments=attachments or [],
        delivery_status="delivered" if direction == "out" else "recorded",
        sha256_hash=digest,
        timestamp=ts,
    )
    db.add(msg)
    db.flush()
    conv.last_message_at = ts
    if direction == "out":
        conv.turn_count += 1
    return msg


def seed_database(db: Session) -> None:
    """Idempotently seed RBAC users, honest connector states, and the fictional Yaazhi Techies demo case."""
    if db.query(User).count() == 0:
        users = [
            User(
                username="admin",
                full_name="ACP Karthik Subramanian (Admin)",
                email="admin@thadayam.local",
                role="admin",
                password_hash=hash_password("Admin@123"),
            ),
            User(
                username="investigator",
                full_name="Inspector Priya Raman",
                email="priya@thadayam.local",
                role="investigator",
                password_hash=hash_password("Investigate@123"),
            ),
            User(
                username="reviewer",
                full_name="SI Arun Kumar (Reviewer)",
                email="arun@thadayam.local",
                role="reviewer",
                password_hash=hash_password("Review@123"),
            ),
        ]
        db.add_all(users)
        db.flush()

    if db.query(PlatformAccount).count() == 0:
        defaults = [
            ("telegram", "@thadayam_demo_bot", "Telegram Bot API (Official)", "Missing Credentials", False, False, "Add TELEGRAM_BOT_TOKEN in .env or Connectors settings to activate live bot polling/webhooks."),
            ("instagram", "@thadayam_ig_test", "Instagram DM Graph API", "Pending Approval", False, False, "Awaiting Meta App Review for instagram_manage_messages scope."),
            ("whatsapp", "+91-TEST-WHATSAPP", "WhatsApp Business Cloud API", "Missing Credentials", False, False, "Add WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID."),
            ("messenger", "fb-page-test", "Facebook Messenger Graph API", "Missing Credentials", False, False, "Add MESSENGER_PAGE_ACCESS_TOKEN for authorized test page."),
            ("x", "@thadayam_x_test", "X (Twitter) API v2 DM", "Missing Credentials", False, False, "Requires X Developer Basic/Pro tier and OAuth 2.0 DM scopes."),
            ("ecommerce", "http://127.0.0.1:8100", "E-Commerce Test Sites (A & B)", "Connected", True, False, None),
            ("test_harness", "local-test-harness", "Authorized Test Harness (Simulated)", "Simulated", False, True, None),
        ]
        for platform, ident, name, status, is_live, is_sim, err in defaults:
            conn = CONNECTORS[platform]
            db.add(PlatformAccount(
                platform=platform,
                account_identifier=ident,
                display_name=name,
                status=status,
                is_live=is_live,
                is_simulated=is_sim,
                capabilities=conn.capabilities(),
                outstanding_requirements=conn.outstanding_requirements(),
                last_error=err,
            ))
        db.flush()

    if db.query(Case).count() > 0:
        return

    from app.core.config import get_settings
    if not get_settings().seed_demo_data:
        db.commit()
        return

    # --- Fictional Demo Case 1: Job-Scam Scenario (Team Yaazhi Techies proposal) ---
    case1 = Case(
        case_ref="CYB-2026-YT001",
        title="Fictional Job-Scam & Shared UPI Lead (Demo Scenario)",
        cybercrime_category="Fake Employment & Recruitment Scam",
        status="active",
        priority="high",
        suspect_profile_url="https://t.me/brightjobs_hr_demo",
        suspect_phone="+91 98400 11223",
        suspect_username="@brightjobs_hr_demo",
        website_url="http://127.0.0.1:8100/site-a",
        background_info=(
            "Fictional hackathon demonstration using consenting test accounts. "
            "A test job-scam narrative contacts targets on Telegram (English/Tanglish) and Instagram (Tamil/English), "
            "sharing the fictional payment handle demo.hrpay@okaxis. Shared identifiers are leads to verify."
        ),
        previous_references="DEMO-REF-2026-01 (Consenting Test Cohort)",
        selected_accounts=["@brightjobs_hr_demo", "@bright_careers_ig", "QuickDeals Mart Test Seller"],
        engagement_objective="Identify disclosed payment handles, phone numbers, domains, and conflicting location claims without soliciting OTPs or paying fees.",
        permitted_scope={
            "max_turns_per_conversation": 10,
            "allow_autonomous_replies": False,
            "allow_outbound_init": False,
            "allowed_platforms": ["telegram", "instagram", "ecommerce", "test_harness"],
            "allowed_domains": ["127.0.0.1", "localhost"],
            "forbid_otp_password_solicitation": True,
            "forbid_account_expansion": True,
            "languages": ["en", "ta", "tanglish"],
        },
        approval_status="approved",
        approved_by="investigator",
        approved_at=datetime.now(timezone.utc) - timedelta(hours=2),
        created_by="investigator",
    )
    db.add(case1)
    db.flush()

    # Conversation 1: Telegram (English + Tanglish + Contradiction + QR payload)
    conv_tg = Conversation(
        case_id=case1.id,
        platform="telegram",
        remote_account_id="@brightjobs_hr_demo",
        remote_display_name="BrightJobs HR Desk (Test)",
        is_simulated=True,
        status="Active",
        approval_status="approved",
        approved_by="investigator",
        max_turns=10,
        objective=case1.engagement_objective,
    )
    db.add(conv_tg)
    db.flush()

    m1 = _add_message(
        db, case1.id, conv_tg, "in", "suspect", "BrightJobs HR Desk",
        "Hi! My name is Rajesh Kumar from BrightPath Careers Pvt Ltd, based in Chennai. We have an urgent work from home job paying Rs 5,000 daily income. Guaranteed profit!",
        minutes_ago=95,
    )
    _add_message(
        db, case1.id, conv_tg, "out", "ai", "Thadayam AI",
        "Hello, could you share the official website or verifiable email address for this job offer?",
        minutes_ago=90,
    )
    m2 = _add_message(
        db, case1.id, conv_tg, "in", "suspect", "BrightJobs HR Desk",
        "Vanakkam bro, registration fee Rs 1,500 refundable. Pay immediately to demo.hrpay@okaxis or check https://quickdeals-demo.shop/careers. Contact +91 98400 11223. Our branch is in Madurai now!",
        minutes_ago=82,
        attachments=[{"type": "qr_image", "filename": "demo_qr.png", "qr_text": "upi://pay?pa=demo.hrpay@okaxis&pn=BrightPathDemo"}],
    )

    # Conversation 2: Instagram (Tamil + Tanglish sharing SAME fictional UPI ID!)
    conv_ig = Conversation(
        case_id=case1.id,
        platform="instagram",
        remote_account_id="@bright_careers_ig",
        remote_display_name="Bright Careers Hiring (Test)",
        is_simulated=True,
        status="Active",
        approval_status="approved",
        approved_by="investigator",
        max_turns=10,
        objective=case1.engagement_objective,
    )
    db.add(conv_ig)
    db.flush()

    m3 = _add_message(
        db, case1.id, conv_ig, "in", "suspect", "Bright Careers Hiring",
        "வணக்கம்! வீட்டிலிருந்து வேலை வாய்ப்பு, தினம் 4000 சம்பளம் உறுதி. உடனே முன்பணம் demo.hrpay@okaxis என்ற UPI ஐடிக்கு அனுப்புங்கள். மேலும் விவரங்களுக்கு support@quickdeals-demo.shop மின்னஞ்சல் செய்யவும்.",
        minutes_ago=65,
    )

    # Conversation 3: E-Commerce Site A test record
    conv_ec = Conversation(
        case_id=case1.id,
        platform="ecommerce",
        remote_account_id="kaveri-gadgets@quickdeals-demo",
        remote_display_name="Kaveri Gadgets (Site A Test)",
        is_simulated=False,
        status="Paused",
        approval_status="approved",
        approved_by="investigator",
        max_turns=8,
        objective="Check seller payment and refund terms on authorized test storefront.",
    )
    db.add(conv_ec)
    db.flush()

    _add_message(
        db, case1.id, conv_ec, "out", "ai", "Thadayam AI",
        "Could you clarify the GST invoice availability, refund policy, and official payment handle?",
        minutes_ago=45,
    )
    m4 = _add_message(
        db, case1.id, conv_ec, "in", "suspect", "Kaveri Gadgets",
        "GST bill sent after booking fee Rs 2,500 via UPI demo.hrpay@okaxis. Express shipping from Coimbatore warehouse. Visit https://quickdeals-demo.shop/track or call +91 98400 11223.",
        minutes_ago=40,
    )

    # Separate annotation preserving original message immutability
    db.add(EvidenceAnnotation(
        case_id=case1.id,
        target_type="message",
        target_id=m2.id,
        annotation_type="remark",
        content="Notice location shift: sender claimed Chennai in message 1 and Madurai in message 2. QR attachment also decodes to same fictional UPI.",
        author="investigator",
        author_type="investigator",
    ))

    # --- Fictional Demo Case 2 (Demonstrates CROSS-CASE correlation!) ---
    case2 = Case(
        case_ref="CYB-2026-EC002",
        title="NovaBazaar Flash Deal Cross-Case Lead (Demo)",
        cybercrime_category="Fraudulent E-Commerce Activity",
        status="active",
        priority="medium",
        website_url="http://127.0.0.1:8100/site-b",
        background_info="Second fictional demo case investigating an authorized test storefront with a different layout that overlaps on domain/UPI.",
        selected_accounts=["novatech-merchant@novabazaar-demo"],
        engagement_objective="Capture merchant settlement identifier and cross-check against existing case intelligence.",
        approval_status="approved",
        approved_by="admin",
        approved_at=datetime.now(timezone.utc) - timedelta(hours=1),
        created_by="admin",
    )
    db.add(case2)
    db.flush()

    conv_c2 = Conversation(
        case_id=case2.id,
        platform="ecommerce",
        remote_account_id="novatech-merchant@novabazaar-demo",
        remote_display_name="NovaTech Enterprises (Site B Test)",
        is_simulated=False,
        status="Pending Approval",
        approval_status="pending",
        max_turns=8,
        objective=case2.engagement_objective,
    )
    db.add(conv_c2)
    db.flush()
    m5 = _add_message(
        db, case2.id, conv_c2, "in", "suspect", "NovaTech Enterprises",
        "Pay 20% advance for Flagship 5G Smartphone flash sale to settlement UPI demo.hrpay@okaxis. Tracking: https://quickdeals-demo.shop.",
        minutes_ago=20,
    )

    db.commit()

    # Run the real multi-agent pipeline on seeded incoming messages
    run_multi_agent_pipeline(db, case1.id, conv_tg.id, m1.id, use_llm=False)
    run_multi_agent_pipeline(db, case1.id, conv_tg.id, m2.id, use_llm=False)
    run_multi_agent_pipeline(db, case1.id, conv_ig.id, m3.id, use_llm=False)
    run_multi_agent_pipeline(db, case1.id, conv_ec.id, m4.id, use_llm=False)
    run_multi_agent_pipeline(db, case2.id, conv_c2.id, m5.id, use_llm=False)

    record_audit(
        db,
        actor="system_seeder",
        actor_role="system",
        action="demo_environment_initialized",
        resource_type="case",
        resource_id=case1.id,
        details={"cases_seeded": 2, "note": "All accounts and UPI IDs are fictional authorized test data."},
    )
    db.commit()

    # Run initial AI benchmark evaluation
    run_evaluation_suite(db, "Baseline Multilingual Benchmark (EN/TA/Tanglish)", "system")
