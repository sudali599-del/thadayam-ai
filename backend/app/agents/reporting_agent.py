from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.config import EXPORTS_DIR
from app.core.security import sha256_bytes
from app.models.entities import (
    AIActionLog,
    AccountProfile,
    AuditLog,
    Case,
    Conversation,
    CorrelationMatch,
    EvidenceExport,
    ExtractedIndicator,
    Message,
    ScamAnalysis,
)


def _safe_text(val: Any) -> str:
    """Escape XML special characters for ReportLab Paragraph and handle Tamil safely."""
    if val is None:
        return ""
    s = str(val)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _gather_case_bundle(db: Session, case_id: str) -> Dict[str, Any]:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise ValueError(f"Case not found: {case_id}")
    convs = db.query(Conversation).filter(Conversation.case_id == case_id).order_by(Conversation.created_at).all()
    msgs = db.query(Message).filter(Message.case_id == case_id).order_by(Message.timestamp).all()
    inds = db.query(ExtractedIndicator).filter(ExtractedIndicator.case_id == case_id).order_by(ExtractedIndicator.extracted_at).all()
    corrs = (
        db.query(CorrelationMatch)
        .filter((CorrelationMatch.source_case_id == case_id) | (CorrelationMatch.target_case_id == case_id))
        .all()
    )
    scams = db.query(ScamAnalysis).filter(ScamAnalysis.case_id == case_id).all()
    profiles = db.query(AccountProfile).filter(AccountProfile.case_id == case_id).all()
    ai_logs = db.query(AIActionLog).filter(AIActionLog.case_id == case_id).order_by(AIActionLog.created_at).all()
    audits = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(200).all()
    return {
        "case": case,
        "conversations": convs,
        "messages": msgs,
        "indicators": inds,
        "correlations": corrs,
        "scam_analyses": scams,
        "profiles": profiles,
        "ai_logs": ai_logs,
        "audits": audits,
    }


def _persist_export(
    db: Session,
    case: Case,
    export_type: str,
    extension: str,
    raw_bytes: bytes,
    record_count: int,
    exported_by: str,
) -> EvidenceExport:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_ref = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in case.case_ref)
    filename = f"Thadayam_{safe_ref}_{export_type}_{stamp}.{extension}"
    out_path: Path = EXPORTS_DIR / filename
    out_path.write_bytes(raw_bytes)
    digest = sha256_bytes(raw_bytes)
    exp = EvidenceExport(
        case_id=case.id,
        export_type=export_type,
        filename=filename,
        file_path=str(out_path),
        file_size_bytes=len(raw_bytes),
        sha256_hash=digest,
        record_count=record_count,
        exported_by=exported_by,
    )
    db.add(exp)
    db.flush()
    return exp


