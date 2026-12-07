# -*- coding: utf-8 -*-
"""
Sevenforce — Shared Brain AI Memory, 10-Employee Orchestration, Owl Handoff Chains & Company Intel.

Implements the core reference mechanics from Sintra.ai (Brain AI shared business memory +
specialized role helpers + proactive routines) and AutomationOwl (company/URL intelligence +
multi-step automation handoffs + human-in-the-loop approval gates), 100% free via BYOK.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import ipaddress
import json
import math
import os
import re
import secrets
import socket
import sqlite3
import uuid
from collections import Counter
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import requests
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

_HERE = os.path.dirname(os.path.abspath(__file__))
try:
    from app import config as _cfg
    DB_PATH = _cfg.DB_PATH
except Exception:  # pragma: no cover
    DB_PATH = os.path.join(_HERE, "db.sqlite3")

router = APIRouter(prefix="/api/brain", tags=["Brain AI & Workforce"])

# Complete roster unifying backend 10 employees + Sintra/frontend role aliases
EMPLOYEES: Dict[str, Dict[str, str]] = {
    "maya": {"name": "Maya", "role": "Growth AI — Content & SEO Strategist", "suite": "Growth AI", "specialty": "Brand copy, SEO topics, viral hooks, long-form articles, marketing teardowns"},
    "vibe": {"name": "Vibe", "role": "Growth AI — Social Media & Brand Autopilot", "suite": "Growth AI", "specialty": "LinkedIn/X/Instagram posts, content calendars, carousel scripts, direct publishing"},
    "wave": {"name": "Wave", "role": "Growth AI — Outbound, WhatsApp & Support", "suite": "Growth AI", "specialty": "Cold email drips, ICP scoring, WhatsApp Cloud API & Telegram broadcasts, support triage"},
    "nova": {"name": "Nova", "role": "Agency AI — Product Docs & QA Architect", "suite": "Agency AI", "specialty": "PRDs, BRDs, proposals, Gherkin acceptance criteria, test cases"},
    "echo": {"name": "Echo", "role": "Agency AI — Meeting & Knowledge Analyst", "suite": "Agency AI", "specialty": "Transcript summarization, decision logs, owner-tagged action items"},
    "scout": {"name": "Scout", "role": "Agency AI — Technical Recruiter & Coach", "suite": "Agency AI", "specialty": "Interview rubrics, resume-JD anti-stuffing checks, candidate evaluation"},
    "sage": {"name": "Sage", "role": "Agency AI — Data, SQL & Finance Analyst", "suite": "Agency AI", "specialty": "PostgreSQL/SQLite analytics queries, cohort retention, LTV/CAC unit economics"},
    "atlas": {"name": "Atlas", "role": "Game & Product AI — Systems Designer", "suite": "Game & Product AI", "specialty": "Core loops, progression economics, difficulty balancing, UX heuristics"},
    "pixel": {"name": "Pixel", "role": "Creative AI — Visual & Ad Art Director", "suite": "Game & Product AI", "specialty": "Product photography briefs, image prompts, ad creative storyboards"},
    "forge": {"name": "Forge", "role": "Engineering AI — Full-Stack & 3D Tech Lead", "suite": "Game & Product AI", "specialty": "FastAPI endpoints, TypeScript UI, security audits, 3D/shader specs"},
}

EMPLOYEE_ALIASES = {
    "ava": "maya",
    "liam": "wave",
    "noah": "scout",
    "ethan": "nova",
    "leo": "forge",
    "commet": "vibe",
    "dexter": "sage",
    "soshie": "vibe",
    "buddy": "maya",
    "cassie": "wave",
    "penn": "maya",
}

BUILTIN_RECIPES: List[Dict[str, str]] = [
    {"id": "linkedin_hooks", "title": "5 Viral LinkedIn Hooks", "category": "social", "employee": "vibe", "prompt": "Write 5 contrarian LinkedIn hooks and short posts tailored to our ICP and negative constraints."},
    {"id": "cold_email_drip", "title": "3-Touch Cold Outbound Drip", "category": "sales", "employee": "wave", "prompt": "Draft a 3-email cold outreach sequence (Hook, Proof, Breakup) for our ICP with clear CTA."},
    {"id": "seo_content_brief", "title": "SEO Pillar Brief & Outline", "category": "social", "employee": "maya", "prompt": "Create a high-intent SEO content brief with H2/H3 structure and target search intents."},
    {"id": "ugc_video_ad", "title": "30s Product Video Ad Script", "category": "creative", "employee": "pixel", "prompt": "Write a 30-second vertical UGC/founder video ad script with 3-second visual hook, demo, and CTA."},
    {"id": "product_photo_brief", "title": "E-Com Studio Photo Direction", "category": "ecom", "employee": "pixel", "prompt": "Create 4 commercial product photography concepts (hero, lifestyle, detail, comparison) for our offer."},
    {"id": "landing_teardown", "title": "Conversion & Copy Teardown", "category": "ecom", "employee": "maya", "prompt": "Audit our value proposition and write Before/After hero headline, subhead, and 3 benefit bullets."},
    {"id": "cohort_sql", "title": "PostgreSQL Retention & LTV SQL", "category": "dev", "employee": "sage", "prompt": "Write a PostgreSQL CTE query calculating monthly cohort retention percentage and cumulative revenue."},
    {"id": "fastapi_endpoint", "title": "FastAPI Rate-Limited Endpoint", "category": "dev", "employee": "forge", "prompt": "Design and write a production FastAPI endpoint with Pydantic validation, rate limiting, and error handling."},
    {"id": "prd_spec", "title": "Product Requirements Spec (PRD)", "category": "dev", "employee": "nova", "prompt": "Draft a crisp PRD with user stories, API contract, edge cases, and verification tests."},
    {"id": "support_macro", "title": "Support Triage & Escalation Play", "category": "sales", "employee": "wave", "prompt": "Draft polite, accurate customer support macros grounded only in our Brain AI knowledge base, plus escalation triggers."},
    {"id": "hiring_scorecard", "title": "5-Pillar Technical Rubric", "category": "sales", "employee": "scout", "prompt": "Create a structured 5-pillar interview scorecard with scoring anchors (1-5) for a key team hire."},
    {"id": "pricing_audit", "title": "Pricing & Offer Positioning", "category": "ecom", "employee": "atlas", "prompt": "Analyze our pricing and propose 3 clear packaging tiers with risk-reversal guarantees."},
]


def _c() -> sqlite3.Connection:
    # Postgres when DATABASE_URL is set (survives redeploys), else SQLite.
    try:
        from app.storage import connect
    except Exception:  # pragma: no cover - imported outside the backend dir
        con = sqlite3.connect(DB_PATH, timeout=15)
        con.row_factory = sqlite3.Row
        return con
    return connect(DB_PATH)


def _init() -> None:
    with _c() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS brain_workspaces(
            id TEXT PRIMARY KEY,
            secret_hash TEXT,
            company TEXT DEFAULT 'Sevenseed AI Venture',
            website TEXT DEFAULT '',
            value_prop TEXT DEFAULT '',
            icp TEXT DEFAULT '',
            tone TEXT DEFAULT 'Bold & Clear',
            constraints TEXT DEFAULT '',
            offers TEXT DEFAULT '',
            created_at TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS brain_docs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ws_id TEXT,
            title TEXT,
            source TEXT,
            chars INTEGER,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS brain_chunks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ws_id TEXT,
            doc_id INTEGER,
            text TEXT
        );
        CREATE TABLE IF NOT EXISTS brain_automations(
            id TEXT PRIMARY KEY,
            ws_id TEXT,
            name TEXT,
            trigger_type TEXT DEFAULT 'manual',
            steps_json TEXT,
            requires_approval INTEGER DEFAULT 1,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS brain_runs(
            id TEXT PRIMARY KEY,
            ws_id TEXT,
            kind TEXT,
            employee TEXT,
            prompt TEXT,
            output_text TEXT,
            mode TEXT,
            context_used_json TEXT DEFAULT '[]',
            status TEXT DEFAULT 'completed',
            approved_by TEXT DEFAULT '',
            created_at TEXT
        );
        """)
    # Run records and triggers (added later; ALTER is a no-op once the column exists).
    for table, col, decl in (
        ("brain_runs", "trigger", "TEXT DEFAULT 'manual'"), ("brain_runs", "automation_id", "TEXT DEFAULT ''"),
        ("brain_runs", "event_key", "TEXT"), ("brain_runs", "error", "TEXT DEFAULT ''"),
        ("brain_runs", "steps_json", "TEXT DEFAULT '[]'"), ("brain_runs", "plan_json", "TEXT DEFAULT '[]'"),
        ("brain_runs", "require_approval", "INTEGER DEFAULT 0"), ("brain_runs", "decided_at", "TEXT DEFAULT ''"),
        ("brain_automations", "enabled", "INTEGER DEFAULT 1"), ("brain_automations", "every_hours", "INTEGER DEFAULT 0"),
        ("brain_automations", "at_time", "TEXT DEFAULT ''"), ("brain_automations", "tz_offset_min", "INTEGER DEFAULT 330"),
        ("brain_automations", "next_run_at", "TEXT DEFAULT ''"), ("brain_automations", "job_id", "INTEGER DEFAULT 0"),
        ("brain_automations", "hook_secret", "TEXT DEFAULT ''"), ("brain_automations", "goal", "TEXT DEFAULT ''"),
    ):
        try:
            with _c() as con:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
        except Exception:
            pass
    try:
        with _c() as con:
            con.execute("CREATE UNIQUE INDEX IF NOT EXISTS brain_runs_event ON brain_runs(automation_id, event_key)")
    except Exception:
        pass


