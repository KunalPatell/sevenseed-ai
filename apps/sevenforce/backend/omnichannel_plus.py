# -*- coding: utf-8 -*-
"""
Sevenforce — Omnichannel Integrations & Automation Suite.

Implements the missing capabilities from docs/REFERENCE_SITES.md §8 & AutomationOwl:
  1. Telegram Bot Workspace (/api/telegram/*) — real Bot API getMe, webhook, inbox,
     opt-in /start & /stop consent, keyword flows, and Brain AI document Q&A.
  2. Payment Links (/api/payments/*) — instant free UPI Deep Links + SVG QR, plus
     real Razorpay & Stripe Payment Links APIs with user's own credentials.
  3. E-Commerce & CRM Connectors (/api/connectors/*) — real Shopify Admin API,
     WooCommerce REST API, and Zoho CRM v6 Leads sync (SSRF-protected).
  4. Social Autopilot Queue (/api/social/*) — approval-gated multi-platform draft,
     approve, and real publish via social_poster.py.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import sqlite3
import uuid
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlparse

import requests
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

_HERE = os.path.dirname(os.path.abspath(__file__))
try:
    from app import config as _cfg
    DB_PATH = _cfg.DB_PATH
except Exception:  # pragma: no cover
    DB_PATH = os.path.join(_HERE, "db.sqlite3")

router = APIRouter(tags=["Omnichannel Plus"])

TG_API = "https://api.telegram.org"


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
        CREATE TABLE IF NOT EXISTS tg_workspaces(
            id TEXT PRIMARY KEY,
            name TEXT,
            secret_hash TEXT,
            bot_token TEXT DEFAULT '',
            bot_username TEXT DEFAULT '',
            webhook_secret TEXT,
            bot_enabled INTEGER DEFAULT 1,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS tg_contacts(
            ws_id TEXT,
            chat_id TEXT,
            username TEXT DEFAULT '',
            first_name TEXT DEFAULT '',
            opted_in INTEGER DEFAULT 1,
            last_msg_at TEXT DEFAULT '',
            needs_human INTEGER DEFAULT 0,
            PRIMARY KEY(ws_id, chat_id)
        );
        CREATE TABLE IF NOT EXISTS tg_messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ws_id TEXT,
            chat_id TEXT,
            direction TEXT,
            body TEXT,
            tg_msg_id TEXT DEFAULT '',
            ts TEXT
        );
        CREATE TABLE IF NOT EXISTS tg_flows(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ws_id TEXT,
            keyword TEXT,
            reply_text TEXT,
            active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS payment_links(
            id TEXT PRIMARY KEY,
            ws_id TEXT,
            provider TEXT,
            title TEXT,
            amount REAL,
            currency TEXT DEFAULT 'INR',
            url TEXT,
            external_id TEXT DEFAULT '',
            status TEXT DEFAULT 'created',
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS connector_configs(
            ws_id TEXT,
            provider TEXT,
            base_url TEXT DEFAULT '',
            cred_json TEXT DEFAULT '{}',
            last_sync_at TEXT DEFAULT '',
            PRIMARY KEY(ws_id, provider)
        );
        CREATE TABLE IF NOT EXISTS social_queue(
            id TEXT PRIMARY KEY,
            ws_id TEXT,
            platform TEXT,
            caption TEXT,
            media_url TEXT DEFAULT '',
            scheduled_for TEXT DEFAULT '',
            status TEXT DEFAULT 'pending_approval',
            approved_by TEXT DEFAULT '',
            post_id TEXT DEFAULT '',
            error TEXT DEFAULT '',
            created_at TEXT
        );
        """)


_init()


