# -*- coding: utf-8 -*-
"""
Sevenseed Hub - Auth Security, Password Hashing, JWT Tokens, & AES-256 BYOK Key Vault.
"""
import os
import base64
import hashlib
from datetime import datetime, timedelta
import bcrypt
import jwt
from cryptography.fernet import Fernet

import logging
import secrets as _secrets

_log = logging.getLogger("sevenseed.auth")

# JWT Configuration. There used to be a hard-coded fallback secret here, which
# meant anyone who read this file could mint a login token for any user when
# the env var was missing. Now a missing secret means a random one per boot:
# logins still work, they just reset when the server restarts.
JWT_SECRET = (os.getenv("JWT_SECRET") or os.getenv("AUTH_SECRET") or "").strip()
SECRET_IS_EPHEMERAL = not JWT_SECRET
if SECRET_IS_EPHEMERAL:
    JWT_SECRET = _secrets.token_urlsafe(48)
    _log.warning("JWT_SECRET is not set: using a random secret, so logins and saved "
                 "API keys stop working after every restart. Set JWT_SECRET and VAULT_KEY.")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# AES-256 Key Derivation for BYOK Encryption. VAULT_KEY is separate from the
# JWT secret so the login secret can be rotated without losing saved keys.
def _get_fernet_key() -> bytes:
    """Derive 32-byte url-safe base64 key from VAULT_KEY (or JWT_SECRET)."""
    material = (os.getenv("VAULT_KEY") or "").strip() or JWT_SECRET
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)

fernet = Fernet(_get_fernet_key())


def hash_password(password: str) -> str:
    """Hash password using bcrypt."""
    pw_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against bcrypt hash (with sha256 legacy fallback)."""
    if not hashed_password or not plain_password:
        return False
    
    # Try bcrypt first
    if hashed_password.startswith("$2b$") or hashed_password.startswith("$2a$"):
        try:
            return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
        except Exception:
            return False
            
    # Fallback legacy SHA-256
    legacy_hash = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
    return legacy_hash == hashed_password


def create_access_token(data: dict, expires_delta: timedelta = None) -> str:
    """Generate JWT Access Token."""
    to_encode = data.copy()
    now = datetime.utcnow()
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
    to_encode.update({"exp": expire, "iat": now})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    """Decode and validate JWT Access Token."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except Exception:
        return None


def encrypt_api_key(raw_key: str) -> str:
    """Encrypt sensitive BYOK key using Fernet AES-256."""
    if not raw_key:
        return ""
    encrypted_bytes = fernet.encrypt(raw_key.strip().encode("utf-8"))
    return encrypted_bytes.decode("utf-8")


def decrypt_api_key(encrypted_key: str) -> str:
    """Decrypt sensitive BYOK key using Fernet AES-256."""
    if not encrypted_key:
        return ""
    try:
        decrypted_bytes = fernet.decrypt(encrypted_key.encode("utf-8"))
        return decrypted_bytes.decode("utf-8")
    except Exception:
        return ""
