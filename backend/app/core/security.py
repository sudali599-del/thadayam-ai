from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from jose import JWTError, jwt

from app.core.config import get_settings

settings = get_settings()

# Stable AES-256 key derived from master key using SHA-256
_AES_KEY = hashlib.sha256(settings.encryption_master_key.encode("utf-8")).digest()


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt_val = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_val.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt_val}${base64.b64encode(dk).decode('ascii')}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_val, b64_hash = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        candidate = hash_password(plain_password, salt=salt_val)
        return hmac.compare_digest(candidate, stored_hash)
    except Exception:
        return False


def encrypt_aes256(plaintext: str) -> str:
    """Encrypt sensitive credentials or PII using AES-256-GCM."""
    if not plaintext:
        return ""
    aesgcm = AESGCM(_AES_KEY)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ct).decode("ascii")


def decrypt_aes256(ciphertext_b64: str) -> str:
    if not ciphertext_b64:
        return ""
    raw = base64.b64decode(ciphertext_b64.encode("ascii"))
    nonce, ct = raw[:12], raw[12:]
    aesgcm = AESGCM(_AES_KEY)
    return aesgcm.decrypt(nonce, ct, None).decode("utf-8")


def encrypt_json(data: Dict[str, Any]) -> str:
    return encrypt_aes256(json.dumps(data, sort_keys=True))


def decrypt_json(ciphertext_b64: str) -> Dict[str, Any]:
    if not ciphertext_b64:
        return {}
    try:
        return json.loads(decrypt_aes256(ciphertext_b64))
    except Exception:
        return {}


def sha256_text(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_access_token(subject: str, role: str, extra: Optional[Dict[str, Any]] = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None


# Pure-Python RFC 6238 TOTP for optional MFA
def generate_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def _totp_at(secret: str, for_time: Optional[int] = None, step: int = 30, digits: int = 6) -> str:
    t = int(for_time if for_time is not None else time.time()) // step
    padded = secret.upper() + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack(">Q", t)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return str(code).zfill(digits)


def verify_totp(secret: str, code: str, window: int = 1) -> bool:
    if not secret or not code or not code.isdigit():
        return False
    now = int(time.time())
    for delta in range(-window, window + 1):
        if hmac.compare_digest(_totp_at(secret, now + delta * 30), code):
            return True
    return False


def get_totp_uri(secret: str, username: str, issuer: str = "Thadayam AI") -> str:
    return f"otpauth://totp/{issuer}:{username}?secret={secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30"


ROLE_HIERARCHY = {
    "admin": {"admin", "investigator", "reviewer", "viewer"},
    "investigator": {"investigator", "reviewer", "viewer"},
    "reviewer": {"reviewer", "viewer"},
    "viewer": {"viewer"},
}


def has_role(user_role: str, required_role: str) -> bool:
    return required_role in ROLE_HIERARCHY.get(user_role, set())
