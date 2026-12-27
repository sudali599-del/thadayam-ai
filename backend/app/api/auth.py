from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decrypt_aes256,
    encrypt_aes256,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    verify_password,
    verify_totp,
)
from app.models.entities import User
from app.services.events import create_alert, record_audit

router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])


class LoginRequest(BaseModel):
    username: str
    password: str
    mfa_code: Optional[str] = None


class RegisterRequest(BaseModel):
    username: str
    full_name: str
    email: str
    password: str
    role: str = "viewer"


class MFACodeRequest(BaseModel):
    code: str


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    ip = request.client.host if request.client else "unknown"
    if not user or not verify_password(payload.password, user.password_hash):
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 3:
                create_alert(
                    db,
                    title=f"Repeated failed logins: {user.username}",
                    description=f"{user.failed_login_attempts} failed login attempts detected from IP {ip}.",
                    alert_type="security",
                    severity="high",
                )
        record_audit(db, actor=payload.username, actor_role="anonymous", action="login_failed", resource_type="auth", ip_address=ip)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled.")

    if user.mfa_enabled:
        if not payload.mfa_code:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="MFA_REQUIRED")
        secret = decrypt_aes256(user.mfa_secret_enc or "")
        if not verify_totp(secret, payload.mfa_code):
            record_audit(db, actor=user.username, actor_role=user.role, action="mfa_failed", resource_type="auth", ip_address=ip)
            db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA code.")

    user.failed_login_attempts = 0
    user.last_login_at = datetime.now(timezone.utc)
    token = create_access_token(user.username, user.role, {"full_name": user.full_name})
    record_audit(db, actor=user.username, actor_role=user.role, action="login_success", resource_type="auth", ip_address=ip)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "mfa_enabled": user.mfa_enabled,
        },
    }


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "mfa_enabled": user.mfa_enabled,
        "last_login_at": user.last_login_at,
    }


@router.post("/mfa/setup")
def setup_mfa(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret = generate_totp_secret()
    user.mfa_secret_enc = encrypt_aes256(secret)
    user.mfa_enabled = False
    record_audit(db, actor=user.username, actor_role=user.role, action="mfa_setup_initiated", resource_type="auth", resource_id=user.id)
    db.commit()
    return {
        "secret": secret,
        "otpauth_uri": get_totp_uri(secret, user.username),
        "message": "Scan/import this secret in an authenticator app and verify with a 6-digit code to enable MFA.",
    }


@router.post("/mfa/verify")
def verify_enable_mfa(payload: MFACodeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.mfa_secret_enc:
        raise HTTPException(status_code=400, detail="Run /mfa/setup first.")
    secret = decrypt_aes256(user.mfa_secret_enc)
    if not verify_totp(secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid TOTP code.")
    user.mfa_enabled = True
    record_audit(db, actor=user.username, actor_role=user.role, action="mfa_enabled", resource_type="auth", resource_id=user.id)
    db.commit()
    return {"ok": True, "mfa_enabled": True}


@router.get("/users")
def list_users(_admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.created_at.asc()).all()
    return {
        "items": [
            {
                "id": u.id,
                "username": u.username,
                "full_name": u.full_name,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "mfa_enabled": u.mfa_enabled,
                "last_login_at": u.last_login_at,
            }
            for u in users
        ]
    }


@router.post("/register")
def register_user(payload: RegisterRequest, admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=409, detail="Username already exists.")
    if payload.role not in {"admin", "investigator", "reviewer", "viewer"}:
        raise HTTPException(status_code=400, detail="Invalid role.")
    user = User(
        username=payload.username,
        full_name=payload.full_name,
        email=payload.email,
        role=payload.role,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    record_audit(db, actor=admin.username, actor_role=admin.role, action="user_created", resource_type="user", details={"username": user.username, "role": user.role})
    db.commit()
    return {"id": user.id, "username": user.username, "role": user.role}