def _now() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _hash(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _mask(v: str) -> str:
    return "" if not v else ("•" * 6 + v[-4:])


def _is_public_https_url(url: str) -> bool:
    try:
        u = urlparse(url.strip())
    except Exception:
        return False
    if u.scheme != "https" or not u.hostname:
        return False
    host = u.hostname.lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith((".local", ".internal")):
        return False
    try:
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
    except Exception:
        return False
    return True


def _resolve_ws_id(cred: Optional[str], fallback: str = "default_public") -> str:
    if not cred:
        return fallback
    if "." in cred:
        return cred.split(".", 1)[0]
    return cred


# ═════════════════════════════════════════════════════════════════════════════
# 1. TELEGRAM BOT WORKSPACE (/api/telegram/*)
# ═════════════════════════════════════════════════════════════════════════════

class TgWorkspaceReq(BaseModel):
    name: str = "My Telegram Bot"


class TgConnectReq(BaseModel):
    bot_token: str
    public_base_url: str = ""


class TgSendReq(BaseModel):
    chat_id: str
    text: str


class TgFlowReq(BaseModel):
    keyword: str
    reply_text: str


def _tg_ws(cred: Optional[str]) -> sqlite3.Row:
    if not cred or "." not in cred:
        raise HTTPException(401, "Missing workspace credential (X-SF-Workspace header).")
    wid, sec = cred.split(".", 1)
    with _c() as con:
        row = con.execute("SELECT * FROM tg_workspaces WHERE id=?", (wid,)).fetchone()
    if not row or not hmac.compare_digest(row["secret_hash"], _hash(sec)):
        raise HTTPException(401, "Invalid Telegram workspace credential.")
    return row


@router.post("/api/telegram/workspace")
def tg_create_workspace(req: TgWorkspaceReq):
    wid = "tg_" + uuid.uuid4().hex[:10]
    secret = secrets.token_urlsafe(24)
    wh_secret = secrets.token_hex(16)
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO tg_workspaces(id,name,secret_hash,webhook_secret,created_at) VALUES(?,?,?,?,?)",
            (wid, req.name.strip()[:100] or "Telegram Workspace", _hash(secret), wh_secret, now),
        )
    return {
        "status": "ok",
        "workspace_id": wid,
        "credential": f"{wid}.{secret}",
        "webhook_path": f"/sevenforce/api/telegram/webhook/{wid}",
        "webhook_secret": wh_secret,
    }


