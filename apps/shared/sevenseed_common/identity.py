# -*- coding: utf-8 -*-
"""One Sevenseed account across every venture.

The hub checks the visitor's Sevenseed login (JWT in the Authorization header
or the ``access_token`` cookie). When it proxies a request to a venture it adds
``X-Sevenseed-User``: a small signed statement of who the user is. Ventures
call ``current_user(request)`` to read it.

The header is HMAC-signed with ``SEVENSEED_INTERNAL_SECRET``, which the hub
puts in every venture's environment when it starts them, and the hub always
deletes any copy of the header a browser sent. A visitor can therefore never
claim to be someone else, even by calling a venture's port directly.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Optional

HEADER = "X-Sevenseed-User"
_ENV = "SEVENSEED_INTERNAL_SECRET"
_TTL_SECONDS = 300


def ensure_secret() -> str:
    """Hub only: make sure a signing secret exists before ventures start."""
    s = os.environ.get(_ENV, "").strip()
    if not s:
        s = secrets.token_urlsafe(48)
        os.environ[_ENV] = s  # inherited by child processes
    return s


def _secret() -> bytes:
    s = os.environ.get(_ENV, "").strip()
    return s.encode() if s else b""


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign(user: dict[str, Any]) -> str:
    """Hub only: build the header value for one user."""
    key = _secret()
    if not key:
        raise RuntimeError(f"{_ENV} is not set")
    body = {
        "uid": str(user["uid"]),
        "email": user.get("email") or "",
        "name": user.get("name") or "",
        "ws": user.get("ws") or "",
        "plan": user.get("plan") or "FREE_BYOK",
        "exp": int(time.time()) + _TTL_SECONDS,
    }
    payload = _b64(json.dumps(body, separators=(",", ":")).encode())
    mac = _b64(hmac.new(key, payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{mac}"


def verify(value: Optional[str]) -> Optional[dict[str, Any]]:
    key = _secret()
    if not value or not key or "." not in value:
        return None
    payload, mac = value.rsplit(".", 1)
    good = _b64(hmac.new(key, payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(good, mac):
        return None
    try:
        data = json.loads(_unb64(payload))
    except Exception:
        return None
    if int(data.get("exp", 0)) < time.time():
        return None
    return data


def current_user(request) -> Optional[dict[str, Any]]:
    """Venture side: the signed-in Sevenseed user, or None for a visitor."""
    return verify(request.headers.get(HEADER))


def is_staff(request, *env_names: str) -> bool:
    """True for the operators of this deployment.

    Staff are signed-in Sevenseed accounts whose email is listed in
    SEVENSEED_ADMIN_EMAILS (or any extra env var named, comma-separated), or a
    request carrying X-Admin-Key equal to ADMIN_KEY.
    """
    key = os.environ.get("ADMIN_KEY", "").strip()
    if key and hmac.compare_digest(request.headers.get("x-admin-key", ""), key):
        return True
    user = current_user(request)
    email = ((user or {}).get("email") or "").strip().lower()
    if not email:
        return False
    allowed = set()
    for name in ("SEVENSEED_ADMIN_EMAILS",) + env_names:
        allowed |= {e.strip().lower() for e in os.environ.get(name, "").split(",") if e.strip()}
    return email in allowed


def require_staff(request) -> None:
    """FastAPI dependency body: 403 unless is_staff(). Use as Depends(staff_dep)."""
    if not is_staff(request):
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Only the operators of this workspace can do this.")
