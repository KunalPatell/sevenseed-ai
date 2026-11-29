# -*- coding: utf-8 -*-
"""Sevenforce — WhatsApp Business workspace (Wave).

Everything here talks to the real Meta WhatsApp Cloud API with the visitor's
OWN credentials. Nothing is simulated: if a call fails, the Graph API error is
returned as-is, and every number on the dashboard is counted from rows in the
message log.

Pieces:
  * workspace      — created from the browser, identified by "<id>.<secret>"
                     sent in the X-SF-Workspace header. Only a hash of the
                     secret is stored.
  * connection     — WhatsApp access token + phone number id (+ WABA id for
                     templates, + app secret for webhook signature checks).
                     These ARE stored server-side, because incoming webhooks
                     arrive with no browser attached; the UI says so.
  * contacts       — opt-in / opt-out (STOP / START keywords handled here).
  * send/broadcast — free-form text inside the 24h service window, approved
                     templates outside it. Broadcasts only reach opted-in
                     contacts and run in batches the browser drives.
  * webhook        — GET verification + POST messages/statuses, signature
                     checked with the app secret when one is saved.
  * flows          — keyword-triggered step lists: text, ask (save answer),
                     buttons (branch), AI answer, hand off to a human.
  * knowledge/bot  — BM25 search over the workspace's own documents; the LLM
                     may only answer from what was retrieved, otherwise the
                     chat is handed to a human.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import html as _html
import ipaddress
import json
import math
import os
import re
import secrets
import socket
import sqlite3
from contextvars import ContextVar
from collections import Counter
from typing import Any, Optional
from urllib.parse import urlparse

import requests
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

_HERE = os.path.dirname(os.path.abspath(__file__))
try:
    from app import config as _cfg
    DB_PATH = _cfg.DB_PATH
except Exception:  # pragma: no cover
    DB_PATH = os.path.join(_HERE, "db.sqlite3")

GRAPH = "https://graph.facebook.com/" + os.environ.get("WA_GRAPH_VERSION", "v23.0")
BROADCAST_BATCH = 25          # recipients per /broadcast call (browser loops)
MAX_FLOW_STEPS_PER_MESSAGE = 20
STOP_WORDS = {"STOP", "UNSUBSCRIBE", "STOP ALL", "CANCEL", "OPT OUT", "OPTOUT"}
START_WORDS = {"START", "SUBSCRIBE", "OPT IN", "OPTIN"}

# The signed-in Sevenseed user for the current request (None for visitors).
# Set by an async router dependency, so sync handlers running in the thread
# pool see it through the copied context.
_VIEWER: ContextVar[Optional[dict]] = ContextVar("sf_wa_viewer", default=None)


# What the current request may do in the workspace _ws() resolved:
# "owner" (account owner or anyone holding the workspace key) or "agent" (team member).
_ROLE: ContextVar[str] = ContextVar("sf_wa_role", default="owner")


def _owner_only() -> None:
    if _ROLE.get() != "owner":
        raise HTTPException(403, "Only the workspace owner can do this. Team members can use the inbox, contacts and notes.")


def _viewer_label() -> str:
    v = _VIEWER.get()
    return (v.get("name") or v.get("email") or "") if v else ""


async def _capture_viewer(request: Request) -> None:
    try:
        from sevenseed_common import identity
        _VIEWER.set(identity.current_user(request))
    except Exception:  # standalone run without apps/shared
        _VIEWER.set(None)


router = APIRouter(prefix="/api/whatsapp", tags=["whatsapp"], dependencies=[Depends(_capture_viewer)])


# ── storage ────────────────────────────────────────────────────────────────
def _c() -> sqlite3.Connection:
    # Postgres when DATABASE_URL is set (survives redeploys), else SQLite.
    try:
        from app.storage import connect
        return connect(DB_PATH)
    except ImportError:  # pragma: no cover - imported outside the backend dir
        pass
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    return con


def _init() -> None:
    with _c() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS wa_workspaces(
            id TEXT PRIMARY KEY, name TEXT, secret_hash TEXT, created TEXT,
            token TEXT DEFAULT '', phone_id TEXT DEFAULT '', waba_id TEXT DEFAULT '',
            app_secret TEXT DEFAULT '', verify_token TEXT,
            display_phone TEXT DEFAULT '', verified_name TEXT DEFAULT '',
            bot_enabled INTEGER DEFAULT 0, bot_instructions TEXT DEFAULT '',
            handoff_text TEXT DEFAULT 'Thanks for your message. A team member will reply here shortly.',
            ai_provider TEXT DEFAULT 'groq', ai_key TEXT DEFAULT '', min_score REAL DEFAULT 1.0);
        CREATE TABLE IF NOT EXISTS wa_contacts(
            ws TEXT, phone TEXT, name TEXT DEFAULT '', tags TEXT DEFAULT '',
            opted_in INTEGER DEFAULT 0, opted_out INTEGER DEFAULT 0,
            consent_source TEXT DEFAULT '', consent_at TEXT DEFAULT '',
            last_inbound TEXT DEFAULT '', needs_human INTEGER DEFAULT 0,
            bot_paused INTEGER DEFAULT 0, flow_state TEXT DEFAULT '',
            PRIMARY KEY(ws, phone));
        CREATE TABLE IF NOT EXISTS wa_messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, phone TEXT, direction TEXT,
            kind TEXT, body TEXT, wa_msg_id TEXT DEFAULT '', status TEXT DEFAULT '',
            error TEXT DEFAULT '', source TEXT DEFAULT '', ts TEXT);
        CREATE INDEX IF NOT EXISTS ix_wa_msg_ws_phone ON wa_messages(ws, phone, id);
        CREATE INDEX IF NOT EXISTS ix_wa_msg_wamid ON wa_messages(wa_msg_id);
        CREATE TABLE IF NOT EXISTS wa_docs(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, title TEXT, source TEXT,
            chars INTEGER, created TEXT);
        CREATE TABLE IF NOT EXISTS wa_chunks(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, doc_id INTEGER, text TEXT);
        CREATE TABLE IF NOT EXISTS wa_flows(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, name TEXT, keywords TEXT,
            active INTEGER DEFAULT 1, steps TEXT, created TEXT);
        """)
    with _c() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS wa_members(
            ws TEXT, email TEXT, uid TEXT DEFAULT '', name TEXT DEFAULT '', role TEXT DEFAULT 'agent',
            invited_by TEXT DEFAULT '', created TEXT, joined TEXT DEFAULT '', PRIMARY KEY(ws, email));
        CREATE TABLE IF NOT EXISTS wa_notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, phone TEXT, author_uid TEXT DEFAULT '',
            author_name TEXT DEFAULT '', body TEXT, ts TEXT);
        CREATE INDEX IF NOT EXISTS ix_wa_notes ON wa_notes(ws, phone, id);
        """)
    # Later additions to older tables. Workspaces can belong to a Sevenseed
    # account and its team; chats can be assigned; replies record who sent them.
    for table, col, decl in (("wa_workspaces", "owner_uid", "TEXT DEFAULT ''"),
                             ("wa_workspaces", "owner_email", "TEXT DEFAULT ''"),
                             ("wa_workspaces", "webhook_verified", "TEXT DEFAULT ''"),
                             ("wa_contacts", "assigned_uid", "TEXT DEFAULT ''"),
                             ("wa_contacts", "assigned_name", "TEXT DEFAULT ''"),
                             ("wa_messages", "sent_by", "TEXT DEFAULT ''")):
        with _c() as con:
            try:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
            except sqlite3.OperationalError:
                pass  # column already there


_init()


def _now() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _hash(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _mask(v: str) -> str:
    return "" if not v else ("•" * 6 + v[-4:])


def _phone(raw: str) -> str:
    d = re.sub(r"\D", "", str(raw or ""))
    if len(d) == 10:          # bare Indian mobile number
        d = "91" + d
    if len(d) < 8 or len(d) > 15:
        raise HTTPException(400, f"'{raw}' is not a valid phone number (use country code, e.g. 919812345678).")
    return d


# ── workspace auth ─────────────────────────────────────────────────────────
def _ws(cred: Optional[str]) -> sqlite3.Row:
    """The workspace this request may act on.

    Either the workspace key "<id>.<secret>" (works for anyone holding it), or,
    for a signed-in Sevenseed user, a workspace their account owns: by bare id
    in X-SF-Workspace, or their most recent one when the header is empty.
    """
    viewer = _VIEWER.get()
    cred = (cred or "").strip()
    if "." in cred:
        wid, sec = cred.split(".", 1)
        with _c() as con:
            row = con.execute("SELECT * FROM wa_workspaces WHERE id=?", (wid,)).fetchone()
        if not row or not hmac.compare_digest(row["secret_hash"], _hash(sec)):
            raise HTTPException(401, "Workspace not found or credential is wrong.")
        if viewer and not (row["owner_uid"] or ""):
            # Holding the key while signed in links the workspace to the account,
            # so it opens on every device without copying the key around.
            with _c() as con:
                con.execute("UPDATE wa_workspaces SET owner_uid=?, owner_email=? WHERE id=? "
                            "AND (owner_uid IS NULL OR owner_uid='')", (viewer["uid"], viewer.get("email", ""), wid))
                row = con.execute("SELECT * FROM wa_workspaces WHERE id=?", (wid,)).fetchone()
        _ROLE.set("owner")  # the key is full control
        return row
    if viewer:
        _claim_invites(viewer)
        mine = ("(w.owner_uid=? OR EXISTS (SELECT 1 FROM wa_members m WHERE m.ws=w.id AND m.uid=?))")
        with _c() as con:
            if cred:
                row = con.execute(f"SELECT w.* FROM wa_workspaces w WHERE w.id=? AND {mine}",
                                  (cred, viewer["uid"], viewer["uid"])).fetchone()
            else:
                row = con.execute(f"SELECT w.* FROM wa_workspaces w WHERE {mine} ORDER BY w.created DESC",
                                  (viewer["uid"], viewer["uid"])).fetchone()
        if row:
            _ROLE.set("owner" if row["owner_uid"] == viewer["uid"] else "agent")
            return row
        raise HTTPException(401, "No WhatsApp workspace on your Sevenseed account yet.")
    raise HTTPException(401, "Missing workspace credential (X-SF-Workspace header).")


def _claim_invites(viewer: dict) -> None:
    """An invitation is by email; it becomes membership when that account signs in."""
    email = (viewer.get("email") or "").strip().lower()
    if not email:
        return
    with _c() as con:
        con.execute("UPDATE wa_members SET uid=?, name=?, joined=? WHERE email=? AND (uid IS NULL OR uid='')",
                    (viewer["uid"], viewer.get("name") or "", _now(), email))


def _ws_public(w: sqlite3.Row) -> dict:
    keys = w.keys()
    return {
        "id": w["id"], "name": w["name"], "created": w["created"],
        "role": _ROLE.get(), "owner_email": w["owner_email"] if "owner_email" in keys else "",
        "connected": bool(w["token"] and w["phone_id"]),
        "phone_number_id": w["phone_id"], "waba_id": w["waba_id"],
        "display_phone": w["display_phone"], "verified_name": w["verified_name"],
        "token": _mask(w["token"]), "app_secret_set": bool(w["app_secret"]),
        "verify_token": w["verify_token"],
        "on_account": bool(w["owner_uid"] if "owner_uid" in w.keys() else ""),
        "webhook_path": f"/sevenforce/api/whatsapp/webhook/{w['id']}",
        "bot": {"enabled": bool(w["bot_enabled"]), "instructions": w["bot_instructions"],
                "handoff_text": w["handoff_text"], "ai_provider": w["ai_provider"],
                "ai_key": _mask(w["ai_key"]), "min_score": w["min_score"]},
    }


# ── Graph API ──────────────────────────────────────────────────────────────
def _graph(w, method: str, path: str, **kw) -> tuple[bool, dict]:
    if not (w["token"] and w["phone_id"]):
        return False, {"error": "WhatsApp is not connected yet. Add your access token and phone number id in Setup."}
    try:
        r = requests.request(method, f"{GRAPH}/{path}", timeout=20,
                             headers={"Authorization": f"Bearer {w['token']}"}, **kw)
        data = r.json() if r.content else {}
    except Exception as e:
        return False, {"error": f"Could not reach Meta: {e}"}
    if r.status_code >= 400:
        err = (data or {}).get("error") or {}
        return False, {"error": err.get("message") or r.text[:300], "code": err.get("code"),
                       "details": (err.get("error_data") or {}).get("details", "")}
    return True, data


def _log(ws: str, phone: str, direction: str, kind: str, body: str, wa_id: str = "",
         status: str = "", error: str = "", source: str = "", sent_by: str = "") -> None:
    with _c() as con:
        con.execute("INSERT INTO wa_messages(ws,phone,direction,kind,body,wa_msg_id,status,error,source,ts,sent_by)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (ws, phone, direction, kind, body, wa_id, status, error, source, _now(), sent_by))


def _send(w, to: str, payload: dict, kind: str, body_text: str, source: str) -> dict:
    ok, data = _graph(w, "POST", f"{w['phone_id']}/messages",
                      json={"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, **payload})
    wa_id = ((data.get("messages") or [{}])[0].get("id", "")) if ok else ""
    err = "" if ok else (data.get("error", "") + (f" ({data['details']})" if data.get("details") else ""))
    _log(w["id"], to, "out", kind, body_text, wa_id, "sent" if ok else "failed", err, source,
         _viewer_label() if source == "manual" else "")
    return {"ok": ok, "to": to, "message_id": wa_id, "error": err}


def _send_text(w, to, text, source="manual"):
    return _send(w, to, {"type": "text", "text": {"preview_url": True, "body": text[:4096]}}, "text", text, source)


def _send_buttons(w, to, text, titles: list[str], source="flow"):
    titles = [t.strip() for t in titles if t.strip()]
    if len(titles) <= 3:
        action = {"buttons": [{"type": "reply", "reply": {"id": f"b{i}", "title": t[:20]}} for i, t in enumerate(titles)]}
        inter = {"type": "button", "body": {"text": text[:1024]}, "action": action}
    else:
        rows = [{"id": f"b{i}", "title": t[:24]} for i, t in enumerate(titles[:10])]
        inter = {"type": "list", "body": {"text": text[:1024]},
                 "action": {"button": "Choose", "sections": [{"title": "Options", "rows": rows}]}}
    return _send(w, to, {"type": "interactive", "interactive": inter}, "buttons",
                 text + "\n" + " | ".join(titles), source)


def _template_payload(name: str, language: str, params: list[str]) -> dict:
    tpl: dict[str, Any] = {"name": name, "language": {"code": language or "en"}}
    if params:
        tpl["components"] = [{"type": "body", "parameters": [{"type": "text", "text": str(p)} for p in params]}]
    return {"type": "template", "template": tpl}


def _in_window(contact: Optional[sqlite3.Row]) -> bool:
    if not contact or not contact["last_inbound"]:
        return False
    try:
        t = _dt.datetime.fromisoformat(contact["last_inbound"].rstrip("Z"))
    except ValueError:
        return False
    return _dt.datetime.utcnow() - t < _dt.timedelta(hours=24)


def _contact(ws: str, phone: str) -> Optional[sqlite3.Row]:
    with _c() as con:
        return con.execute("SELECT * FROM wa_contacts WHERE ws=? AND phone=?", (ws, phone)).fetchone()


def _upsert_contact(ws: str, phone: str, **fields) -> None:
    with _c() as con:
        con.execute("INSERT OR IGNORE INTO wa_contacts(ws,phone) VALUES(?,?)", (ws, phone))
        if fields:
            cols = ",".join(f"{k}=?" for k in fields)
            con.execute(f"UPDATE wa_contacts SET {cols} WHERE ws=? AND phone=?", (*fields.values(), ws, phone))


# ── LLM (BYOK) ─────────────────────────────────────────────────────────────
_LLM_MODELS = {"groq": "llama-3.3-70b-versatile", "openai": "gpt-4o-mini", "gemini": "gemini-2.0-flash"}


def _llm_call(provider: str, key: str, system: str, user: str) -> Optional[str]:
    if not key:
        return None
    try:
        if provider == "gemini":
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{_LLM_MODELS['gemini']}:generateContent",
                params={"key": key}, timeout=30,
                json={"systemInstruction": {"parts": [{"text": system}]},
                      "contents": [{"role": "user", "parts": [{"text": user}]}],
                      "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600}})
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        url = ("https://api.groq.com/openai/v1/chat/completions" if provider == "groq"
               else "https://api.openai.com/v1/chat/completions")
        r = requests.post(url, timeout=30, headers={"Authorization": f"Bearer {key}"},
                          json={"model": _LLM_MODELS.get(provider, _LLM_MODELS["groq"]), "temperature": 0.2,
                                "max_tokens": 600, "messages": [{"role": "system", "content": system},
                                                                {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"[whatsapp] llm {provider}: {e}")
        return None


def _key_for(w, request: Optional[Request]) -> tuple[str, str]:
    """Workspace's saved key first (needed for webhooks); else the browser's BYOK headers."""
    if w["ai_key"]:
        return w["ai_provider"] or "groq", w["ai_key"]
    if request is not None:
        for prov, hdr in (("groq", "x-groq-api-key"), ("openai", "x-openai-api-key"), ("gemini", "x-gemini-api-key")):
            v = request.headers.get(hdr, "").strip()
            if v:
                return prov, v
    return "", ""


# ── knowledge base (BM25, pure Python) ────────────────────────────────────
_TOK = re.compile(r"[a-z0-9ऀ-ॿ]+")
_STOP = set("a an the is are was were be to of and or in on for with at by from this that it as your you we our i me my do does can".split())


def _tokens(t: str) -> list[str]:
    return [x for x in _TOK.findall(t.lower()) if x not in _STOP and len(x) > 1]


def _chunk(text: str, size: int = 700, overlap: int = 120) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text).strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out, cur = [], ""
    for p in paras:
        while len(p) > size:                       # very long paragraph: hard split
            out.append((cur + " " + p[:size]).strip()); cur = ""; p = p[size - overlap:]
        if len(cur) + len(p) + 1 > size and cur:
            out.append(cur.strip()); cur = cur[-overlap:]
        cur += "\n" + p
    if cur.strip():
        out.append(cur.strip())
    return out


def _search(ws: str, query: str, k: int = 4) -> list[dict]:
    with _c() as con:
        rows = con.execute("SELECT c.id, c.text, d.title FROM wa_chunks c JOIN wa_docs d ON d.id=c.doc_id"
                           " WHERE c.ws=?", (ws,)).fetchall()
    if not rows:
        return []
    q = _tokens(query)
    docs = [_tokens(r["text"]) for r in rows]
    n, avg = len(docs), (sum(map(len, docs)) / len(docs)) or 1
    df = Counter(t for d in docs for t in set(d))
    scored = []
    for r, d in zip(rows, docs):
        tf, s = Counter(d), 0.0
        for t in q:
            if t in tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg))
        if s > 0:
            scored.append({"score": round(s, 3), "title": r["title"], "text": r["text"]})
    return sorted(scored, key=lambda x: -x["score"])[:k]


def _answer(w, question: str, request: Optional[Request] = None) -> dict:
    hits = _search(w["id"], question)
    best = hits[0]["score"] if hits else 0.0
    if not hits or best < (w["min_score"] or 0):
        return {"handoff": True, "reason": "No matching passage in your knowledge base.", "hits": hits}
    prov, key = _key_for(w, request)
    if not key:
        return {"handoff": True, "reason": "No AI key saved for the bot (Bot settings).", "hits": hits}
    ctx = "\n\n".join(f"[{i+1}] ({h['title']}) {h['text']}" for i, h in enumerate(hits))
    system = ("You are the WhatsApp assistant for this business. Answer ONLY from the CONTEXT passages. "
              "Be short (under 80 words), friendly, plain text, no markdown. If the context does not "
              "contain the answer, reply with exactly HANDOFF and nothing else.\n"
              + (f"Business instructions: {w['bot_instructions']}\n" if w["bot_instructions"] else ""))
    out = _llm_call(prov, key, system, f"CONTEXT:\n{ctx}\n\nCUSTOMER: {question}")
    if not out:
        return {"handoff": True, "reason": f"The AI call failed ({prov}). Check the key.", "hits": hits}
    if out.strip().upper().startswith("HANDOFF"):
        return {"handoff": True, "reason": "The AI found no answer in your documents.", "hits": hits}
    return {"handoff": False, "answer": out, "provider": prov, "hits": hits}


# ── flows ──────────────────────────────────────────────────────────────────
def _fill(text: str, contact: Optional[sqlite3.Row], vars_: dict) -> str:
    vals = {"name": (contact["name"] if contact and contact["name"] else "there"),
            "phone": contact["phone"] if contact else "", **vars_}
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: str(vals.get(m.group(1), m.group(0))), text or "")


def _platform():
    """Shared jobs/notifications, or None when running standalone."""
    try:
        from sevenseed_common import jobs, notifications
        return jobs, notifications
    except Exception:
        return None


def _needs_human(w, phone: str, reason: str, last_text: str = "", **fields) -> None:
    """Mark a chat as waiting for a person and, the first time, tell the owner."""
    before = _contact(w["id"], phone)
    _upsert_contact(w["id"], phone, needs_human=1, **fields)
    if before is not None and before["needs_human"]:
        return  # already waiting: one alert per conversation, not per message
    p = _platform()
    if not p:
        return
    assigned = before["assigned_uid"] if before is not None and "assigned_uid" in before.keys() else ""
    if assigned:
        people = [assigned]
    else:
        owner = w["owner_uid"] if "owner_uid" in w.keys() else ""
        with _c() as con:
            team = [r["uid"] for r in con.execute("SELECT uid FROM wa_members WHERE ws=? AND uid<>''", (w["id"],))]
        people = list(dict.fromkeys([u for u in [owner, *team] if u]))
    who = (before["name"] if before is not None and before["name"] else "") or f"+{phone}"
    for uid in people:
        try:
            p[1].notify(uid, f"{who} is waiting for a reply on WhatsApp",
                        (f"\u201c{last_text[:300]}\u201d\n\n" if last_text else "") + reason
                        + ("" if assigned else "\n\nNot assigned to anyone yet."),
                        app="sevenforce", link="/sevenforce/waba-automation-hub.html", level="action")
        except Exception as e:
            print(f"[whatsapp] alert skipped: {e}")


def _handoff(w, phone: str, text: str = "", reason: str = "The bot handed this chat to a person.",
             last_text: str = "") -> None:
    _needs_human(w, phone, reason, last_text, bot_paused=1, flow_state="")
    msg = text or w["handoff_text"]
    if msg:
        _send_text(w, phone, msg, "handoff")


def _run_flow(w, phone: str, state: dict, last_text: str) -> None:
    with _c() as con:
        f = con.execute("SELECT * FROM wa_flows WHERE id=? AND ws=?", (state["flow"], w["id"])).fetchone()
    if not f:
        _upsert_contact(w["id"], phone, flow_state=""); return
    steps = json.loads(f["steps"] or "[]")
    i = state.get("step", 0)
    for _ in range(MAX_FLOW_STEPS_PER_MESSAGE):
        if i < 0 or i >= len(steps):
            _upsert_contact(w["id"], phone, flow_state=""); return
        s, c = steps[i], _contact(w["id"], phone)
        typ = s.get("type")
        text = _fill(s.get("text", ""), c, state.get("vars", {}))
        nxt = (int(s["goto"]) - 1) if str(s.get("goto") or "").strip().isdigit() else i + 1
        if typ == "text":
            _send_text(w, phone, text, "flow")
        elif typ == "ask":
            _send_text(w, phone, text, "flow")
            state.update(step=i, waiting="ask")
            _upsert_contact(w["id"], phone, flow_state=json.dumps(state)); return
        elif typ == "buttons":
            _send_buttons(w, phone, text, [o.get("title", "") for o in s.get("options", [])])
            state.update(step=i, waiting="buttons")
            _upsert_contact(w["id"], phone, flow_state=json.dumps(state)); return
        elif typ == "ai":
            res = _answer(w, last_text)
            if res["handoff"]:
                _handoff(w, phone); return
            _send_text(w, phone, res["answer"], "bot")
        elif typ == "handoff":
            _handoff(w, phone, text); return
        elif typ == "end":
            _upsert_contact(w["id"], phone, flow_state=""); return
        i = nxt
    _upsert_contact(w["id"], phone, flow_state="")


def _resume_flow(w, phone: str, state: dict, text: str, button_id: str) -> bool:
    """Consume a reply for a waiting step. Returns False if the reply didn't fit."""
    with _c() as con:
        f = con.execute("SELECT * FROM wa_flows WHERE id=? AND ws=?", (state["flow"], w["id"])).fetchone()
    if not f:
        return False
    steps = json.loads(f["steps"] or "[]")
    i = state.get("step", 0)
    if i >= len(steps):
        return False
    s = steps[i]
    if state.get("waiting") == "ask":
        key = (s.get("save_as") or f"answer{i+1}").strip()
        state.setdefault("vars", {})[key] = text
        nxt = (int(s["goto"]) - 1) if str(s.get("goto") or "").strip().isdigit() else i + 1
    else:
        opts = s.get("options", [])
        idx = int(button_id[1:]) if re.fullmatch(r"b\d+", button_id or "") else next(
            (k for k, o in enumerate(opts) if o.get("title", "").strip().lower() == text.strip().lower()), -1)
        if not (0 <= idx < len(opts)):
            _send_buttons(w, phone, "Please pick one of the options:", [o.get("title", "") for o in opts]); return True
        state.setdefault("vars", {})[s.get("save_as") or f"choice{i+1}"] = opts[idx].get("title", "")
        g = str(opts[idx].get("goto") or "").strip()
        nxt = int(g) - 1 if g.isdigit() else i + 1
    state.update(step=nxt, waiting=None)
    _run_flow(w, phone, state, text)
    return True


