# -*- coding: utf-8 -*-
"""
Sevenseed — Configuration Settings.
"""
from __future__ import annotations
import os
from pathlib import Path

# Paths
HERE = Path(__file__).resolve().parent.parent
_static_candidates = [HERE / "static", HERE.parent / "frontend" / "out"]
STATIC_DIR = next((p for p in _static_candidates if p.exists()), _static_candidates[0])
DB_PATH = os.environ.get("DB_PATH", str(HERE / "db.sqlite3"))

# CORS origins. The hub is served same-origin, so browsers only need CORS for
# local dev servers and any explicitly configured front end. Never default to "*".
# Set ALLOWED_ORIGINS (comma-separated) to add more, e.g. a custom domain.
_DEV_ORIGINS = [
    f"http://{host}:{port}"
    for host in ("localhost", "127.0.0.1")
    for port in (3000, 8000, 8001, 8080)
]


def _origins() -> list[str]:
    extra = [o.strip().rstrip("/") for o in os.environ.get("ALLOWED_ORIGINS", "").split(",")]
    render_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    found = _DEV_ORIGINS + [o for o in extra if o] + ([render_url] if render_url else [])
    # A wildcard in the env var would silently re-open CORS to every site.
    return list(dict.fromkeys(o for o in found if o != "*"))


ALLOWED_ORIGINS = _origins()

def active_provider() -> str:
    if os.environ.get("GROQ_API_KEY", "").strip():
        return f"Groq ({os.environ.get('GROQ_MODEL', 'llama-3.3-70b-versatile')})"
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "Google Gemini 1.5 Flash"
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return "OpenAI GPT-4o-mini"
    return "offline"