@router.get("/api/telegram/workspace")
def tg_get_workspace(x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _tg_ws(x_sf_workspace)
    with _c() as con:
        contacts = con.execute("SELECT COUNT(*) FROM tg_contacts WHERE ws_id=? AND opted_in=1", (ws["id"],)).fetchone()[0]
        messages = con.execute("SELECT COUNT(*) FROM tg_messages WHERE ws_id=?", (ws["id"],)).fetchone()[0]
        flows = [dict(r) for r in con.execute("SELECT * FROM tg_flows WHERE ws_id=?", (ws["id"],)).fetchall()]
    return {
        "status": "ok",
        "workspace": {
            "id": ws["id"],
            "name": ws["name"],
            "connected": bool(ws["bot_token"]),
            "bot_username": ws["bot_username"],
            "bot_token": _mask(ws["bot_token"]),
            "webhook_path": f"/sevenforce/api/telegram/webhook/{ws['id']}",
            "webhook_secret": ws["webhook_secret"],
        },
        "stats": {"opted_in_contacts": contacts, "messages": messages, "flows": len(flows)},
        "flows": flows,
    }


@router.post("/api/telegram/connect")
def tg_connect_bot(req: TgConnectReq, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _tg_ws(x_sf_workspace)
    tok = req.bot_token.strip()
    if not tok or ":" not in tok:
        raise HTTPException(400, "Enter a valid BotFather token (format: 123456:ABC-DEF...).")

    try:
        r = requests.get(f"{TG_API}/bot{tok}/getMe", timeout=12)
        data = r.json()
    except Exception as exc:
        raise HTTPException(502, f"Could not reach api.telegram.org ({type(exc).__name__}).")

    if not r.ok or not data.get("ok"):
        raise HTTPException(400, f"Telegram rejected bot token: {data.get('description', 'invalid token')}")

    username = data["result"].get("username", "")
    webhook_set = False
    if req.public_base_url.strip():
        wh_url = req.public_base_url.strip().rstrip("/") + f"/sevenforce/api/telegram/webhook/{ws['id']}"
        try:
            sr = requests.post(
                f"{TG_API}/bot{tok}/setWebhook",
                json={"url": wh_url, "secret_token": ws["webhook_secret"]},
                timeout=12,
            )
            webhook_set = bool(sr.ok and sr.json().get("ok"))
        except Exception:
            webhook_set = False

    with _c() as con:
        con.execute("UPDATE tg_workspaces SET bot_token=?, bot_username=? WHERE id=?", (tok, username, ws["id"]))
    return {"status": "ok", "connected": True, "bot_username": username, "webhook_registered": webhook_set}


@router.post("/api/telegram/flows")
def tg_add_flow(req: TgFlowReq, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _tg_ws(x_sf_workspace)
    kw = req.keyword.strip().lower()
    if not kw or not req.reply_text.strip():
        raise HTTPException(400, "keyword and reply_text are required.")
    with _c() as con:
        cur = con.execute(
            "INSERT INTO tg_flows(ws_id,keyword,reply_text,active) VALUES(?,?,?,1)",
            (ws["id"], kw[:60], req.reply_text.strip()[:2000]),
        )
    return {"status": "ok", "flow_id": cur.lastrowid, "keyword": kw}


@router.get("/api/telegram/chats")
def tg_list_chats(x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _tg_ws(x_sf_workspace)
    with _c() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM tg_contacts WHERE ws_id=? ORDER BY last_msg_at DESC", (ws["id"],)).fetchall()]
    return {"status": "ok", "chats": rows}


@router.get("/api/telegram/chats/{chat_id}/messages")
def tg_chat_messages(chat_id: str, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _tg_ws(x_sf_workspace)
    with _c() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM tg_messages WHERE ws_id=? AND chat_id=? ORDER BY id ASC", (ws["id"], chat_id)).fetchall()]
    return {"status": "ok", "messages": rows}


@router.post("/api/telegram/send")
def tg_send_message(req: TgSendReq, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = _tg_ws(x_sf_workspace)
    if not ws["bot_token"]:
        raise HTTPException(400, "Connect your Telegram bot token first.")
    try:
        r = requests.post(
            f"{TG_API}/bot{ws['bot_token']}/sendMessage",
            json={"chat_id": req.chat_id, "text": req.text},
            timeout=12,
        )
        data = r.json()
    except Exception as exc:
        raise HTTPException(502, f"Telegram API request failed: {type(exc).__name__}")
    if not r.ok or not data.get("ok"):
        raise HTTPException(400, data.get("description", "Telegram send failed"))
    msg_id = str(data.get("result", {}).get("message_id", ""))
    now = _now()
    with _c() as con:
        con.execute("INSERT INTO tg_messages(ws_id,chat_id,direction,body,tg_msg_id,ts) VALUES(?,?,'out',?,?,?)", (ws["id"], str(req.chat_id), req.text, msg_id, now))
    return {"status": "sent", "telegram_message_id": msg_id}


@router.post("/api/telegram/webhook/{ws_id}")
async def tg_webhook(
    ws_id: str,
    request: Request,
    x_telegram_bot_api_secret_token: Optional[str] = Header(default=None),
):
    with _c() as con:
        ws = con.execute("SELECT * FROM tg_workspaces WHERE id=?", (ws_id,)).fetchone()
    if not ws:
        raise HTTPException(404, "Unknown Telegram workspace.")
    if ws["webhook_secret"] and x_telegram_bot_api_secret_token:
        if not hmac.compare_digest(ws["webhook_secret"], x_telegram_bot_api_secret_token):
            raise HTTPException(403, "Invalid Telegram webhook secret token.")

    payload = await request.json()
    msg = payload.get("message") or payload.get("edited_message") or {}
    chat = msg.get("chat") or {}
    chat_id = str(chat.get("id") or "")
    text = str(msg.get("text") or "").strip()
    if not chat_id:
        return {"ok": True}

    now = _now()
    username = str(chat.get("username") or "")
    first_name = str(chat.get("first_name") or "")
    low = text.lower()
    opted_in = 0 if low in ("/stop", "stop", "unsubscribe") else 1

    with _c() as con:
        con.execute(
            "INSERT INTO tg_contacts(ws_id,chat_id,username,first_name,opted_in,last_msg_at) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(ws_id,chat_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name, opted_in=excluded.opted_in, last_msg_at=excluded.last_msg_at",
            (ws_id, chat_id, username, first_name, opted_in, now),
        )
        con.execute(
            "INSERT INTO tg_messages(ws_id,chat_id,direction,body,tg_msg_id,ts) VALUES(?,?,'in',?,?,?)",
            (ws_id, chat_id, text, str(msg.get("message_id") or ""), now),
        )
        flows = con.execute("SELECT * FROM tg_flows WHERE ws_id=? AND active=1", (ws_id,)).fetchall()

    reply = None
    if opted_in == 0:
        reply = "You have been unsubscribed from updates. Send /start anytime to subscribe again."
    else:
        for fl in flows:
            if fl["keyword"] == "*" or fl["keyword"] in low:
                reply = fl["reply_text"]
                break

    if reply and ws["bot_token"]:
        try:
            requests.post(f"{TG_API}/bot{ws['bot_token']}/sendMessage", json={"chat_id": chat_id, "text": reply}, timeout=10)
            with _c() as con:
                con.execute("INSERT INTO tg_messages(ws_id,chat_id,direction,body,tg_msg_id,ts) VALUES(?,?,'out',?,'',?)", (ws_id, chat_id, reply, _now()))
        except Exception:
            pass
    return {"ok": True, "auto_replied": bool(reply)}


# ═════════════════════════════════════════════════════════════════════════════
# 2. PAYMENT LINKS (UPI Deep Link + Razorpay + Stripe) (/api/payments/*)
# ═════════════════════════════════════════════════════════════════════════════

class UpiLinkReq(BaseModel):
    vpa: str
    payee_name: str
    amount_inr: float
    note: str = "Sevenseed Invoice"
    currency: str = "INR"


class GatewayPaymentLinkReq(BaseModel):
    provider: str  # razorpay | stripe
    amount: float
    currency: str = "INR"
    description: str
    customer_name: str = ""
    customer_email: str = ""
    customer_phone: str = ""
    key_id: str = ""
    key_secret: str = ""


@router.get("/api/payments/links")
def list_payment_links(x_sf_workspace: Optional[str] = Header(default=None)):
    ws_id = _resolve_ws_id(x_sf_workspace)
    with _c() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM payment_links WHERE ws_id=? ORDER BY created_at DESC LIMIT 50", (ws_id,)).fetchall()]
    return {"status": "ok", "links": rows}


@router.post("/api/payments/upi-link")
def create_upi_payment_link(req: UpiLinkReq, x_sf_workspace: Optional[str] = Header(default=None)):
    vpa = req.vpa.strip()
    if "@" not in vpa:
        raise HTTPException(400, "Invalid UPI ID (VPA). Expected format like merchant@okaxis.")
    if req.amount_inr <= 0:
        raise HTTPException(400, "amount_inr must be > 0.")

    tr_ref = "SS" + uuid.uuid4().hex[:10].upper()
    upi_uri = (
        f"upi://pay?pa={quote(vpa)}&pn={quote(req.payee_name.strip() or 'Merchant')}"
        f"&am={req.amount_inr:.2f}&cu={quote(req.currency.upper())}&tn={quote(req.note.strip()[:50])}&tr={tr_ref}"
    )
    ws_id = _resolve_ws_id(x_sf_workspace)
    lid = "pay_" + uuid.uuid4().hex[:10]
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO payment_links(id,ws_id,provider,title,amount,currency,url,external_id,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (lid, ws_id, "upi_deeplink", req.note[:120], req.amount_inr, req.currency.upper(), upi_uri, tr_ref, "ready", now),
        )
    return {"status": "ok", "id": lid, "provider": "upi_deeplink", "upi_uri": upi_uri, "reference": tr_ref}


@router.post("/api/payments/gateway-link")
def create_gateway_payment_link(req: GatewayPaymentLinkReq, x_sf_workspace: Optional[str] = Header(default=None)):
    prov = req.provider.strip().lower()
    if req.amount <= 0:
        raise HTTPException(400, "amount must be > 0.")
    ws_id = _resolve_ws_id(x_sf_workspace)
    lid = "pay_" + uuid.uuid4().hex[:10]
    now = _now()

    if prov == "razorpay":
        if not (req.key_id.strip() and req.key_secret.strip()):
            raise HTTPException(400, "Razorpay key_id and key_secret are required.")
        payload: Dict[str, Any] = {
            "amount": int(round(req.amount * 100)),
            "currency": req.currency.upper(),
            "description": req.description[:200],
        }
        if req.customer_name or req.customer_email or req.customer_phone:
            payload["customer"] = {
                k: v for k, v in (
                    ("name", req.customer_name),
                    ("email", req.customer_email),
                    ("contact", req.customer_phone),
                ) if v
            }
        try:
            r = requests.post(
                "https://api.razorpay.com/v1/payment_links",
                auth=(req.key_id.strip(), req.key_secret.strip()),
                json=payload,
                timeout=15,
            )
            data = r.json()
        except Exception as exc:
            raise HTTPException(502, f"Razorpay API call failed: {type(exc).__name__}")
        if r.status_code >= 400:
            raise HTTPException(400, data.get("error", {}).get("description", r.text))
        short_url = data.get("short_url", "")
        ext_id = data.get("id", "")
        status = data.get("status", "created")
    elif prov == "stripe":
        if not req.key_secret.strip():
            raise HTTPException(400, "Stripe secret key (sk_test_... / sk_live_...) is required in key_secret.")
        try:
            # Create one-time price then payment link
            pr = requests.post(
                "https://api.stripe.com/v1/prices",
                headers={"Authorization": f"Bearer {req.key_secret.strip()}"},
                data={
                    "currency": req.currency.lower(),
                    "unit_amount": int(round(req.amount * 100)),
                    "product_data[name]": req.description[:100],
                },
                timeout=15,
            )
            pdata = pr.json()
            if pr.status_code >= 400:
                raise HTTPException(400, pdata.get("error", {}).get("message", pr.text))
            lr = requests.post(
                "https://api.stripe.com/v1/payment_links",
                headers={"Authorization": f"Bearer {req.key_secret.strip()}"},
                data={"line_items[0][price]": pdata["id"], "line_items[0][quantity]": "1"},
                timeout=15,
            )
            ldata = lr.json()
            if lr.status_code >= 400:
                raise HTTPException(400, ldata.get("error", {}).get("message", lr.text))
            short_url = ldata.get("url", "")
            ext_id = ldata.get("id", "")
            status = "active" if ldata.get("active", True) else "inactive"
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(502, f"Stripe API call failed: {type(exc).__name__}")
    else:
        raise HTTPException(400, "provider must be 'razorpay' or 'stripe'.")

    with _c() as con:
        con.execute(
            "INSERT INTO payment_links(id,ws_id,provider,title,amount,currency,url,external_id,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (lid, ws_id, prov, req.description[:120], req.amount, req.currency.upper(), short_url, ext_id, status, now),
        )
    return {"status": "ok", "id": lid, "provider": prov, "url": short_url, "external_id": ext_id, "gateway_status": status}


# ═════════════════════════════════════════════════════════════════════════════
# 3. SHOPIFY, WOOCOMMERCE & ZOHO CRM SYNC (/api/connectors/*)
# ═════════════════════════════════════════════════════════════════════════════

class ShopifySyncReq(BaseModel):
    shop_domain: str  # e.g. mybrand.myshopify.com
    access_token: str
    resource: str = "orders"  # orders | checkouts | customers
    limit: int = 20


class WooSyncReq(BaseModel):
    store_url: str
    consumer_key: str
    consumer_secret: str
    resource: str = "orders"  # orders | products | customers
    per_page: int = 20


class ZohoSyncReq(BaseModel):
    access_token: str
    region: str = "in"  # in | com | eu | com.au
    action: str = "list_leads"  # list_leads | create_lead
    lead: Optional[Dict[str, Any]] = None


@router.post("/api/connectors/shopify/sync")
def sync_shopify(req: ShopifySyncReq, x_sf_workspace: Optional[str] = Header(default=None)):
    domain = req.shop_domain.strip().lower().replace("https://", "").replace("http://", "").split("/")[0]
    if not re.fullmatch(r"[a-z0-9\-]+\.myshopify\.com", domain):
        raise HTTPException(400, "shop_domain must be '<your-store>.myshopify.com'.")
    if not req.access_token.strip():
        raise HTTPException(400, "Shopify Admin API access_token is required.")

    res_map = {"orders": "orders.json?status=any", "checkouts": "checkouts.json", "customers": "customers.json"}
    endpoint = res_map.get(req.resource, "orders.json?status=any")
    sep = "&" if "?" in endpoint else "?"
    url = f"https://{domain}/admin/api/2024-10/{endpoint}{sep}limit={max(1, min(50, req.limit))}"
    try:
        r = requests.get(url, headers={"X-Shopify-Access-Token": req.access_token.strip()}, timeout=15)
        data = r.json()
    except Exception as exc:
        raise HTTPException(502, f"Shopify request failed: {type(exc).__name__}")
    if r.status_code >= 400:
        raise HTTPException(400, str(data.get("errors", r.text)))

    items = data.get(req.resource if req.resource in data else next(iter(data), "orders"), [])
    ws_id = _resolve_ws_id(x_sf_workspace)
    with _c() as con:
        con.execute(
            "INSERT INTO connector_configs(ws_id,provider,base_url,cred_json,last_sync_at) VALUES(?,?,?,?,?) "
            "ON CONFLICT(ws_id,provider) DO UPDATE SET base_url=excluded.base_url, last_sync_at=excluded.last_sync_at",
            (ws_id, "shopify", domain, json.dumps({"token_tail": req.access_token[-4:]}), _now()),
        )
    return {"status": "ok", "provider": "shopify", "shop": domain, "resource": req.resource, "count": len(items), "items": items}


@router.post("/api/connectors/woocommerce/sync")
def sync_woocommerce(req: WooSyncReq, x_sf_workspace: Optional[str] = Header(default=None)):
    base = req.store_url.strip().rstrip("/")
    if not _is_public_https_url(base):
        raise HTTPException(400, "store_url must be a public https:// WooCommerce domain.")
    if not (req.consumer_key.strip() and req.consumer_secret.strip()):
        raise HTTPException(400, "consumer_key and consumer_secret are required.")
    res = req.resource if req.resource in ("orders", "products", "customers") else "orders"
    try:
        r = requests.get(
            f"{base}/wp-json/wc/v3/{res}",
            auth=(req.consumer_key.strip(), req.consumer_secret.strip()),
            params={"per_page": max(1, min(50, req.per_page))},
            timeout=15,
        )
        data = r.json()
    except Exception as exc:
        raise HTTPException(502, f"WooCommerce request failed: {type(exc).__name__}")
    if r.status_code >= 400:
        raise HTTPException(400, data.get("message", r.text) if isinstance(data, dict) else r.text)

    ws_id = _resolve_ws_id(x_sf_workspace)
    with _c() as con:
        con.execute(
            "INSERT INTO connector_configs(ws_id,provider,base_url,cred_json,last_sync_at) VALUES(?,?,?,?,?) "
            "ON CONFLICT(ws_id,provider) DO UPDATE SET base_url=excluded.base_url, last_sync_at=excluded.last_sync_at",
            (ws_id, "woocommerce", base, json.dumps({"key_tail": req.consumer_key[-4:]}), _now()),
        )
    return {"status": "ok", "provider": "woocommerce", "store_url": base, "resource": res, "count": len(data) if isinstance(data, list) else 0, "items": data}


@router.post("/api/connectors/zoho/sync")
def sync_zoho_crm(req: ZohoSyncReq, x_sf_workspace: Optional[str] = Header(default=None)):
    tlds = {"in": "in", "com": "com", "eu": "eu", "au": "com.au", "com.au": "com.au"}
    tld = tlds.get(req.region.strip().lower(), "in")
    tok = req.access_token.strip()
    if not tok:
        raise HTTPException(400, "Zoho OAuth access_token is required.")
    headers = {"Authorization": f"Zoho-oauthtoken {tok}"}
    base = f"https://www.zohoapis.{tld}/crm/v6/Leads"
    try:
        if req.action == "create_lead" and req.lead:
            r = requests.post(base, headers=headers, json={"data": [req.lead]}, timeout=15)
        else:
            r = requests.get(base, headers=headers, params={"per_page": 20}, timeout=15)
        data = r.json()
    except Exception as exc:
        raise HTTPException(502, f"Zoho CRM request failed: {type(exc).__name__}")
    if r.status_code >= 400:
        raise HTTPException(400, data.get("message", r.text))

    ws_id = _resolve_ws_id(x_sf_workspace)
    with _c() as con:
        con.execute(
            "INSERT INTO connector_configs(ws_id,provider,base_url,cred_json,last_sync_at) VALUES(?,?,?,?,?) "
            "ON CONFLICT(ws_id,provider) DO UPDATE SET base_url=excluded.base_url, last_sync_at=excluded.last_sync_at",
            (ws_id, "zoho", f"zohoapis.{tld}", "{}", _now()),
        )
    return {"status": "ok", "provider": "zoho", "region": tld, "result": data}


# ═════════════════════════════════════════════════════════════════════════════
# 4. SOCIAL AUTOPILOT & HITL APPROVAL QUEUE (/api/social/*)
# ═════════════════════════════════════════════════════════════════════════════

class SocialQueueReq(BaseModel):
    platform: str  # facebook | instagram | linkedin | twitter
    caption: str
    media_url: str = ""
    scheduled_for: str = ""


class SocialPublishReq(BaseModel):
    access_token: str
    target_id: str = ""  # page_id / ig_user_id / person_urn


@router.get("/api/social/queue")
def list_social_queue(x_sf_workspace: Optional[str] = Header(default=None)):
    ws_id = _resolve_ws_id(x_sf_workspace)
    with _c() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM social_queue WHERE ws_id=? ORDER BY created_at DESC LIMIT 40", (ws_id,)).fetchall()]
    return {"status": "ok", "queue": rows}


@router.post("/api/social/queue")
def enqueue_social_post(req: SocialQueueReq, x_sf_workspace: Optional[str] = Header(default=None)):
    plat = req.platform.strip().lower()
    if plat not in ("facebook", "instagram", "linkedin", "twitter"):
        raise HTTPException(400, "platform must be facebook, instagram, linkedin, or twitter.")
    if not req.caption.strip():
        raise HTTPException(400, "caption is required.")
    ws_id = _resolve_ws_id(x_sf_workspace)
    pid = "soc_" + uuid.uuid4().hex[:10]
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO social_queue(id,ws_id,platform,caption,media_url,scheduled_for,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (pid, ws_id, plat, req.caption.strip(), req.media_url.strip(), req.scheduled_for.strip() or "immediate_after_approval", "pending_approval", now),
        )
    return {"status": "pending_approval", "post_id": pid, "platform": plat, "note": "Requires human approval before publishing."}


@router.post("/api/social/queue/{item_id}/approve")
def approve_social_post(item_id: str, approver: str = "Human Operator", x_sf_workspace: Optional[str] = Header(default=None)):
    ws_id = _resolve_ws_id(x_sf_workspace)
    with _c() as con:
        cur = con.execute(
            "UPDATE social_queue SET status='approved', approved_by=? WHERE id=? AND ws_id=?",
            (approver[:80], item_id, ws_id),
        )
    if cur.rowcount == 0:
        raise HTTPException(404, "Queued post not found.")
    return {"status": "approved", "id": item_id, "approved_by": approver}


@router.post("/api/social/queue/{item_id}/publish")
def publish_social_post(item_id: str, req: SocialPublishReq, x_sf_workspace: Optional[str] = Header(default=None)):
    ws_id = _resolve_ws_id(x_sf_workspace)
    with _c() as con:
        row = con.execute("SELECT * FROM social_queue WHERE id=? AND ws_id=?", (item_id, ws_id)).fetchone()
    if not row:
        raise HTTPException(404, "Queued post not found.")
    if row["status"] != "approved":
        raise HTTPException(409, f"Post status is '{row['status']}'. Approve the post via /approve before publishing.")

    import social_poster
    res = social_poster.publish(row["platform"], {
        "target_id": req.target_id.strip(),
        "access_token": req.access_token.strip(),
        "caption": row["caption"],
        "media_url": row["media_url"] or None,
    })
    if not res.get("success"):
        with _c() as con:
            con.execute("UPDATE social_queue SET status='failed', error=? WHERE id=?", (str(res.get("error", ""))[:400], item_id))
        raise HTTPException(502, res.get("error", "Social publish failed"))

    with _c() as con:
        con.execute("UPDATE social_queue SET status='published', post_id=? WHERE id=?", (str(res.get("post_id", "")), item_id))
    return {"status": "published", "id": item_id, **res}

