# -*- coding: utf-8 -*-
"""The signed-in user's saved AI keys, for use on their own requests.

Keys are saved encrypted (auth/security.py) from the /account/ page. When the
same user then uses any Sevenseed tool, the hub looks their keys up here and
passes them on as the usual X-<Provider>-API-Key headers, so they don't have
to paste a key into every venture.
"""
from __future__ import annotations

from typing import Dict, Optional

from fastapi import Request

HEADER_FOR = {
    "groq": "X-Groq-API-Key",
    "gemini": "X-Gemini-API-Key",
    "openai": "X-OpenAI-API-Key",
    "anthropic": "X-Anthropic-API-Key",
    "mistral": "X-Mistral-API-Key",
    "openrouter": "X-OpenRouter-API-Key",
    "cohere": "X-Cohere-API-Key",
}


def request_token(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.startswith("Bearer ") else ""
    return token or request.cookies.get("access_token", "").strip()


def keys_for_request(request: Request) -> Dict[str, str]:
    """{provider: plaintext key} for the signed-in user's workspace, or {}."""
    token = request_token(request)
    if not token:
        return {}
    try:
        from auth.security import decode_access_token, decrypt_api_key
        from db.db import SessionLocal
        from db.models import UserAPIKey, Workspace

        payload = decode_access_token(token)
        if not payload or "sub" not in payload:
            return {}
        db = SessionLocal()
        try:
            ws: Optional[Workspace] = None
            if payload.get("workspace_id"):
                ws = db.query(Workspace).filter(Workspace.id == payload["workspace_id"]).first()
            if ws is None:
                ws = db.query(Workspace).filter(Workspace.owner_id == payload["sub"]).first()
            if ws is None:
                return {}
            out: Dict[str, str] = {}
            for rec in db.query(UserAPIKey).filter(UserAPIKey.workspace_id == ws.id, UserAPIKey.is_valid == True).all():  # noqa: E712
                key = decrypt_api_key(rec.encrypted_key)
                if key:
                    out[rec.provider] = key
            return out
        finally:
            db.close()
    except Exception as exc:  # never break a request over the vault
        print(f"[vault] lookup skipped: {type(exc).__name__}")
        return {}