def _match_flow(ws: str, text: str) -> Optional[sqlite3.Row]:
    words = set(_TOK.findall(text.lower()))
    low = text.strip().lower()
    with _c() as con:
        flows = con.execute("SELECT * FROM wa_flows WHERE ws=? AND active=1 ORDER BY id", (ws,)).fetchall()
    fallback = None
    for f in flows:
        for kw in [k.strip().lower() for k in (f["keywords"] or "").split(",") if k.strip()]:
            if kw == "*":
                fallback = fallback or f
            elif kw == low or (" " not in kw and kw in words) or (" " in kw and kw in low):
                return f
    return fallback


# ── inbound processing ─────────────────────────────────────────────────────
def _handle_inbound(ws_id: str, msg: dict, profile_name: str) -> None:
    with _c() as con:
        w = con.execute("SELECT * FROM wa_workspaces WHERE id=?", (ws_id,)).fetchone()
    if not w:
        return
    phone = re.sub(r"\D", "", msg.get("from", ""))
    typ = msg.get("type", "")
    button_id, text = "", ""
    if typ == "text":
        text = msg.get("text", {}).get("body", "")
    elif typ == "interactive":
        it = msg.get("interactive", {})
        rep = it.get("button_reply") or it.get("list_reply") or {}
        button_id, text = rep.get("id", ""), rep.get("title", "")
    elif typ == "button":
        text = msg.get("button", {}).get("text", "")
    else:
        text = f"[{typ} message]"
    with _c() as con:
        dup = con.execute("SELECT 1 FROM wa_messages WHERE wa_msg_id=? AND direction='in'", (msg.get("id", ""),)).fetchone()
    if dup:                                   # Meta retries webhooks; process each message once
        return
    _upsert_contact(ws_id, phone)
    c = _contact(ws_id, phone)
    _upsert_contact(ws_id, phone, last_inbound=_now(), **({"name": profile_name} if profile_name and not c["name"] else {}))
    _log(ws_id, phone, "in", typ, text, msg.get("id", ""), "received")

    up = text.strip().upper()
    if up in STOP_WORDS:
        _upsert_contact(ws_id, phone, opted_out=1, opted_in=0, flow_state="")
        _send_text(w, phone, "You have been unsubscribed and won't get promotional messages from us. Reply START to subscribe again.", "optout")
        return
    if up in START_WORDS:
        _upsert_contact(ws_id, phone, opted_out=0, opted_in=1, consent_source="Replied START on WhatsApp", consent_at=_now())
        _send_text(w, phone, "You're subscribed again. Reply STOP any time to opt out.", "optin")
        return

    c = _contact(ws_id, phone)
    if c["bot_paused"]:
        _needs_human(w, phone, "The bot is paused for this chat, so a person needs to answer.", text)
        return
    if c["flow_state"]:
        try:
            state = json.loads(c["flow_state"])
            if state.get("waiting") and _resume_flow(w, phone, state, text, button_id):
                return
        except Exception as e:
            print(f"[whatsapp] flow resume: {e}")
    f = _match_flow(ws_id, text)
    if f:
        _run_flow(w, phone, {"flow": f["id"], "step": 0, "vars": {}}, text)
        return
    if w["bot_enabled"] and typ in ("text", "interactive", "button"):
        res = _answer(w, text)
        if res["handoff"]:
            _handoff(w, phone, reason=f"The bot could not answer: {res['reason']}", last_text=text)
        else:
            _send_text(w, phone, res["answer"], "bot")
        return
    _needs_human(w, phone, "No flow matched and the bot is off, so this message needs a person.", text)