_init()


def _now() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _hash(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _is_public_url(url: str) -> bool:
    try:
        u = urlparse(url.strip())
    except Exception:
        return False
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    host = u.hostname.lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith((".local", ".internal")):
        return False
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
    except Exception:
        return False
    return True


def _resolve_employee(name: str) -> Dict[str, str]:
    key = (name or "maya").strip().lower()
    key = EMPLOYEE_ALIASES.get(key, key)
    return EMPLOYEES.get(key, EMPLOYEES["maya"])


def _get_private_workspace(ws_header: Optional[str], ws_id_hint: Optional[str] = None) -> sqlite3.Row:
    if not ws_header or "." not in ws_header:
        raise HTTPException(401, "Create or reconnect a private Brain AI workspace.")
    workspace_id, secret = ws_header.split(".", 1)
    if ws_id_hint and ws_id_hint != workspace_id:
        raise HTTPException(401, "Invalid Brain AI workspace credential.")
    with _c() as con:
        row = con.execute("SELECT * FROM brain_workspaces WHERE id=?", (workspace_id,)).fetchone()
    if not row or not row["secret_hash"] or not hmac.compare_digest(row["secret_hash"], _hash(secret)):
        raise HTTPException(401, "Invalid Brain AI workspace credential.")
    return row


def _chunk_text(text: str, chunk_size: int = 500) -> List[str]:
    cleaned = re.sub(r"\s+", " ", (text or "")).strip()
    if not cleaned:
        return []
    words = cleaned.split(" ")
    chunks, cur, cur_len = [], [], 0
    for w in words:
        if cur_len + len(w) + 1 > chunk_size and cur:
            chunks.append(" ".join(cur))
            cur, cur_len = [w], len(w)
        else:
            cur.append(w)
            cur_len += len(w) + 1
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def _bm25_retrieve(ws_id: str, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
    with _c() as con:
        rows = con.execute(
            "SELECT c.id, c.text, d.title, d.source FROM brain_chunks c "
            "LEFT JOIN brain_docs d ON d.id = c.doc_id WHERE c.ws_id=?",
            (ws_id,),
        ).fetchall()
    if not rows:
        return []

    q_toks = re.findall(r"[a-z0-9]+", (query or "").lower())
    if not q_toks:
        return [{"title": r["title"], "source": r["source"], "text": r["text"], "score": 0.1} for r in rows[:top_k]]

    docs_toks = [re.findall(r"[a-z0-9]+", r["text"].lower()) for r in rows]
    avgdl = sum(len(d) for d in docs_toks) / max(1, len(docs_toks))
    N = len(docs_toks)
    df: Counter = Counter()
    for d in docs_toks:
        for t in set(d):
            df[t] += 1

    scored = []
    k1, b = 1.5, 0.75
    for idx, r in enumerate(rows):
        d = docs_toks[idx]
        tf = Counter(d)
        score = 0.0
        for qt in q_toks:
            if qt not in tf:
                continue
            idf = math.log((N - df[qt] + 0.5) / (df[qt] + 0.5) + 1.0)
            freq = tf[qt]
            score += idf * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * len(d) / max(1.0, avgdl)))
        if score > 0:
            scored.append({"title": r["title"] or "Brain Note", "source": r["source"] or "manual", "text": r["text"], "score": round(score, 3)})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k] if scored else [{"title": r["title"] or "Brain Note", "source": r["source"] or "manual", "text": r["text"], "score": 0.0} for r in rows[:min(2, top_k)]]