def generate_pdf_report(db: Session, case_id: str, exported_by: str) -> EvidenceExport:
    data = _gather_case_bundle(db, case_id)
    case: Case = data["case"]
    convs: List[Conversation] = data["conversations"]
    msgs: List[Message] = data["messages"]
    inds: List[ExtractedIndicator] = data["indicators"]
    corrs: List[CorrelationMatch] = data["correlations"]
    scams: List[ScamAnalysis] = data["scam_analyses"]
    profiles: List[AccountProfile] = data["profiles"]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"Thadayam AI Report - {case.case_ref}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TTitle", parent=styles["Heading1"], fontSize=17, textColor=colors.HexColor("#0f172a"), spaceAfter=4)
    sub_style = ParagraphStyle("TSub", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#475569"), spaceAfter=10)
    h2_style = ParagraphStyle("TH2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#0284c7"), spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("TBody", parent=styles["Normal"], fontSize=8.5, leading=11, textColor=colors.HexColor("#1e293b"))
    warn_style = ParagraphStyle("TWarn", parent=styles["Normal"], fontSize=8, leading=10, textColor=colors.HexColor("#92400e"), backColor=colors.HexColor("#fef3c7"), borderPadding=5)

    elements: List[Any] = []
    export_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    elements.append(Paragraph("THADAYAM AI — INVESTIGATION INTELLIGENCE REPORT", title_style))
    elements.append(Paragraph(f"Case Reference: <b>{_safe_text(case.case_ref)}</b> &nbsp;|&nbsp; Exported: {export_time} &nbsp;|&nbsp; By: {_safe_text(exported_by)}", sub_style))
    elements.append(Paragraph(
        "<b>INVESTIGATIVE LEAD NOTICE:</b> Shared identifiers, AI classifications, and account correlations presented in this report are investigative leads requiring human verification. They do <b>not</b> conclusively prove that multiple accounts belong to the same individual.",
        warn_style,
    ))
    elements.append(Spacer(1, 8))

    # Case summary table
    elements.append(Paragraph("1. Case Overview", h2_style))
    case_rows = [
        ["Field", "Value"],
        ["Title", _safe_text(case.title)],
        ["Cybercrime Category", _safe_text(case.cybercrime_category)],
        ["Status / Priority", f"{_safe_text(case.status.upper())} / {_safe_text(case.priority.upper())}"],
        ["Approval Status", f"{_safe_text(case.approval_status.upper())} (By: {_safe_text(case.approved_by or 'Pending')})"],
        ["Objective", _safe_text(case.engagement_objective)],
        ["Previous References", _safe_text(case.previous_references or "None")],
        ["Conversations / Messages", f"{len(convs)} conversations / {len(msgs)} immutable messages"],
    ]
    t = Table(case_rows, colWidths=[48 * mm, 134 * mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(t)

    # Extracted indicators
    elements.append(Paragraph("2. Extracted Investigative Identifiers", h2_style))
    if inds:
        ind_rows = [["Category", "Value", "Label", "Conf.", "Status", "Platform / Msg Ref"]]
        for i in inds[:60]:
            ind_rows.append([
                _safe_text(i.category.upper()),
                Paragraph(_safe_text(i.corrected_value or i.value), body_style),
                _safe_text(i.classification.upper()),
                f"{int(i.confidence * 100)}%",
                _safe_text(i.verification_status),
                f"{_safe_text(i.platform)} / {i.source_message_id[:8]}",
            ])
        it = Table(ind_rows, colWidths=[24 * mm, 56 * mm, 18 * mm, 12 * mm, 18 * mm, 54 * mm], repeatRows=1)
        it.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0369a1")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 3),
        ]))
        elements.append(it)
    else:
        elements.append(Paragraph("No indicators extracted yet.", body_style))

    # Cross-platform correlations
    elements.append(Paragraph("3. Cross-Platform Correlations &amp; Contradictions (Leads Only)", h2_style))
    if corrs:
        c_rows = [["Match Type", "Indicator", "Strength", "Status", "Explanation"]]
        for c in corrs[:30]:
            c_rows.append([
                _safe_text(c.match_type.replace("_", " ").title()),
                Paragraph(_safe_text(c.shared_value), body_style),
                _safe_text(c.strength.upper()),
                _safe_text(c.status),
                Paragraph(_safe_text(c.explanation), body_style),
            ])
        ct = Table(c_rows, colWidths=[28 * mm, 38 * mm, 16 * mm, 16 * mm, 84 * mm], repeatRows=1)
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.2),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0fdfa")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 3),
        ]))
        elements.append(ct)
    else:
        elements.append(Paragraph("No cross-platform matches recorded yet.", body_style))

    # Scam analysis & profiles
    elements.append(Paragraph("4. Suspected Fraud Classification &amp; Account Profiles", h2_style))
    for s in scams:
        elements.append(Paragraph(
            f"<b>Suggested Category:</b> {_safe_text(s.category)} ({int(s.confidence * 100)}% confidence, status: {_safe_text(s.verification_status)}) — {_safe_text(s.explanation)}",
            body_style,
        ))
        elements.append(Spacer(1, 3))
    for p in profiles:
        elements.append(Paragraph(
            f"<b>Profile ({_safe_text(p.platform.title())} — {_safe_text(p.account_identifier)}):</b> {_safe_text(p.findings_summary)}",
            body_style,
        ))
        if p.unresolved_questions:
            elements.append(Paragraph("<i>Recommended follow-up:</i> " + _safe_text("; ".join(p.unresolved_questions)), body_style))
        elements.append(Spacer(1, 4))

    # Supporting original messages
    elements.append(Paragraph("5. Immutable Conversation Evidence Log (Excerpt)", h2_style))
    elements.append(Paragraph("<i>Note: Original non-Latin scripts (e.g. Tamil) are preserved verbatim in the JSON/CSV/XLSX evidence bundle (UTF-8) for full fidelity.</i>", body_style))
    msg_rows = [["Time (UTC)", "Dir/Sender", "Msg ID / SHA-256 (short)", "Content"]]
    for m in msgs[:50]:
        ascii_safe = m.content.encode("latin-1", errors="replace").decode("latin-1")
        msg_rows.append([
            m.timestamp.strftime("%m-%d %H:%M"),
            f"{m.direction.upper()} / {m.sender_type}",
            f"{m.id[:8]} | {m.sha256_hash[:10]}",
            Paragraph(_safe_text(ascii_safe), body_style),
        ])
    mt = Table(msg_rows, colWidths=[22 * mm, 24 * mm, 32 * mm, 104 * mm], repeatRows=1)
    mt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.append(mt)

    doc.build(elements)
    raw = buf.getvalue()
    return _persist_export(db, case, "pdf", "pdf", raw, len(msgs) + len(inds) + len(corrs), exported_by)