def _handle_status(ws_id: str, st: dict) -> None:
    err = "; ".join(e.get("title", "") + (": " + e.get("message", "") if e.get("message") else "")
                    for e in st.get("errors", []) or [])
    with _c() as con:
        con.execute("UPDATE wa_messages SET status=?, error=CASE WHEN ?<>'' THEN ? ELSE error END"
                    " WHERE wa_msg_id=? AND ws=?", (st.get("status", ""), err, err, st.get("id", ""), ws_id))


# ── request models ─────────────────────────────────────────────────────────
class WorkspaceReq(BaseModel):
    name: str = "My business"


class ConnectionReq(BaseModel):
    access_token: str = ""
    phone_number_id: str = ""
    waba_id: str = ""
    app_secret: str = ""


class BotReq(BaseModel):
    enabled: bool = False
    instructions: str = ""
    handoff_text: str = ""
    ai_provider: str = "groq"
    ai_key: str = ""                 # empty = keep the saved one
    clear_ai_key: bool = False
    min_score: float = 1.0


class ContactReq(BaseModel):
    phone: str
    name: str = ""
    tags: str = ""
    opted_in: bool = False
    consent_source: str = ""


class ImportReq(BaseModel):
    csv: str
    opted_in: bool = False
    consent_source: str = ""