def _call_byok_llm(request: Request, system_prompt: str, user_prompt: str, temperature: float = 0.45, max_tokens: int = 1200) -> Optional[Dict[str, Any]]:
    h = request.headers
    candidates = [
        ("groq", h.get("x-groq-api-key", "").strip()),
        ("gemini", h.get("x-gemini-api-key", "").strip()),
        ("openai", h.get("x-openai-api-key", "").strip()),
        ("anthropic", h.get("x-anthropic-api-key", "").strip()),
        ("mistral", h.get("x-mistral-api-key", "").strip()),
        ("openrouter", h.get("x-openrouter-api-key", "").strip()),
    ]
    user_cands = [(p, k) for p, k in candidates if k]
    is_byok = bool(user_cands)
    if not user_cands:
        env_map = [
            ("groq", "GROQ_API_KEY"),
            ("gemini", "GEMINI_API_KEY"),
            ("mistral", "MISTRAL_API_KEY"),
            ("openai", "OPENAI_API_KEY"),
            ("openrouter", "OPENROUTER_API_KEY"),
        ]
        user_cands = [(p, os.environ[e].strip()) for p, e in env_map if os.environ.get(e, "").strip()]
        max_tokens = min(max_tokens, 800)

    for prov, key in user_cands:
        try:
            if prov == "gemini":
                model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    params={"key": key},
                    json={
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
                    },
                    timeout=35,
                )
                r.raise_for_status()
                txt = (r.json()["candidates"][0]["content"]["parts"][0].get("text") or "").strip()
                if txt:
                    return {"text": txt, "provider": prov, "byok": is_byok}
            elif prov == "anthropic":
                r = requests.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                    json={"model": "claude-3-5-sonnet-latest", "max_tokens": max_tokens, "temperature": min(1.0, temperature), "system": system_prompt, "messages": [{"role": "user", "content": user_prompt}]},
                    timeout=35,
                )
                r.raise_for_status()
                txt = "\n".join(p.get("text", "") for p in r.json().get("content", []) if isinstance(p, dict)).strip()
                if txt:
                    return {"text": txt, "provider": prov, "byok": is_byok}
            else:
                urls = {
                    "groq": ("https://api.groq.com/openai/v1/chat/completions", os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile") if is_byok else os.environ.get("GROQ_DEMO_MODEL", "llama-3.1-8b-instant")),
                    "openai": ("https://api.openai.com/v1/chat/completions", os.environ.get("OPENAI_MODEL", "gpt-4o-mini")),
                    "mistral": ("https://api.mistral.ai/v1/chat/completions", os.environ.get("MISTRAL_MODEL", "mistral-small-latest")),
                    "openrouter": ("https://openrouter.ai/api/v1/chat/completions", os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free")),
                }
                url, model = urls[prov]
                body: Dict[str, Any] = {
                    "model": model,
                    "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                if prov == "groq" and "gpt-oss" in model:
                    body.update(reasoning_effort="low", include_reasoning=False)
                r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=35)
                r.raise_for_status()
                txt = (r.json()["choices"][0]["message"].get("content") or "").strip()
                if txt:
                    return {"text": txt, "provider": prov, "byok": is_byok}
        except Exception:
            continue
    return None


def _offline_employee_brief(emp: Dict[str, str], ws: sqlite3.Row, task: str, chunks: List[Dict[str, Any]]) -> str:
    ctx_lines = "\n".join(f"- [{c['title']}]: {c['text'][:220]}" for c in chunks) if chunks else "- No extra knowledge docs uploaded yet; using Brain DNA only."
    return (
        f"### {emp['name']} ({emp['role']}) — Offline Brain-Grounded Draft\n"
        f"**Note:** No live LLM API key was provided, so this structured brief was built from your Brain AI context without external inference. "
        f"Connect a free Groq/Gemini key in `/byok.html` for full AI generation.\n\n"
        f"**Target Venture:** {ws['company']}\n"
        f"**Value Proposition:** {ws['value_prop'] or 'Not set yet'}\n"
        f"**Target ICP:** {ws['icp'] or 'Not set yet'}\n"
        f"**Tone & Constraints:** {ws['tone']} · Rules: {ws['constraints'] or 'None specified'}\n"
        f"**Objective Received:** {task}\n\n"
        f"**Retrieved Brain AI Knowledge ({len(chunks)} chunks):**\n{ctx_lines}\n\n"
        f"**Actionable Next Draft ({emp['specialty']}):**\n"
        f"1. Anchor the opening directly around '{ws['value_prop'][:90] or task[:90]}' aimed at {ws['icp'] or 'your buyers'}.\n"
        f"2. Enforce constraint: {ws['constraints'] or 'Keep language concise and backed by real metrics'}.\n"
        f"3. Review and approve before sending or publishing externally."
    )


# ── Workspace & Brain Memory Endpoints ───────────────────────────────────────

class WorkspaceCreateReq(BaseModel):
    company: str = "Sevenseed Venture"
    website: str = ""
    value_prop: str = ""
    icp: str = ""
    tone: str = "Bold & Clear"
    constraints: str = ""
    offers: str = ""


class BrainUpdateReq(BaseModel):
    company: Optional[str] = None
    website: Optional[str] = None
    value_prop: Optional[str] = None
    icp: Optional[str] = None
    tone: Optional[str] = None
    constraints: Optional[str] = None
    offers: Optional[str] = None


class BrainDocReq(BaseModel):
    title: str
    content: str = ""
    url: str = ""


class BrainRunReq(BaseModel):
    employee: str = "maya"
    recipe_id: str = ""
    prompt: str = ""
    workspace_id: str = ""
    require_approval: bool = False


class ChainStep(BaseModel):
    employee: str
    instruction: str


class ChainReq(BaseModel):
    goal: str
    steps: List[ChainStep] = []
    workspace_id: str = ""
    require_approval: bool = True


class AutomationReq(BaseModel):
    name: str
    trigger_type: str = "manual"
    steps: List[Dict[str, str]]
    requires_approval: bool = True
    goal: str = ""


class CompanyIntelReq(BaseModel):
    company_or_url: str


@router.get("/roster")
def brain_roster():
    return {
        "status": "ok",
        "employees": list(EMPLOYEES.values()),
        "recipes": BUILTIN_RECIPES,
    }


@router.post("/workspace")
def create_brain_workspace(req: WorkspaceCreateReq):
    wid = "br_" + uuid.uuid4().hex[:10]
    secret = secrets.token_urlsafe(24)
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO brain_workspaces(id,secret_hash,company,website,value_prop,icp,tone,constraints,offers,created_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (wid, _hash(secret), req.company[:140], req.website[:260], req.value_prop[:1200],
             req.icp[:400], req.tone[:80], req.constraints[:1000], req.offers[:1000], now, now),
        )
    return {"status": "ok", "workspace_id": wid, "credential": f"{wid}.{secret}", "company": req.company}


@router.get("/context")
def get_brain_context(x_sf_workspace: Optional[str] = Header(default=None), workspace_id: Optional[str] = None):
    if not x_sf_workspace and workspace_id in {None, "default_public"}:
        return {
            "status": "ok",
            "workspace_id": "default_public",
            "read_only": True,
            "dna": {
                "company": "Sevenseed AI Studio",
                "value_prop": "Free software that works with your own API keys.",
                "icp": "Founders, engineers, students and small businesses",
                "tone": "Clear & Direct",
                "constraints": "Use sourced information and state gaps.",
            },
            "docs": [],
            "recent_runs": [],
            "automations": [],
        }
    ws = _get_private_workspace(x_sf_workspace, workspace_id)
    with _c() as con:
        docs = [dict(r) for r in con.execute("SELECT id,title,source,chars,created_at FROM brain_docs WHERE ws_id=? ORDER BY id DESC", (ws["id"],)).fetchall()]
        runs = [dict(r) for r in con.execute("SELECT id,kind,employee,prompt,mode,status,approved_by,created_at FROM brain_runs WHERE ws_id=? ORDER BY created_at DESC LIMIT 20", (ws["id"],)).fetchall()]
        autos = [dict(r) for r in con.execute("SELECT id,name,trigger_type,steps_json,requires_approval,created_at FROM brain_automations WHERE ws_id=? ORDER BY created_at DESC", (ws["id"],)).fetchall()]
    return {
        "status": "ok",
        "workspace_id": ws["id"],
        "dna": {
            "company": ws["company"],
            "website": ws["website"],
            "value_prop": ws["value_prop"],
            "icp": ws["icp"],
            "tone": ws["tone"],
            "constraints": ws["constraints"],
            "offers": ws["offers"],
            "updated_at": ws["updated_at"],
        },
        "docs": docs,
        "recent_runs": runs,
        "automations": [{**a, "steps": json.loads(a["steps_json"] or "[]")} for a in autos],
    }


@router.put("/context")
def update_brain_context(req: BrainUpdateReq, x_sf_workspace: Optional[str] = Header(default=None), workspace_id: Optional[str] = None):
    ws = _get_private_workspace(x_sf_workspace, workspace_id)
    now = _now()
    fields = {k: v for k, v in req.model_dump().items() if v is not None}
    if fields:
        cols = ", ".join(f"{k}=?" for k in fields) + ", updated_at=?"
        vals = [str(fields[k])[:1200] for k in fields] + [now, ws["id"]]
        with _c() as con:
            con.execute(f"UPDATE brain_workspaces SET {cols} WHERE id=?", vals)
    return {"status": "ok", "workspace_id": ws["id"], "updated_at": now}


@router.post("/docs")
def add_brain_doc(req: BrainDocReq, x_sf_workspace: Optional[str] = Header(default=None), workspace_id: Optional[str] = None):
    ws = _get_private_workspace(x_sf_workspace, workspace_id)
    text = (req.content or "").strip()
    source = "manual"
    if req.url.strip():
        u = req.url.strip()
        if not _is_public_url(u):
            raise HTTPException(400, "URL must be a valid public http(s) URL (private/internal networks are blocked).")
        try:
            r = requests.get(u, headers={"User-Agent": "Sevenforce-BrainAI/1.0"}, timeout=10)
            r.raise_for_status()
            raw_html = r.text[:150000]
            clean = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
            clean = re.sub(r"<[^>]+>", " ", clean)
            text = re.sub(r"\s+", " ", clean).strip()[:12000]
            source = u
        except Exception as exc:
            raise HTTPException(502, f"Could not fetch URL: {type(exc).__name__}")

    if not text:
        raise HTTPException(400, "Provide either document text content or a public URL.")
    chunks = _chunk_text(text)
    now = _now()
    with _c() as con:
        cur = con.execute(
            "INSERT INTO brain_docs(ws_id,title,source,chars,created_at) VALUES(?,?,?,?,?)",
            (ws["id"], (req.title or "Brain Knowledge")[:140], source, len(text), now),
        )
        doc_id = cur.lastrowid
        for ch in chunks:
            con.execute("INSERT INTO brain_chunks(ws_id,doc_id,text) VALUES(?,?,?)", (ws["id"], doc_id, ch))
    return {"status": "ok", "doc_id": doc_id, "chunks_indexed": len(chunks), "chars": len(text), "source": source}


@router.delete("/docs/{doc_id}")
def delete_brain_doc(doc_id: int, x_sf_workspace: Optional[str] = Header(default=None), workspace_id: Optional[str] = None):
    ws = _get_private_workspace(x_sf_workspace, workspace_id)
    with _c() as con:
        con.execute("DELETE FROM brain_chunks WHERE doc_id=? AND ws_id=?", (doc_id, ws["id"]))
        cur = con.execute("DELETE FROM brain_docs WHERE id=? AND ws_id=?", (doc_id, ws["id"]))
    if cur.rowcount == 0:
        raise HTTPException(404, "Document not found.")
    return {"status": "ok", "deleted": doc_id}


@router.post("/run")
def run_brain_employee(req: BrainRunReq, request: Request, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _get_private_workspace(x_sf_workspace, req.workspace_id or None)
    recipe = next((r for r in BUILTIN_RECIPES if r["id"] == req.recipe_id), None)
    emp = _resolve_employee(req.employee or (recipe["employee"] if recipe else "maya"))
    task = req.prompt.strip() or (recipe["prompt"] if recipe else "")
    if not task:
        raise HTTPException(400, "prompt or recipe_id is required.")

    chunks = _bm25_retrieve(ws["id"], task, top_k=4)
    ctx_block = "\n".join(f"- [{c['title']}]: {c['text']}" for c in chunks)
    system_prompt = (
        f"You are {emp['name']}, {emp['role']} at Sevenforce.\n"
        f"Specialties: {emp['specialty']}.\n"
        f"Shared Brain AI Context:\n"
        f"- Company: {ws['company']}\n"
        f"- Website: {ws['website'] or 'N/A'}\n"
        f"- Value Proposition: {ws['value_prop']}\n"
        f"- Target ICP: {ws['icp']}\n"
        f"- Brand Tone: {ws['tone']}\n"
        f"- Negative Constraints (STRICT): {ws['constraints'] or 'None'}\n"
        f"- Offers: {ws['offers'] or 'N/A'}\n\n"
        f"Retrieved Brain Knowledge:\n{ctx_block or '(none uploaded yet)'}\n\n"
        "Deliver concrete, ready-to-use work specific to the user's objective and company DNA. Do not invent facts or metrics not in the context."
    )

    ai_res = _call_byok_llm(request, system_prompt, task, temperature=0.45, max_tokens=1300)
    if ai_res:
        output_text = ai_res["text"]
        mode = f"ai:{ai_res['provider']}" + (":byok" if ai_res["byok"] else ":shared")
    else:
        output_text = _offline_employee_brief(emp, ws, task, chunks)
        mode = "offline_brain_grounded"

    run_id = "run_" + uuid.uuid4().hex[:10]
    status = "awaiting_approval" if req.require_approval else "completed"
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO brain_runs(id,ws_id,kind,employee,prompt,output_text,mode,context_used_json,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (run_id, ws["id"], recipe["id"] if recipe else "employee_task", emp["name"], task[:600], output_text, mode, json.dumps(chunks), status, now),
        )
    return {
        "status": status,
        "run_id": run_id,
        "employee": emp,
        "mode": mode,
        "brain_company": ws["company"],
        "retrieved_chunks": chunks,
        "output": output_text,
        "requires_approval": req.require_approval,
    }


@router.post("/chain")
def run_owl_handoff_chain(req: ChainReq, request: Request, x_sf_workspace: Optional[str] = Header(default=None)):
    """Owl Chief-of-Staff multi-employee handoff chain: each employee builds on the previous employee's output."""
    ws = _get_private_workspace(x_sf_workspace, req.workspace_id or None)
    return execute_chain(ws, req.goal, req.steps, req.require_approval, request)


def _default_steps(goal: str) -> List[ChainStep]:
    return [
        ChainStep(employee="maya", instruction=f"Research & write the core messaging brief for: {goal}"),
        ChainStep(employee="vibe", instruction="Adapt the brief above into 2 LinkedIn posts and 1 X thread."),
        ChainStep(employee="wave", instruction="Turn the brief above into a 2-step warm outreach email/WhatsApp draft with an approval warning before sending."),
    ]


def execute_chain(ws, goal: str, steps: List[ChainStep], require_approval: bool, request, *,
                  trigger: str = "manual", automation_id: str = "", event_key: Optional[str] = None,
                  run_id: Optional[str] = None, done: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Run a chain and record it. Every finished step is saved as a checkpoint, so a run that
    fails part-way keeps its finished steps and can resume from the step that failed."""
    steps = (steps or _default_steps(goal))[:5]
    chunks = _bm25_retrieve(ws["id"], goal, top_k=4)
    prior_outputs: List[Dict[str, Any]] = list(done or [])
    run_id = run_id or ("chain_" + uuid.uuid4().hex[:10])
    plan = [{"employee": st.employee, "instruction": st.instruction} for st in steps]
    final = "awaiting_approval" if require_approval else "completed"
    if trigger == "test":
        final = "test"

    def save(status: str, error: str = "") -> None:
        combined = "\n\n".join(f"## Step {s['step']}: {s['employee']} ({s['role']})\n{s['output']}" for s in prior_outputs)
        names = " -> ".join(s["employee"] for s in prior_outputs) or "-"
        mode = prior_outputs[0]["mode"] if prior_outputs else ""
        with _c() as con:
            if con.execute("SELECT 1 FROM brain_runs WHERE id=?", (run_id,)).fetchone():
                con.execute("UPDATE brain_runs SET output_text=?, mode=?, status=?, error=?, steps_json=?, employee=? WHERE id=?",
                            (combined, mode, status, error[:500], json.dumps(prior_outputs), "Owl -> " + names, run_id))
            else:
                con.execute(
                    "INSERT INTO brain_runs(id,ws_id,kind,employee,prompt,output_text,mode,context_used_json,status,created_at,"
                    "trigger,automation_id,event_key,error,steps_json,plan_json,require_approval) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (run_id, ws["id"], "owl_chain", "Owl -> " + names, goal[:2000], combined, mode, json.dumps(chunks),
                     status, _now(), trigger, automation_id, event_key, error[:500], json.dumps(prior_outputs),
                     json.dumps(plan), 1 if require_approval else 0))

    save("running")
    carry_context = "".join(f"\n\n--- Step {s['step']} ({s['employee']}) ---\n{s['output'][:900]}" for s in prior_outputs)
    try:
        for idx, st in enumerate(steps, 1):
            if idx <= len(prior_outputs):
                continue  # finished before the interruption
            emp = _resolve_employee(st.employee)
            sys_p = (
                f"You are {emp['name']} ({emp['role']}) executing Step {idx} in an Owl Multi-Employee Chain.\n"
                f"Company: {ws['company']} | Value Prop: {ws['value_prop']} | ICP: {ws['icp']} | Tone: {ws['tone']} | Constraints: {ws['constraints']}\n"
            )
            user_p = f"Overall Goal: {goal}\nYour Step Instruction: {st.instruction}\n"
            if carry_context:
                user_p += f"\nPrevious Employee Handoff Output:\n{carry_context[:2200]}"
            ai_res = _call_byok_llm(request, sys_p, user_p, temperature=0.45, max_tokens=800)
            if ai_res:
                out = ai_res["text"]
                mode = f"ai:{ai_res['provider']}"
            else:
                out = _offline_employee_brief(emp, ws, f"{st.instruction} (Goal: {goal})", chunks)
                mode = "offline_brain_grounded"
            prior_outputs.append({"step": idx, "employee": emp["name"], "role": emp["role"], "mode": mode, "output": out})
            carry_context += f"\n\n--- Step {idx} ({emp['name']}) ---\n{out[:900]}"
            save("running")
    except Exception as exc:
        save("failed", f"Step {len(prior_outputs) + 1} failed: {type(exc).__name__}: {exc}")
        raise HTTPException(502, f"Step {len(prior_outputs) + 1} failed. The finished steps are saved; resume run {run_id} to continue.")
    save(final)
    combined = "\n\n".join(f"## Step {s['step']}: {s['employee']} ({s['role']})\n{s['output']}" for s in prior_outputs)
    return {
        "status": final,
        "run_id": run_id,
        "goal": goal,
        "trigger": trigger,
        "steps": prior_outputs,
        "combined_output": combined,
        "retrieved_chunks": chunks,
        "requires_approval": require_approval,
    }


@router.post("/runs/{run_id}/approve")
def approve_brain_run(run_id: str, approver: str = "Human Operator", x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _get_private_workspace(x_sf_workspace)
    with _c() as con:
        cur = con.execute(
            "UPDATE brain_runs SET status='approved', approved_by=? WHERE id=? AND ws_id=?",
            (approver[:80], run_id, ws["id"]),
        )
    if cur.rowcount == 0:
        raise HTTPException(404, "Run not found in workspace.")
    return {"status": "approved", "run_id": run_id, "approved_by": approver}


@router.post("/automations")
def save_automation(req: AutomationReq, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _get_private_workspace(x_sf_workspace)
    aid = "auto_" + uuid.uuid4().hex[:10]
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO brain_automations(id,ws_id,name,trigger_type,steps_json,requires_approval,created_at,goal) VALUES(?,?,?,?,?,?,?,?)",
            (aid, ws["id"], req.name[:120], req.trigger_type[:40], json.dumps(req.steps[:5]), 1 if req.requires_approval else 0, now, req.goal[:1000]),
        )
    return {"status": "ok", "automation_id": aid, "name": req.name}


@router.post("/automations/{auto_id}/trigger")
def trigger_automation(auto_id: str, request: Request, goal_override: str = "", x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _get_private_workspace(x_sf_workspace)
    with _c() as con:
        row = con.execute("SELECT * FROM brain_automations WHERE id=? AND ws_id=?", (auto_id, ws["id"])).fetchone()
    if not row:
        raise HTTPException(404, "Automation not found.")
    steps = [ChainStep(employee=s.get("employee", "maya"), instruction=s.get("instruction", row["name"])) for s in json.loads(row["steps_json"] or "[]")]
    return run_owl_handoff_chain(
        ChainReq(goal=goal_override or row["name"], steps=steps, workspace_id=ws["id"], require_approval=bool(row["requires_approval"])),
        request=request,
        x_sf_workspace=x_sf_workspace,
    )


_SITE_TOOL_FINGERPRINTS = (
    ("Next.js", ("/_next/static/", "__NEXT_DATA__")),
    ("Nuxt", ("/_nuxt/", "__NUXT__")),
    ("React", ("data-reactroot", "react-dom")),
    ("Shopify", ("cdn.shopify.com", "Shopify.theme")),
    ("WordPress", ("/wp-content/", "/wp-includes/")),
    ("Webflow", ("webflow.js", "data-wf-site")),
    ("Wix", ("static.wixstatic.com",)),
    ("Stripe", ("js.stripe.com",)),
    ("Razorpay checkout", ("checkout.razorpay.com",)),
    ("Intercom", ("widget.intercom.io", "intercomSettings")),
    ("HubSpot", ("js.hs-scripts.com", "js.hsforms.net")),
    ("Google Tag Manager", ("googletagmanager.com/gtm.js",)),
    ("Google Analytics", ("google-analytics.com/", "gtag/js?id=G-")),
    ("Segment", ("cdn.segment.com",)),
    ("Hotjar", ("static.hotjar.com",)),
    ("Cloudflare", ("cdn-cgi/",)),
)


def _detect_site_tools(html: str) -> List[str]:
    """Names of tools whose specific script/asset fingerprints appear in the page source."""
    return [name for name, marks in _SITE_TOOL_FINGERPRINTS if any(m in html for m in marks)]


@router.post("/company-intel")
def analyze_company_intel(req: CompanyIntelReq, request: Request):
    """Fetches real public homepage metadata + optional BYOK strategic teardown."""
    target = (req.company_or_url or "").strip()
    if not target:
        raise HTTPException(400, "company_or_url is required.")

    url = target if target.startswith(("http://", "https://")) else f"https://{re.sub(r'[^a-zA-Z0-9.-]', '', target.lower())}"
    if "." not in urlparse(url).netloc:
        url = f"https://{re.sub(r'[^a-z0-9]', '', target.lower())}.com"

    live_signals: Dict[str, Any] = {"url": url, "fetched": False}
    if _is_public_url(url):
        try:
            r = requests.get(url, headers={"User-Agent": "Sevenforce-Intel/1.0"}, timeout=8, allow_redirects=True)
            html = r.text[:120000]
            title_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
            desc_m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', html, re.S | re.I)
            h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
            tech = _detect_site_tools(html)
            live_signals = {
                "url": r.url,
                "fetched": True,
                "http_status": r.status_code,
                "title": re.sub(r"\s+", " ", title_m.group(1)).strip()[:140] if title_m else "",
                "meta_description": re.sub(r"\s+", " ", desc_m.group(1)).strip()[:260] if desc_m else "",
                "h1": re.sub(r"<[^>]+>|\s+", " ", h1_m.group(1)).strip()[:140] if h1_m else "",
                "detected_stack_hints": tech,
            }
        except Exception as exc:
            live_signals["error"] = type(exc).__name__
    else:
        live_signals["error"] = "URL blocked or non-public domain"

    ai_brief = ""
    mode = "live_metadata"
    ai_res = _call_byok_llm(
        request,
        "You are a B2B growth & competitive intelligence analyst. Summarize positioning, ICP, acquisition channels, and 3 concrete growth recommendations based strictly on the provided company signals.",
        f"Company/Query: {target}\nLive Website Signals: {json.dumps(live_signals)}",
        temperature=0.4,
        max_tokens=700,
    )
    if ai_res:
        ai_brief = ai_res["text"]
        mode = f"live_metadata+{ai_res['provider']}"
    else:
        ai_brief = (
            f"Target: {target} ({live_signals.get('url')})\n"
            f"Title: {live_signals.get('title') or 'Unavailable'}\n"
            f"Summary: {live_signals.get('meta_description') or 'Connect a free BYOK key at /byok.html for full AI teardown synthesis.'}\n"
            f"Detected Web Hints: {', '.join(live_signals.get('detected_stack_hints', [])) or 'None detected'}"
        )

    return {"status": "ok", "mode": mode, "signals": live_signals, "analysis": ai_brief}