def generate_csv_export(db: Session, case_id: str, exported_by: str) -> EvidenceExport:
    data = _gather_case_bundle(db, case_id)
    case: Case = data["case"]
    inds: List[ExtractedIndicator] = data["indicators"]
    msgs_by_id = {m.id: m for m in data["messages"]}

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "Case Reference", "Indicator ID", "Platform", "Category", "Value",
        "Normalized Value", "Classification (seen/stated/inferred)", "Confidence",
        "Verification Status", "Corrected Value", "Source Message ID",
        "Source Message Timestamp", "Source Message SHA256", "Source Message Text",
        "Extraction Explanation",
    ])
    for i in inds:
        src = msgs_by_id.get(i.source_message_id)
        writer.writerow([
            case.case_ref,
            i.id,
            i.platform,
            i.category,
            i.value,
            i.normalized_value,
            i.classification,
            i.confidence,
            i.verification_status,
            i.corrected_value or "",
            i.source_message_id,
            src.timestamp.isoformat() if src else "",
            src.sha256_hash if src else "",
            src.content if src else "",
            i.explanation,
        ])
    raw = out.getvalue().encode("utf-8-sig")
    return _persist_export(db, case, "csv", "csv", raw, len(inds), exported_by)


def generate_xlsx_export(db: Session, case_id: str, exported_by: str) -> EvidenceExport:
    data = _gather_case_bundle(db, case_id)
    case: Case = data["case"]

    wb = Workbook()
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    def style_header(ws):
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.freeze_panes = "A2"

    # Sheet 1: Case Summary
    ws1 = wb.active
    ws1.title = "Case Summary"
    ws1.append(["Field", "Value"])
    for k, v in [
        ("Case Reference", case.case_ref),
        ("Title", case.title),
        ("Category", case.cybercrime_category),
        ("Status", case.status),
        ("Approval Status", case.approval_status),
        ("Approved By", case.approved_by or ""),
        ("Engagement Objective", case.engagement_objective),
        ("Background Info", case.background_info or ""),
        ("Disclaimer", "Shared indicators are investigative leads to verify, not proof that multiple accounts belong to one person."),
        ("Exported At (UTC)", datetime.now(timezone.utc).isoformat()),
        ("Exported By", exported_by),
    ]:
        ws1.append([k, v])
    style_header(ws1)

    # Sheet 2: Conversations
    ws2 = wb.create_sheet("Conversations")
    ws2.append(["Conversation ID", "Platform", "Remote Account", "Display Name", "Status", "Simulated", "Language", "Fraud Category", "Turns", "Max Turns"])
    for c in data["conversations"]:
        ws2.append([c.id, c.platform, c.remote_account_id, c.remote_display_name, c.status, c.is_simulated, c.language_detected, c.fraud_category or "", c.turn_count, c.max_turns])
    style_header(ws2)

    # Sheet 3: Immutable Messages
    ws3 = wb.create_sheet("Original Messages")
    ws3.append(["Message ID", "Conversation ID", "Timestamp (UTC)", "Direction", "Sender Type", "Language", "Delivery Status", "Content", "SHA-256 Hash"])
    for m in data["messages"]:
        ws3.append([m.id, m.conversation_id, m.timestamp.isoformat(), m.direction, m.sender_type, m.language, m.delivery_status, m.content, m.sha256_hash])
    style_header(ws3)

    # Sheet 4: Extracted Indicators
    ws4 = wb.create_sheet("Indicators")
    ws4.append(["ID", "Platform", "Category", "Value", "Classification", "Confidence", "Status", "Corrected Value", "Source Message ID", "Explanation"])
    for i in data["indicators"]:
        ws4.append([i.id, i.platform, i.category, i.value, i.classification, i.confidence, i.verification_status, i.corrected_value or "", i.source_message_id, i.explanation])
    style_header(ws4)

    # Sheet 5: Correlations
    ws5 = wb.create_sheet("Correlations")
    ws5.append(["ID", "Match Type", "Category", "Shared Value", "Strength", "Confidence", "Status", "Lead Only", "Explanation", "Reviewer Note"])
    for cm in data["correlations"]:
        ws5.append([cm.id, cm.match_type, cm.shared_category, cm.shared_value, cm.strength, cm.confidence, cm.status, cm.is_lead_only, cm.explanation, cm.reviewer_note or ""])
    style_header(ws5)

    # Sheet 6: Account Profiles
    ws6 = wb.create_sheet("Account Profiles")
    ws6.append(["Platform", "Account ID", "Fraud Type", "Disclosed Names", "Websites", "Claimed Locations", "Unresolved Questions", "Summary"])
    for p in data["profiles"]:
        ws6.append([p.platform, p.account_identifier, p.fraud_type, ", ".join(p.disclosed_names), ", ".join(p.websites), ", ".join(p.claimed_locations), "; ".join(p.unresolved_questions), p.findings_summary])
    style_header(ws6)

    buf = io.BytesIO()
    wb.save(buf)
    raw = buf.getvalue()
    total = len(data["messages"]) + len(data["indicators"]) + len(data["correlations"])
    return _persist_export(db, case, "xlsx", "xlsx", raw, total, exported_by)


