from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.reporting_agent import (
    generate_csv_export,
    generate_json_evidence_bundle,
    generate_pdf_report,
    generate_xlsx_export,
)
from app.agents.verification_agent import verify_case_evidence
from app.api.deps import get_current_user, require_role
from app.core.database import get_db
from app.core.security import sha256_bytes
from app.models.entities import AuditLog, EvidenceExport, User
from app.services.events import record_audit, verify_audit_chain

router = APIRouter(prefix="/api/evidence", tags=["Evidence Preservation & Reports"])


@router.get("/verify/{case_id}")
def verify_case(case_id: str, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return verify_case_evidence(db, case_id)


@router.get("/audit-logs")
def list_audit_logs(limit: int = 100, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": l.id,
                "actor": l.actor,
                "actor_role": l.actor_role,
                "action": l.action,
                "resource_type": l.resource_type,
                "resource_id": l.resource_id,
                "details": l.details,
                "prev_hash": l.prev_hash,
                "entry_hash": l.entry_hash,
                "timestamp": l.timestamp,
            }
            for l in logs
        ]
    }


@router.get("/audit-logs/verify-chain")
def check_audit_chain(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return verify_audit_chain(db)


@router.post("/reports/{case_id}/{export_type}")
def create_report_export(
    case_id: str,
    export_type: str,  # pdf | csv | xlsx | json_bundle
    user: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    try:
        if export_type == "pdf":
            exp = generate_pdf_report(db, case_id, user.username)
        elif export_type == "csv":
            exp = generate_csv_export(db, case_id, user.username)
        elif export_type == "xlsx":
            exp = generate_xlsx_export(db, case_id, user.username)
        elif export_type in {"json", "json_bundle"}:
            exp = generate_json_evidence_bundle(db, case_id, user.username)
        else:
            raise HTTPException(status_code=400, detail="Unsupported export type. Use pdf, csv, xlsx, or json_bundle.")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    record_audit(db, actor=user.username, actor_role=user.role, action="evidence_exported", resource_type="export", resource_id=exp.id, details={"export_type": export_type, "sha256": exp.sha256_hash, "filename": exp.filename})
    db.commit()
    return {
        "id": exp.id,
        "case_id": exp.case_id,
        "export_type": exp.export_type,
        "filename": exp.filename,
        "file_size_bytes": exp.file_size_bytes,
        "sha256_hash": exp.sha256_hash,
        "record_count": exp.record_count,
        "exported_by": exp.exported_by,
        "exported_at": exp.exported_at,
        "download_url": f"/api/evidence/exports/{exp.id}/download",
    }


@router.get("/exports")
def list_exports(case_id: Optional[str] = None, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(EvidenceExport)
    if case_id:
        q = q.filter(EvidenceExport.case_id == case_id)
    exps = q.order_by(EvidenceExport.exported_at.desc()).all()
    return {
        "items": [
            {
                "id": e.id,
                "case_id": e.case_id,
                "export_type": e.export_type,
                "filename": e.filename,
                "file_size_bytes": e.file_size_bytes,
                "sha256_hash": e.sha256_hash,
                "record_count": e.record_count,
                "exported_by": e.exported_by,
                "exported_at": e.exported_at,
                "download_url": f"/api/evidence/exports/{e.id}/download",
            }
            for e in exps
        ]
    }


@router.get("/exports/{export_id}/download")
def download_export(export_id: str, db: Session = Depends(get_db)):
    exp = db.query(EvidenceExport).filter(EvidenceExport.id == export_id).first()
    if not exp or not Path(exp.file_path).exists():
        raise HTTPException(status_code=404, detail="Export file not found.")
    media_types = {
        "pdf": "application/pdf",
        "csv": "text/csv",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "json_bundle": "application/json",
    }
    return FileResponse(
        path=exp.file_path,
        filename=exp.filename,
        media_type=media_types.get(exp.export_type, "application/octet-stream"),
        headers={"X-Evidence-SHA256": exp.sha256_hash},
    )


@router.get("/exports/{export_id}/verify-hash")
def verify_export_hash(export_id: str, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exp = db.query(EvidenceExport).filter(EvidenceExport.id == export_id).first()
    if not exp or not Path(exp.file_path).exists():
        raise HTTPException(status_code=404, detail="Export file not found.")
    actual_hash = sha256_bytes(Path(exp.file_path).read_bytes())
    return {
        "id": exp.id,
        "filename": exp.filename,
        "recorded_sha256": exp.sha256_hash,
        "actual_sha256": actual_hash,
        "intact": actual_hash == exp.sha256_hash,
    }