class ContactPatch(BaseModel):
    name: Optional[str] = None
    tags: Optional[str] = None
    opted_in: Optional[bool] = None
    opted_out: Optional[bool] = None
    bot_paused: Optional[bool] = None
    needs_human: Optional[bool] = None
    consent_source: Optional[str] = None


class SendReq(BaseModel):
    to: str
    text: str = ""
    template: str = ""
    language: str = "en"
    params: list[str] = []


class BroadcastReq(BaseModel):
    template: str
    language: str = "en"
    params: list[str] = []           # may use {{name}}
    tag: str = ""
    offset: int = 0
    dry_run: bool = False


class FlowReq(BaseModel):
    name: str
    keywords: str = ""
    active: bool = True
    steps: list[dict] = []


class DocReq(BaseModel):
    title: str
    text: str


class UrlReq(BaseModel):
    url: str


class AskReq(BaseModel):
    question: str


# ── workspace endpoints ────────────────────────────────────────────────────
@router.post("/workspaces")
def create_workspace(r: WorkspaceReq):
    wid, sec = secrets.token_hex(6), secrets.token_urlsafe(24)
    with _c() as con:
        con.execute("INSERT INTO wa_workspaces(id,name,secret_hash,created,verify_token) VALUES(?,?,?,?,?)",
                    (wid, (r.name or "My business")[:80], _hash(sec), _now(), secrets.token_urlsafe(18)))
    return {"credential": f"{wid}.{sec}", "workspace": _ws_public(_ws(f"{wid}.{sec}"))}


@router.get("/workspaces/mine")
def my_workspaces():
    """Workspaces owned by the signed-in Sevenseed account (none for visitors)."""
    viewer = _VIEWER.get()
    if not viewer:
        return {"signed_in": False, "workspaces": []}
    _claim_invites(viewer)
    with _c() as con:
        rows = con.execute("SELECT id, name, created, display_phone, verified_name, token, phone_id, owner_uid "
                           "FROM wa_workspaces w WHERE w.owner_uid=? OR EXISTS (SELECT 1 FROM wa_members m "
                           "WHERE m.ws=w.id AND m.uid=?) ORDER BY created DESC", (viewer["uid"], viewer["uid"])).fetchall()
    return {"signed_in": True, "email": viewer.get("email", ""), "workspaces": [
        {"id": r["id"], "name": r["name"], "created": r["created"], "connected": bool(r["token"] and r["phone_id"]),
         "display_phone": r["display_phone"], "verified_name": r["verified_name"],
         "role": "owner" if r["owner_uid"] == viewer["uid"] else "agent"} for r in rows]}


@router.get("/workspace")
def get_workspace(x_sf_workspace: str = Header(None)):
    return _ws_public(_ws(x_sf_workspace))