def generate_json_evidence_bundle(db: Session, case_id: str, exported_by: str) -> EvidenceExport:
    data = _gather_case_bundle(db, case_id)
    case: Case = data["case"]
    bundle = {
        "schema": "thadayam-ai-evidence-bundle/v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_by": exported_by,
        "disclaimer": "Original records are preserved separately from AI summaries and annotations. Correlations are investigative leads only.",
        "case": {
            "id": case.id,
            "case_ref": case.case_ref,
            "title": case.title,
            "cybercrime_category": case.cybercrime_category,
            "status": case.status,
            "approval_status": case.approval_status,
            "engagement_objective": case.engagement_objective,
        },
        "conversations": [
            {
                "id": c.id,
                "platform": c.platform,
                "remote_account_id": c.remote_account_id,
                "status": c.status,
                "is_simulated": c.is_simulated,
                "language_detected": c.language_detected,
                "fraud_category": c.fraud_category,
            }
            for c in data["conversations"]
        ],
        "immutable_messages": [
            {
                "id": m.id,
                "conversation_id": m.conversation_id,
                "external_msg_id": m.external_msg_id,
                "direction": m.direction,
                "sender_type": m.sender_type,
                "content": m.content,
                "language": m.language,
                "attachments": m.attachments,
                "delivery_status": m.delivery_status,
                "timestamp": m.timestamp.isoformat(),
                "sha256_hash": m.sha256_hash,
            }
            for m in data["messages"]
        ],
        "extracted_indicators": [
            {
                "id": i.id,
                "source_message_id": i.source_message_id,
                "platform": i.platform,
                "category": i.category,
                "value": i.value,
                "classification": i.classification,
                "confidence": i.confidence,
                "verification_status": i.verification_status,
                "explanation": i.explanation,
            }
            for i in data["indicators"]
        ],
        "correlations": [
            {
                "id": cm.id,
                "match_type": cm.match_type,
                "shared_category": cm.shared_category,
                "shared_value": cm.shared_value,
                "strength": cm.strength,
                "status": cm.status,
                "is_lead_only": cm.is_lead_only,
                "explanation": cm.explanation,
            }
            for cm in data["correlations"]
        ],
        "ai_explainability_logs": [
            {
                "id": a.id,
                "agent_name": a.agent_name,
                "action_type": a.action_type,
                "proposed_text": a.proposed_text,
                "reasoning": a.reasoning,
                "gap_identified": a.gap_identified,
                "prompt_message_ids": a.prompt_message_ids,
                "safety_passed": a.safety_passed,
                "timestamp": a.created_at.isoformat(),
            }
            for a in data["ai_logs"]
        ],
    }
    raw = json.dumps(bundle, indent=2, ensure_ascii=False).encode("utf-8")
    return _persist_export(db, case, "json_bundle", "json", raw, len(bundle["immutable_messages"]), exported_by)
