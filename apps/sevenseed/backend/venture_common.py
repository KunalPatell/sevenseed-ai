# -*- coding: utf-8 -*-
"""Small helpers shared by the hub's venture service routers (home repair, store, help desks).

* uid(request): the signed-in Sevenseed account id, or "" for a visitor.
* is_staff(request, *env): operators, by X-Admin-Key == ADMIN_KEY or a signed-in
  email listed in SEVENSEED_ADMIN_EMAILS or one of the venture env vars given.
* code(prefix): a short public reference such as AE-7KQ2XM (no 0/O/1/I).
"""
from __future__ import annotations

import hmac
import os
import re
import secrets
import time
from typing import Any

from fastapi import HTTPException, Request

DATA_URL = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)$")
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def code(prefix: str, n: int = 6) -> str:
    return f"{prefix}-" + "".join(secrets.choice(_ALPHABET) for _ in range(n))


def digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def clean(v: Any, n: int = 600) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def uid(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.startswith("Bearer ") else request.cookies.get("access_token", "")
    if not token:
        return ""
    try:
        from auth.security import decode_access_token
        p = decode_access_token(token)
        return str(p["sub"]) if p and p.get("sub") else ""
    except Exception:
        return ""


def user_email(user_id: str) -> str:
    try:
        from jobs_runner import _user_email
        return (_user_email(user_id) or "").lower()
    except Exception:
        return ""


def staff_emails(*env_names: str) -> set[str]:
    out: set[str] = set()
    for env in ("SEVENSEED_ADMIN_EMAILS",) + env_names:
        out |= {e.strip().lower() for e in os.environ.get(env, "").split(",") if e.strip()}
    return out


def is_staff(request: Request, *env_names: str) -> bool:
    key = os.environ.get("ADMIN_KEY", "").strip()
    if key and hmac.compare_digest(request.headers.get("x-admin-key", ""), key):
        return True
    u = uid(request)
    return bool(u) and user_email(u) in staff_emails(*env_names)


def require_staff(request: Request, *env_names: str, what: str = "this") -> None:
    if not is_staff(request, *env_names):
        raise HTTPException(403, f"Only the team running {what} can do this.")


def check_photos(photos: list, max_n: int = 3, max_chars: int = 600_000) -> list[str]:
    out = [p for p in (photos or [])[:max_n] if isinstance(p, str)]
    for p in out:
        if len(p) > max_chars or not DATA_URL.match(p):
            raise HTTPException(400, "Each photo must be a JPEG/PNG/WEBP under about 450 KB (the page shrinks them).")
    return out


def notify_owner(owner_uid: str, title: str, body: str, *, app: str, link: str) -> None:
    if not owner_uid:
        return
    try:
        from sevenseed_common import notifications
        notifications.notify(owner_uid, title, body, app=app, link=link)
    except Exception:
        pass


def notify_staff(subject: str, text: str, *env_names: str) -> None:
    try:
        from sevenseed_common import notifications
        notifications.notify_staff(subject, text, env_names=tuple(env_names))
    except Exception:
        pass