@router.delete("/workspace")
def delete_workspace(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    with _c() as con:
        for t in ("wa_contacts", "wa_messages", "wa_chunks", "wa_docs", "wa_flows", "wa_members", "wa_notes"):
            con.execute(f"DELETE FROM {t} WHERE ws=?", (w["id"],))
        con.execute("DELETE FROM wa_workspaces WHERE id=?", (w["id"],))
    return {"deleted": True}


@router.put("/workspace/connection")
def save_connection(r: ConnectionReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    upd = {k: v.strip() for k, v in (("token", r.access_token), ("phone_id", r.phone_number_id),
                                     ("waba_id", r.waba_id), ("app_secret", r.app_secret)) if v.strip()}
    if upd:
        with _c() as con:
            con.execute(f"UPDATE wa_workspaces SET {','.join(k + '=?' for k in upd)} WHERE id=?", (*upd.values(), w["id"]))
    w = _ws(x_sf_workspace)
    ok, data = _graph(w, "GET", w["phone_id"], params={"fields": "display_phone_number,verified_name,quality_rating,code_verification_status"})
    if ok:
        with _c() as con:
            con.execute("UPDATE wa_workspaces SET display_phone=?, verified_name=? WHERE id=?",
                        (data.get("display_phone_number", ""), data.get("verified_name", ""), w["id"]))
        w = _ws(x_sf_workspace)
    return {"verified": ok, "meta": data, "workspace": _ws_public(w)}


@router.put("/workspace/bot")
def save_bot(r: BotReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    key = "" if r.clear_ai_key else (r.ai_key.strip() or w["ai_key"])
    prov = r.ai_provider if r.ai_provider in _LLM_MODELS else "groq"
    with _c() as con:
        con.execute("UPDATE wa_workspaces SET bot_enabled=?, bot_instructions=?, handoff_text=?, ai_provider=?,"
                    " ai_key=?, min_score=? WHERE id=?",
                    (int(r.enabled), r.instructions[:2000], (r.handoff_text.strip() or w["handoff_text"])[:500], prov, key,
                     max(0.0, min(r.min_score, 20.0)), w["id"]))
    return _ws_public(_ws(x_sf_workspace))


@router.get("/stats")
def stats(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    since = (_dt.datetime.utcnow() - _dt.timedelta(days=30)).isoformat()
    with _c() as con:
        out = {r["status"] or "unknown": r["n"] for r in con.execute(
            "SELECT status, COUNT(*) n FROM wa_messages WHERE ws=? AND direction='out' AND ts>=? GROUP BY status",
            (w["id"], since))}
        inbound = con.execute("SELECT COUNT(*) FROM wa_messages WHERE ws=? AND direction='in' AND ts>=?",
                              (w["id"], since)).fetchone()[0]
        c = con.execute("SELECT COUNT(*) total, SUM(CASE WHEN opted_in=1 AND opted_out=0 THEN 1 ELSE 0 END) optin,"
                        " SUM(opted_out) optout, SUM(needs_human) waiting FROM wa_contacts WHERE ws=?", (w["id"],)).fetchone()
        docs = con.execute("SELECT COUNT(*) FROM wa_docs WHERE ws=?", (w["id"],)).fetchone()[0]
        flows = con.execute("SELECT COUNT(*) FROM wa_flows WHERE ws=? AND active=1", (w["id"],)).fetchone()[0]
    return {"outbound_by_status_30d": {k: int(v) for k, v in out.items()}, "inbound_30d": int(inbound),
            "contacts": int(c["total"] or 0), "opted_in": int(c["optin"] or 0),
            "opted_out": int(c["optout"] or 0), "waiting_for_human": int(c["waiting"] or 0),
            "documents": docs, "active_flows": flows}


# ── contacts ───────────────────────────────────────────────────────────────
@router.get("/contacts")
def list_contacts(x_sf_workspace: str = Header(None), q: str = "", tag: str = ""):
    w = _ws(x_sf_workspace)
    with _c() as con:
        rows = con.execute("SELECT * FROM wa_contacts WHERE ws=? ORDER BY last_inbound DESC, phone LIMIT 2000",
                           (w["id"],)).fetchall()
    out = [dict(r) for r in rows]
    if q:
        out = [r for r in out if q.lower() in (r["name"] + r["phone"]).lower()]
    if tag:
        out = [r for r in out if tag.lower() in [t.strip().lower() for t in r["tags"].split(",")]]
    for r in out:
        r.pop("ws", None); r["in_window"] = _in_window(r if r["last_inbound"] else None)  # type: ignore[arg-type]
    return {"contacts": out}


@router.post("/contacts")
def add_contact(r: ContactReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    p = _phone(r.phone)
    fields = {"name": r.name[:80], "tags": r.tags[:200]}
    if r.opted_in:
        if not r.consent_source.strip():
            raise HTTPException(400, "Say how this person opted in (e.g. 'checkout checkbox 2026-11-01').")
        fields.update(opted_in=1, opted_out=0, consent_source=r.consent_source[:200], consent_at=_now())
    _upsert_contact(w["id"], p, **fields)
    return {"phone": p}


@router.post("/contacts/import")
def import_contacts(r: ImportReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    if r.opted_in and not r.consent_source.strip():
        raise HTTPException(400, "Say how these contacts opted in before marking them as opted in.")
    added, bad = 0, []
    for line in r.csv.splitlines()[:5000]:
        parts = [x.strip() for x in line.split(",")]
        if not parts or not parts[0] or parts[0].lower() in ("phone", "number", "mobile"):
            continue
        try:
            p = _phone(parts[0])
        except HTTPException:
            bad.append(parts[0]); continue
        fields: dict[str, Any] = {}
        if len(parts) > 1 and parts[1]:
            fields["name"] = parts[1][:80]
        if len(parts) > 2 and parts[2]:
            fields["tags"] = ",".join(parts[2:])[:200]
        if r.opted_in:
            c = _contact(w["id"], p)
            if not (c and c["opted_out"]):        # never re-subscribe someone who said STOP
                fields.update(opted_in=1, consent_source=r.consent_source[:200], consent_at=_now())
        _upsert_contact(w["id"], p, **fields)
        added += 1
    return {"imported": added, "invalid": bad[:50], "invalid_count": len(bad)}


@router.patch("/contacts/{phone}")
def patch_contact(phone: str, r: ContactPatch, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    p = _phone(phone)
    f = {k: (int(v) if isinstance(v, bool) else v) for k, v in r.model_dump().items() if v is not None}
    if f.get("opted_in") == 1:
        f["consent_at"] = _now()
    if f.get("bot_paused") == 0:
        f.setdefault("needs_human", 0)
    _upsert_contact(w["id"], p, **f)
    return {"ok": True}


@router.delete("/contacts/{phone}")
def delete_contact(phone: str, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    p = _phone(phone)
    with _c() as con:
        con.execute("DELETE FROM wa_contacts WHERE ws=? AND phone=?", (w["id"], p))
        con.execute("DELETE FROM wa_messages WHERE ws=? AND phone=?", (w["id"], p))
        con.execute("DELETE FROM wa_notes WHERE ws=? AND phone=?", (w["id"], p))
    return {"deleted": True}


# ── templates, send, broadcast ─────────────────────────────────────────────
@router.get("/templates")
def templates(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    if not w["waba_id"]:
        return {"templates": [], "error": "Add your WhatsApp Business Account (WABA) id in Setup to list templates."}
    ok, data = _graph(w, "GET", f"{w['waba_id']}/message_templates",
                      params={"fields": "name,status,language,category,components", "limit": 200})
    if not ok:
        return {"templates": [], "error": data.get("error")}
    out = []
    for t in data.get("data", []):
        body = next((c.get("text", "") for c in t.get("components", []) if c.get("type") == "BODY"), "")
        out.append({"name": t.get("name"), "status": t.get("status"), "language": t.get("language"),
                    "category": t.get("category"), "body": body,
                    "variables": len(set(re.findall(r"\{\{(\d+)\}\}", body)))})
    return {"templates": out}


@router.post("/send")
def send(r: SendReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    to = _phone(r.to)
    c = _contact(w["id"], to)
    if r.template:
        if c and c["opted_out"]:
            raise HTTPException(400, "This contact replied STOP. They can't be sent templates until they reply START.")
        res = _send(w, to, _template_payload(r.template, r.language, r.params), "template",
                    f"[template {r.template}] " + " | ".join(r.params), "manual")
    else:
        if not r.text.strip():
            raise HTTPException(400, "Message text is empty.")
        if not _in_window(c):
            raise HTTPException(400, "Free-form messages only work within 24 hours of the customer's last message. "
                                     "Use an approved template instead.")
        res = _send_text(w, to, r.text, "manual")
    _upsert_contact(w["id"], to)
    return res


def _eligible(ws_id: str, tag: str = "") -> list:
    """Opted-in, not opted-out contacts (optionally with a tag), in a stable order."""
    with _c() as con:
        rows = con.execute("SELECT * FROM wa_contacts WHERE ws=? AND opted_in=1 AND opted_out=0 ORDER BY phone",
                           (ws_id,)).fetchall()
    if tag:
        rows = [x for x in rows if tag.lower() in [t.strip().lower() for t in (x["tags"] or "").split(",")]]
    return rows


@router.post("/broadcast")
def broadcast(r: BroadcastReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    rows = _eligible(w["id"], r.tag)
    total = len(rows)
    if r.dry_run:
        return {"eligible": total, "sample": [dict(phone=x["phone"], name=x["name"]) for x in rows[:5]]}
    batch = rows[r.offset:r.offset + BROADCAST_BATCH]
    results = []
    for c in batch:
        params = [_fill(p, c, {}) for p in r.params]
        results.append(_send(w, c["phone"], _template_payload(r.template, r.language, params), "template",
                             f"[template {r.template}] " + " | ".join(params), "broadcast"))
    nxt = r.offset + len(batch)
    return {"eligible": total, "processed": nxt, "done": nxt >= total,
            "sent": sum(1 for x in results if x["ok"]), "failed": [x for x in results if not x["ok"]]}


class ScheduleReq(BaseModel):
    template: str
    language: str = "en"
    params: list[str] = []
    tag: str = ""
    run_at: str = ""                 # ISO time; empty = as soon as possible


@router.post("/broadcast/schedule")
def schedule_broadcast(r: ScheduleReq, x_sf_workspace: str = Header(None)):
    """Queue a template broadcast that the server sends by itself, even with this page closed."""
    w = _ws(x_sf_workspace)
    _owner_only()
    p = _platform()
    if not p:
        raise HTTPException(503, "Scheduling needs the Sevenseed hub (background jobs are not available here).")
    if not r.template.strip():
        raise HTTPException(400, "Choose an approved template.")
    if not (w["token"] and w["phone_id"]):
        raise HTTPException(400, "Connect your WhatsApp number first (Setup).")
    try:
        when = p[0].parse_when(r.run_at)
    except ValueError:
        raise HTTPException(400, "run_at must be an ISO date and time.")
    if when > p[0].iso(_dt.datetime.utcnow() + _dt.timedelta(days=366)):
        raise HTTPException(400, "Schedule within the next 12 months.")
    eligible = len(_eligible(w["id"], r.tag))
    if not eligible:
        raise HTTPException(400, "No opted-in contacts match, so there is nobody to send to.")
    owner = w["owner_uid"] if "owner_uid" in w.keys() else ""
    jid = p[0].enqueue("sevenforce", "wa.broadcast",
                       {"ws": w["id"], "template": r.template.strip(), "language": r.language or "en",
                        "params": r.params[:10], "tag": r.tag.strip(), "offset": 0, "sent": 0, "failed": 0,
                        "errors": []},
                       run_at=when, owner_uid=owner, scope=w["id"],
                       label=f"Broadcast \u2018{r.template.strip()}\u2019", max_attempts=4)
    return {"id": jid, "run_at": when, "eligible_now": eligible, "notify": bool(owner),
            "note": "Recipients are counted again when it runs, so opt-outs are respected."}


@router.get("/broadcast/scheduled")
def scheduled_broadcasts(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    p = _platform()
    if not p:
        return {"available": False, "jobs": []}
    out = []
    for j in p[0].list_jobs(app="sevenforce", scope=w["id"], kind="wa.broadcast", limit=30):
        pl = j["payload"] or {}
        res = j["result"] if isinstance(j["result"], dict) else {}
        out.append({"id": j["id"], "status": j["status"], "run_at": j["run_at"], "template": pl.get("template"),
                    "tag": pl.get("tag", ""), "sent": res.get("sent", pl.get("sent", 0)),
                    "failed": res.get("failed", pl.get("failed", 0)),
                    "result": j["result"], "last_error": j["last_error"], "created": j["created"]})
    return {"available": True, "jobs": out}


@router.delete("/broadcast/scheduled/{job_id}")
def cancel_scheduled(job_id: int, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    p = _platform()
    if not p or not p[0].cancel(job_id, app="sevenforce", scope=w["id"]):
        raise HTTPException(409, "Only a broadcast that hasn't started can be cancelled.")
    return {"cancelled": True}


def run_broadcast_job(job: dict) -> dict:
    """One batch of a scheduled broadcast. Called by the hub's job runner."""
    pl = dict(job["payload"])
    with _c() as con:
        w = con.execute("SELECT * FROM wa_workspaces WHERE id=?", (pl["ws"],)).fetchone()
    if not w:
        return {"ok": True, "result": {"skipped": "workspace was deleted"}}
    rows = _eligible(w["id"], pl.get("tag", ""))
    off = int(pl.get("offset", 0))
    batch = rows[off:off + BROADCAST_BATCH]
    source = f"scheduled:{job['id']}"
    with _c() as con:  # a retried batch must not message anyone twice
        done = {r["phone"] for r in con.execute("SELECT phone FROM wa_messages WHERE ws=? AND source=?",
                                                (w["id"], source)).fetchall()}
    for c in batch:
        if c["phone"] in done:
            continue
        params = [_fill(x, c, {}) for x in pl.get("params", [])]
        res = _send(w, c["phone"], _template_payload(pl["template"], pl.get("language", "en"), params), "template",
                    f"[template {pl['template']}] " + " | ".join(params), source)
        if res["ok"]:
            pl["sent"] = pl.get("sent", 0) + 1
        else:
            pl["failed"] = pl.get("failed", 0) + 1
            if len(pl.setdefault("errors", [])) < 5:
                pl["errors"].append(f"+{c['phone']}: {res['error'][:160]}")
    pl["offset"] = off + len(batch)
    progress = {"sent": pl["sent"], "failed": pl["failed"], "total": len(rows)}
    if pl["offset"] < len(rows):
        return {"ok": True, "requeue": {"payload": pl, "delay": 1}, "result": progress}
    summary = f"Sent {pl['sent']} of {len(rows)} messages with template \u2018{pl['template']}\u2019."
    if pl["failed"]:
        summary += f" {pl['failed']} failed" + (": " + "; ".join(pl.get("errors", [])) if pl.get("errors") else ".")
    return {"ok": True, "result": {**progress, "errors": pl.get("errors", [])},
            "notify": {"title": "Your scheduled WhatsApp broadcast has finished", "body": summary,
                       "link": "/sevenforce/waba-automation-hub.html",
                       "level": "error" if pl["failed"] and not pl["sent"] else "info"}}


JOB_HANDLERS = {"wa.broadcast": run_broadcast_job}


# ── inbox ──────────────────────────────────────────────────────────────────
@router.get("/conversations")
def conversations(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    with _c() as con:
        rows = con.execute("""
            SELECT m.phone, m.body, m.direction, m.ts, c.name, c.needs_human, c.bot_paused, c.last_inbound,
                   c.opted_out, c.opted_in, c.assigned_uid, c.assigned_name
            FROM wa_messages m
            JOIN (SELECT phone, MAX(id) mid FROM wa_messages WHERE ws=? GROUP BY phone) l ON l.mid=m.id
            LEFT JOIN wa_contacts c ON c.ws=m.ws AND c.phone=m.phone
            WHERE m.ws=? ORDER BY m.id DESC LIMIT 300""", (w["id"], w["id"])).fetchall()
    out = []
    for r in rows:
        d = dict(r); d["in_window"] = _in_window(r)
        out.append(d)
    return {"conversations": out}


@router.get("/conversations/{phone}")
def conversation(phone: str, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    p = _phone(phone)
    with _c() as con:
        msgs = [dict(x) for x in con.execute(
            "SELECT direction,kind,body,status,error,source,ts,sent_by FROM wa_messages WHERE ws=? AND phone=? "
            "ORDER BY id DESC LIMIT 200", (w["id"], p)).fetchall()][::-1]
        notes = [dict(x) for x in con.execute(
            "SELECT id,author_name,body,ts FROM wa_notes WHERE ws=? AND phone=? ORDER BY id", (w["id"], p)).fetchall()]
    c = _contact(w["id"], p)
    contact = dict(c) if c else {"phone": p}
    contact.pop("ws", None)
    contact["in_window"] = _in_window(c)
    return {"contact": contact, "messages": msgs, "notes": notes}



# ── team ───────────────────────────────────────────────────────────────────
class InviteReq(BaseModel):
    email: str


class AssignReq(BaseModel):
    uid: str = ""                    # empty = unassign


class NoteReq(BaseModel):
    body: str


def _team(w) -> list[dict]:
    with _c() as con:
        rows = con.execute("SELECT email,uid,name,role,created,joined FROM wa_members WHERE ws=? ORDER BY created",
                           (w["id"],)).fetchall()
    return [dict(r) for r in rows]


@router.get("/team")
def team(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    v = _VIEWER.get()
    owner = {"uid": w["owner_uid"] or "", "email": w["owner_email"] or "", "role": "owner"}
    return {"owner": owner, "members": _team(w), "you": {"uid": v["uid"] if v else "", "role": _ROLE.get()},
            "signed_in": bool(v)}


@router.post("/team")
def invite(r: InviteReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    email = r.email.strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Enter a valid email address.")
    if email == (w["owner_email"] or "").lower():
        raise HTTPException(400, "That's the owner's own account.")
    with _c() as con:
        if con.execute("SELECT COUNT(*) FROM wa_members WHERE ws=?", (w["id"],)).fetchone()[0] >= 25:
            raise HTTPException(400, "A workspace can have up to 25 team members.")
        con.execute("INSERT OR IGNORE INTO wa_members(ws,email,role,invited_by,created) VALUES(?,?,?,?,?)",
                    (w["id"], email, "agent", _viewer_label(), _now()))
    return {"invited": email, "members": _team(w),
            "note": "They get access as soon as they sign in to Sevenseed with this email (or create an account with it)."}


@router.delete("/team/{email}")
def remove_member(email: str, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    e = email.strip().lower()
    with _c() as con:
        m = con.execute("SELECT uid FROM wa_members WHERE ws=? AND email=?", (w["id"], e)).fetchone()
        if not m:
            raise HTTPException(404, "No such team member.")
        con.execute("DELETE FROM wa_members WHERE ws=? AND email=?", (w["id"], e))
        if m["uid"]:
            con.execute("UPDATE wa_contacts SET assigned_uid='', assigned_name='' WHERE ws=? AND assigned_uid=?",
                        (w["id"], m["uid"]))
    return {"removed": e, "members": _team(w)}


@router.post("/conversations/{phone}/assign")
def assign(phone: str, r: AssignReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    p = _phone(phone)
    uid, name = r.uid.strip(), ""
    if uid:
        if uid == (w["owner_uid"] or ""):
            name = w["owner_email"] or "Owner"
        else:
            with _c() as con:
                m = con.execute("SELECT name,email FROM wa_members WHERE ws=? AND uid=?", (w["id"], uid)).fetchone()
            if not m:
                raise HTTPException(400, "You can only assign a chat to the owner or a team member who has joined.")
            name = m["name"] or m["email"]
    if not _contact(w["id"], p):
        raise HTTPException(404, "No such conversation.")
    _upsert_contact(w["id"], p, assigned_uid=uid, assigned_name=name)
    v = _VIEWER.get()
    if uid and (not v or v["uid"] != uid):
        pf = _platform()
        if pf:
            c = _contact(w["id"], p)
            try:
                pf[1].notify(uid, f"A WhatsApp chat was assigned to you: {c['name'] or '+' + p}",
                             f"Assigned by {_viewer_label() or 'the workspace owner'}.", app="sevenforce",
                             link="/sevenforce/waba-automation-hub.html", level="action")
            except Exception as e:
                print(f"[whatsapp] assign alert skipped: {e}")
    return {"assigned_uid": uid, "assigned_name": name}


@router.post("/conversations/{phone}/notes")
def add_note(phone: str, r: NoteReq, x_sf_workspace: str = Header(None)):
    """An internal note on a chat. Only your team sees it; the customer never does."""
    w = _ws(x_sf_workspace)
    p = _phone(phone)
    body = r.body.strip()
    if not body:
        raise HTTPException(400, "The note is empty.")
    v = _VIEWER.get()
    with _c() as con:
        cur = con.execute("INSERT INTO wa_notes(ws,phone,author_uid,author_name,body,ts) VALUES(?,?,?,?,?,?)",
                          (w["id"], p, v["uid"] if v else "", _viewer_label() or "Workspace key holder", body[:2000], _now()))
    return {"id": cur.lastrowid}


# ── reports ────────────────────────────────────────────────────────────────
_AUTO_SOURCES = {"bot", "flow"}


def _median(xs: list[float]) -> Optional[float]:
    if not xs:
        return None
    xs = sorted(xs)
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def _ts(v: str) -> Optional[_dt.datetime]:
    try:
        return _dt.datetime.fromisoformat(v.replace("Z", ""))
    except (ValueError, AttributeError):
        return None


@router.get("/reports")
def reports(days: int = 30, x_sf_workspace: str = Header(None)):
    """Numbers counted from this workspace's own message log. Nothing is estimated."""
    w = _ws(x_sf_workspace)
    days = max(1, min(int(days), 90))
    since_dt = _dt.datetime.utcnow() - _dt.timedelta(days=days)
    since = since_dt.replace(microsecond=0).isoformat()
    with _c() as con:
        rows = con.execute("SELECT phone,direction,source,status,ts,sent_by FROM wa_messages WHERE ws=? AND ts>=? "
                           "ORDER BY phone, id", (w["id"], since)).fetchall()
        waiting = con.execute("SELECT COUNT(*) FROM wa_contacts WHERE ws=? AND needs_human=1", (w["id"],)).fetchone()[0]
        unassigned = con.execute("SELECT COUNT(*) FROM wa_contacts WHERE ws=? AND needs_human=1 AND "
                                 "(assigned_uid IS NULL OR assigned_uid='')", (w["id"],)).fetchone()[0]
    daily = {(since_dt + _dt.timedelta(days=i + 1)).date().isoformat(): {"in": 0, "out": 0} for i in range(days)}
    by_source = Counter()
    by_person = Counter()
    bc_status = Counter()
    person_waits, auto_answered, person_answered = [], 0, 0
    chats = set()
    pending, last_phone = None, None
    for r in rows:
        if r["phone"] != last_phone:
            pending, last_phone = None, r["phone"]
        t = _ts(r["ts"])
        day = (r["ts"] or "")[:10]
        if r["direction"] == "in":
            chats.add(r["phone"])
            if day in daily:
                daily[day]["in"] += 1
            if pending is None:
                pending = t
            continue
        if day in daily:
            daily[day]["out"] += 1
        src = r["source"] or "other"
        group = ("broadcast" if src.startswith(("broadcast", "scheduled")) else
                 "automated" if src in _AUTO_SOURCES else "people" if src == "manual" else "system")
        by_source[group] += 1
        if group == "broadcast":
            bc_status[r["status"] or "unknown"] += 1
        if src == "manual" and r["sent_by"]:
            by_person[r["sent_by"]] += 1
        if pending is not None and r["status"] != "failed" and group in ("automated", "people"):
            if group == "automated":
                auto_answered += 1
            else:
                person_answered += 1
                if t and pending:
                    person_waits.append((t - pending).total_seconds())
            pending = None
    answered = auto_answered + person_answered
    med = _median(person_waits)
    return {
        "days": days, "conversations": len(chats),
        "messages_in": sum(d["in"] for d in daily.values()), "messages_out": sum(d["out"] for d in daily.values()),
        "daily": [{"date": k, **v} for k, v in daily.items()],
        "outbound_by_group": dict(by_source),
        "answered_automatically": auto_answered, "answered_by_people": person_answered,
        "automation_rate": round(auto_answered / answered, 3) if answered else None,
        "median_first_reply_by_person_seconds": round(med) if med is not None else None,
        "replies_by_person": dict(by_person.most_common(20)),
        "broadcast_status": dict(bc_status),
        "waiting_now": int(waiting), "waiting_unassigned": int(unassigned),
    }


# ── guided setup ───────────────────────────────────────────────────────────
@router.get("/setup")
def setup_status(x_sf_workspace: str = Header(None)):
    """Which setup steps are really done, checked against this workspace's data."""
    w = _ws(x_sf_workspace)
    with _c() as con:
        inbound = con.execute("SELECT COUNT(*) FROM wa_messages WHERE ws=? AND direction='in'", (w["id"],)).fetchone()[0]
        sent_ok = con.execute("SELECT COUNT(*) FROM wa_messages WHERE ws=? AND direction='out' AND status<>'failed'",
                              (w["id"],)).fetchone()[0]
        optin = con.execute("SELECT COUNT(*) FROM wa_contacts WHERE ws=? AND opted_in=1 AND opted_out=0",
                            (w["id"],)).fetchone()[0]
        flows = con.execute("SELECT COUNT(*) FROM wa_flows WHERE ws=? AND active=1", (w["id"],)).fetchone()[0]
        docs = con.execute("SELECT COUNT(*) FROM wa_docs WHERE ws=?", (w["id"],)).fetchone()[0]
        members = con.execute("SELECT COUNT(*) FROM wa_members WHERE ws=?", (w["id"],)).fetchone()[0]
    steps = [
        {"key": "number", "title": "Connect your WhatsApp number", "done": bool(w["token"] and w["phone_id"] and w["verified_name"]),
         "hint": "Paste your access token and phone number ID from Meta, then Save. Meta must confirm the number."},
        {"key": "webhook", "title": "Connect the webhook so messages reach your inbox",
         "done": bool(("webhook_verified" in w.keys() and w["webhook_verified"]) or inbound),
         "hint": "In your Meta app, set the callback URL and verify token shown below, and subscribe to 'messages'."},
        {"key": "first_message", "title": "Receive your first customer message", "done": bool(inbound),
         "hint": "Send a WhatsApp message to your business number from your own phone."},
        {"key": "contacts", "title": "Add contacts who agreed to hear from you", "done": bool(optin),
         "hint": "Add or import contacts and record how each one agreed (opt-in)."},
        {"key": "automation", "title": "Automate common questions", "done": bool(flows or (w["bot_enabled"] and docs)),
         "hint": "Create a keyword flow, or add documents and switch the bot on."},
        {"key": "reply", "title": "Send your first reply", "done": bool(sent_ok),
         "hint": "Reply from the inbox within 24 hours of a customer's message."},
        {"key": "team", "title": "Invite your team (optional)", "done": bool(members), "optional": True,
         "hint": "Invite teammates by email from the Team tab so they can answer chats too."},
    ]
    required = [x for x in steps if not x.get("optional")]
    return {"steps": steps, "done": sum(1 for x in required if x["done"]), "total": len(required)}

# ── flows CRUD ─────────────────────────────────────────────────────────────
_STEP_TYPES = {"text", "ask", "buttons", "ai", "handoff", "end"}


def _clean_steps(steps: list[dict]) -> list[dict]:
    out = []
    for s in steps[:40]:
        t = s.get("type")
        if t not in _STEP_TYPES:
            raise HTTPException(400, f"Unknown step type '{t}'.")
        if t in ("text", "ask", "buttons") and not str(s.get("text", "")).strip():
            raise HTTPException(400, f"Step {len(out)+1} ({t}) needs message text.")
        if t == "buttons":
            opts = [o for o in s.get("options", []) if str(o.get("title", "")).strip()]
            if not 1 <= len(opts) <= 10:
                raise HTTPException(400, f"Step {len(out)+1}: buttons need 1–10 options (3 or fewer show as buttons, more as a list).")
            s["options"] = [{"title": str(o["title"])[:24], "goto": str(o.get("goto") or "")} for o in opts]
        out.append({k: s[k] for k in ("type", "text", "save_as", "goto", "options") if k in s})
    return out


@router.get("/flows")
def list_flows(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    with _c() as con:
        rows = con.execute("SELECT * FROM wa_flows WHERE ws=? ORDER BY id", (w["id"],)).fetchall()
    return {"flows": [{"id": r["id"], "name": r["name"], "keywords": r["keywords"], "active": bool(r["active"]),
                       "steps": json.loads(r["steps"] or "[]")} for r in rows]}


@router.post("/flows")
def create_flow(r: FlowReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    steps = _clean_steps(r.steps)
    with _c() as con:
        cur = con.execute("INSERT INTO wa_flows(ws,name,keywords,active,steps,created) VALUES(?,?,?,?,?,?)",
                          (w["id"], r.name[:80], r.keywords[:300], int(r.active), json.dumps(steps), _now()))
    return {"id": cur.lastrowid}


@router.put("/flows/{fid}")
def update_flow(fid: int, r: FlowReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    steps = _clean_steps(r.steps)
    with _c() as con:
        n = con.execute("UPDATE wa_flows SET name=?, keywords=?, active=?, steps=? WHERE id=? AND ws=?",
                        (r.name[:80], r.keywords[:300], int(r.active), json.dumps(steps), fid, w["id"])).rowcount
    if not n:
        raise HTTPException(404, "Flow not found.")
    return {"id": fid}


@router.delete("/flows/{fid}")
def delete_flow(fid: int, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    with _c() as con:
        con.execute("DELETE FROM wa_flows WHERE id=? AND ws=?", (fid, w["id"]))
    return {"deleted": True}


# ── knowledge ──────────────────────────────────────────────────────────────
def _add_doc(ws: str, title: str, source: str, text: str) -> dict:
    text = text.strip()
    if len(text) < 20:
        raise HTTPException(400, "Not enough text to learn from.")
    text = text[:300_000]
    chunks = _chunk(text)
    with _c() as con:
        cur = con.execute("INSERT INTO wa_docs(ws,title,source,chars,created) VALUES(?,?,?,?,?)",
                          (ws, title[:120], source[:300], len(text), _now()))
        con.executemany("INSERT INTO wa_chunks(ws,doc_id,text) VALUES(?,?,?)", [(ws, cur.lastrowid, ch) for ch in chunks])
    return {"id": cur.lastrowid, "chunks": len(chunks), "chars": len(text)}


def _public_url(url: str) -> str:
    u = urlparse(url if "://" in url else "https://" + url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise HTTPException(400, "Use an http(s) URL.")
    try:
        for info in socket.getaddrinfo(u.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                raise HTTPException(400, "That address is not a public website.")
    except socket.gaierror:
        raise HTTPException(400, "Could not resolve that website.")
    return u.geturl()


def _html_text(raw: str) -> tuple[str, str]:
    title = _html.unescape((re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I) or [None, ""])[1]).strip()
    raw = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<(br|/p|/div|/li|/h[1-6]|/tr)[^>]*>", "\n\n", raw)
    text = _html.unescape(re.sub(r"<[^>]+>", " ", raw))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return title, text.strip()


@router.get("/knowledge")
def list_docs(x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    with _c() as con:
        rows = con.execute("SELECT id,title,source,chars,created FROM wa_docs WHERE ws=? ORDER BY id DESC", (w["id"],)).fetchall()
    return {"documents": [dict(r) for r in rows]}


@router.post("/knowledge")
def add_doc(r: DocReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    return _add_doc(w["id"], r.title or "Untitled", "pasted text", r.text)


@router.post("/knowledge/url")
def add_url(r: UrlReq, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    url = _public_url(r.url.strip())
    try:
        resp = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (Sevenforce knowledge fetch)"},
                            allow_redirects=True)
        resp.raise_for_status()
    except Exception as e:
        raise HTTPException(400, f"Could not fetch the page: {e}")
    _public_url(resp.url)                                   # re-check after redirects
    ctype = resp.headers.get("content-type", "")
    if "html" in ctype:
        title, text = _html_text(resp.text)
    elif ctype.startswith("text/"):
        title, text = url, resp.text
    else:
        raise HTTPException(400, f"Only web pages and plain text are supported (got {ctype or 'unknown'}). Paste PDF text instead.")
    return {**_add_doc(w["id"], title or url, url, text), "title": title or url}


@router.delete("/knowledge/{doc_id}")
def delete_doc(doc_id: int, x_sf_workspace: str = Header(None)):
    w = _ws(x_sf_workspace)
    _owner_only()
    with _c() as con:
        con.execute("DELETE FROM wa_chunks WHERE doc_id=? AND ws=?", (doc_id, w["id"]))
        con.execute("DELETE FROM wa_docs WHERE id=? AND ws=?", (doc_id, w["id"]))
    return {"deleted": True}


@router.post("/knowledge/ask")
def ask(r: AskReq, request: Request, x_sf_workspace: str = Header(None)):
    """Test the bot from the dashboard: same retrieval + same rules as live replies."""
    w = _ws(x_sf_workspace)
    return _answer(w, r.question, request)


# ── webhook ────────────────────────────────────────────────────────────────
@router.get("/webhook/{ws_id}")
def webhook_verify(ws_id: str, request: Request):
    q = request.query_params
    with _c() as con:
        w = con.execute("SELECT verify_token FROM wa_workspaces WHERE id=?", (ws_id,)).fetchone()
    if w and q.get("hub.mode") == "subscribe" and hmac.compare_digest(q.get("hub.verify_token", ""), w["verify_token"]):
        with _c() as con:  # lets the setup checklist show the webhook step as done
            con.execute("UPDATE wa_workspaces SET webhook_verified=? WHERE id=?", (_now(), ws_id))
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403, "Verification failed.")


@router.post("/webhook/{ws_id}")
async def webhook_receive(ws_id: str, request: Request, bg: BackgroundTasks):
    raw = await request.body()
    with _c() as con:
        w = con.execute("SELECT app_secret FROM wa_workspaces WHERE id=?", (ws_id,)).fetchone()
    if not w:
        raise HTTPException(404)
    if w["app_secret"]:
        sig = request.headers.get("x-hub-signature-256", "")
        good = "sha256=" + hmac.new(w["app_secret"].encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            raise HTTPException(401, "Bad signature.")
    try:
        payload = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(400, "Invalid JSON.")
    for entry in payload.get("entry", []) or []:
        for ch in entry.get("changes", []) or []:
            v = ch.get("value", {}) or {}
            names = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in v.get("contacts", []) or []}
            for m in v.get("messages", []) or []:
                bg.add_task(_handle_inbound, ws_id, m, names.get(m.get("from"), ""))
            for st in v.get("statuses", []) or []:
                bg.add_task(_handle_status, ws_id, st)
    return {"received": True}


# ── Interactive messages, Meta template creation & WhatsApp Flow JSON ─────
class InteractiveSendReq(BaseModel):
    to: str
    body_text: str
    options: list[str]


class CreateTemplateReq(BaseModel):
    name: str
    category: str = "UTILITY"  # UTILITY | MARKETING | AUTHENTICATION
    language: str = "en_US"
    body_text: str
    header_text: str = ""
    footer_text: str = ""


class FlowScreenField(BaseModel):
    name: str
    label: str
    field_type: str = "TextInput"  # TextInput | TextArea | RadioButtonsGroup | Dropdown
    required: bool = True
    options: list[str] = []


class FlowBuilderReq(BaseModel):
    screen_id: str = "QUESTION_ONE"
    title: str = "Lead Intake Form"
    submit_label: str = "Submit"
    fields: list[FlowScreenField] = []


@router.post("/send-interactive")
def send_interactive(req: InteractiveSendReq, x_sf_workspace: str = Header(None)):
    """Send an interactive Reply Buttons (<=3) or List (>3) message inside the 24h window."""
    w = _ws(x_sf_workspace)
    to = _phone(req.to)
    titles = [t.strip() for t in req.options if t.strip()]
    if not titles:
        raise HTTPException(400, "Provide at least 1 button/list option.")
    c = _contact(w["id"], to)
    if not _in_window(c):
        raise HTTPException(400, "Customer hasn't messaged in the last 24 hours. Send an approved template instead.")
    res = _send_buttons(w, to, req.body_text.strip(), titles[:10], source="interactive_manual")
    if not res["ok"]:
        raise HTTPException(400, res["error"] or "Meta send failed.")
    return res


@router.post("/templates")
def create_meta_template(req: CreateTemplateReq, x_sf_workspace: str = Header(None)):
    """Submit a WhatsApp message template to Meta for review via /{waba_id}/message_templates."""
    w = _ws(x_sf_workspace)
    if not (w["token"] and w["waba_id"]):
        raise HTTPException(400, "Connect your access token and WABA ID in Setup first.")
    tname = re.sub(r"[^a-z0-9_]", "_", req.name.strip().lower()).strip("_")
    if not tname:
        raise HTTPException(400, "Template name must contain lowercase letters, numbers or underscores.")
    components: list[dict[str, Any]] = []
    if req.header_text.strip():
        components.append({"type": "HEADER", "format": "TEXT", "text": req.header_text.strip()[:60]})
    components.append({"type": "BODY", "text": req.body_text.strip()[:1024]})
    if req.footer_text.strip():
        components.append({"type": "FOOTER", "text": req.footer_text.strip()[:60]})

    ok, data = _graph(
        w,
        "POST",
        f"{w['waba_id']}/message_templates",
        json={
            "name": tname,
            "category": req.category.strip().upper() if req.category.strip().upper() in ("UTILITY", "MARKETING", "AUTHENTICATION") else "UTILITY",
            "language": req.language.strip() or "en_US",
            "components": components,
        },
    )
    if not ok:
        raise HTTPException(400, data.get("error", "Meta rejected template submission."))
    return {"status": "submitted", "template_name": tname, "meta_response": data}


@router.post("/flow-json/validate")
def build_and_validate_flow_json(req: FlowBuilderReq):
    """Builds and validates a Meta WhatsApp Flow v6.0 JSON schema ready to paste/register in Flows."""
    screen_id = re.sub(r"[^A-Z0-9_]", "_", req.screen_id.strip().upper()) or "LEAD_SCREEN"
    children: list[dict[str, Any]] = []
    payload_map: dict[str, str] = {}
    errors: list[str] = []

    if not req.fields:
        errors.append("Add at least one input field.")

    for idx, f in enumerate(req.fields[:12], 1):
        fname = re.sub(r"[^a-z0-9_]", "_", f.name.strip().lower()) or f"field_{idx}"
        ftype = f.field_type if f.field_type in ("TextInput", "TextArea", "RadioButtonsGroup", "Dropdown") else "TextInput"
        item: dict[str, Any] = {"type": ftype, "name": fname, "label": f.label.strip()[:60], "required": bool(f.required)}
        if ftype in ("RadioButtonsGroup", "Dropdown"):
            opts = [o.strip() for o in f.options if o.strip()]
            if not opts:
                errors.append(f"Field '{fname}' ({ftype}) requires at least one option.")
            item["data-source"] = [{"id": f"opt_{i}", "title": o[:30]} for i, o in enumerate(opts[:10], 1)]
        children.append(item)
        payload_map[fname] = f"${{form.{fname}}}"

    children.append({
        "type": "Footer",
        "label": (req.submit_label or "Submit")[:30],
        "on-click-action": {"name": "complete", "payload": payload_map},
    })

    flow_json = {
        "version": "6.0",
        "screens": [
            {
                "id": screen_id,
                "title": (req.title or "Form")[:60],
                "terminal": True,
                "layout": {"type": "SingleColumnLayout", "children": children},
            }
        ],
    }
    return {"valid": len(errors) == 0, "errors": errors, "flow_json": flow_json}
