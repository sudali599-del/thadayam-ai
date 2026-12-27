from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.core.security import sha256_text
from app.models.entities import Alert, AuditLog


class WebSocketManager:
    """Manages real-time WebSocket subscriptions for dashboard alerts and live cases."""

    def __init__(self) -> None:
        self.alert_connections: Set[WebSocket] = set()
        self.case_connections: Dict[str, Set[WebSocket]] = {}

    async def connect_alerts(self, ws: WebSocket) -> None:
        await ws.accept()
        self.alert_connections.add(ws)

    def disconnect_alerts(self, ws: WebSocket) -> None:
        self.alert_connections.discard(ws)

    async def connect_case(self, case_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self.case_connections.setdefault(case_id, set()).add(ws)

    def disconnect_case(self, case_id: str, ws: WebSocket) -> None:
        if case_id in self.case_connections:
            self.case_connections[case_id].discard(ws)

    async def broadcast_alert(self, payload: Dict[str, Any]) -> None:
        dead = []
        text = json.dumps(payload, default=str)
        for ws in list(self.alert_connections):
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.alert_connections.discard(ws)

    async def broadcast_case_event(self, case_id: str, payload: Dict[str, Any]) -> None:
        dead = []
        text = json.dumps(payload, default=str)
        for ws in list(self.case_connections.get(case_id, set())):
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.case_connections[case_id].discard(ws)


ws_manager = WebSocketManager()


def record_audit(
    db: Session,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    actor_role: str = "system",
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Append a tamper-evident hash-chained entry to AuditLog."""
    last = db.query(AuditLog).order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).first()
    prev_hash = last.entry_hash if last else "0" * 64
    det = details or {}
    payload = json.dumps(
        {
            "actor": actor,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "details": det,
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        default=str,
    )
    entry_hash = sha256_text(payload)
    log = AuditLog(
        actor=actor,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=det,
        ip_address=ip_address,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(log)
    db.flush()
    return log


def verify_audit_chain(db: Session) -> Dict[str, Any]:
    """Verify integrity of the entire tamper-evident AuditLog hash chain."""
    logs: List[AuditLog] = db.query(AuditLog).order_by(AuditLog.timestamp.asc(), AuditLog.id.asc()).all()
    expected_prev = "0" * 64
    broken_at: Optional[str] = None
    for log in logs:
        if log.prev_hash != expected_prev:
            broken_at = log.id
            break
        payload = json.dumps(
            {
                "actor": log.actor,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "details": log.details or {},
                "prev_hash": log.prev_hash,
            },
            sort_keys=True,
            default=str,
        )
        computed = sha256_text(payload)
        if computed != log.entry_hash:
            broken_at = log.id
            break
        expected_prev = log.entry_hash
    return {
        "valid": broken_at is None,
        "total_entries": len(logs),
        "broken_at_id": broken_at,
        "head_hash": expected_prev,
    }


def create_alert(
    db: Session,
    title: str,
    description: str,
    alert_type: str,
    severity: str = "info",
    case_id: Optional[str] = None,
    source_ref: Optional[str] = None,
) -> Alert:
    alert = Alert(
        case_id=case_id,
        severity=severity,
        alert_type=alert_type,
        title=title,
        description=description,
        source_ref=source_ref,
    )
    db.add(alert)
    db.flush()
    return alert
