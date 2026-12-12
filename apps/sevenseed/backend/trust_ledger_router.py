# -*- coding: utf-8 -*-
"""AVP Trust: a public, append-only spending ledger and dated programme reports.

GET  /api/trust/ledger            every published payment, SHA-256 chained (same format the page verifies)
POST /api/trust/ledger            staff: publish a payment (a correction is a new negative entry with a note)
GET  /api/trust/reports           programme reports: period, money spent, people helped, what was done, source
POST /api/trust/reports           staff: publish a report
PATCH /api/trust/reports/{rid}    staff: withdraw a report (stays listed as withdrawn, with the reason)

Nothing is invented: both lists are empty until the trust team publishes real records.
Entries name suppliers, hospitals or schools, never the people helped. Operators:
SEVENSEED_ADMIN_EMAILS or TRUST_ADMIN_EMAILS, or X-Admin-Key.
"""
import hashlib
import json
import re
import secrets
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

import venture_common as vc
from sevenseed_common import store

router = APIRouter(prefix="/api/trust", tags=["trust-ledger"])
STAFF_ENV = "TRUST_ADMIN_EMAILS"
GENESIS = "0" * 64
_ready: set = set()
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _c():
    import automusk_router
    path = automusk_router.DB_PATH
    con = store.connect("trust", path)
    if path not in _ready:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS trust_ledger(
                id TEXT PRIMARY KEY, seq INTEGER UNIQUE NOT NULL, date TEXT NOT NULL, project TEXT NOT NULL,
                payee TEXT NOT NULL, amount_inr REAL NOT NULL, receipt_ref TEXT DEFAULT '', note TEXT DEFAULT '',
                prev TEXT NOT NULL, hash TEXT NOT NULL, created_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS trust_reports(
                id TEXT PRIMARY KEY, period_from TEXT NOT NULL, period_to TEXT NOT NULL, program TEXT NOT NULL,
                spent_inr REAL DEFAULT 0, people_helped INTEGER DEFAULT 0, services TEXT DEFAULT '',
                summary TEXT DEFAULT '', source TEXT DEFAULT '', reviewer TEXT DEFAULT '', status TEXT DEFAULT 'published',
                withdraw_reason TEXT DEFAULT '', created_at TEXT, updated_at TEXT)""")
        _ready.add(path)
        con = store.connect("trust", path)
    return con


def _num(v: float):
    """Render a number the way the browser's JSON.stringify(Number(x)) does, so fingerprints match."""
    f = float(v)
    return int(f) if f.is_integer() else f


def _canon(date, project, payee, amount, ref, prev) -> str:
    return json.dumps([date, project, payee, _num(amount), ref or "", prev], ensure_ascii=False, separators=(",", ":"))


def _hash(*a) -> str:
    return hashlib.sha256(_canon(*a).encode("utf-8")).hexdigest()


def _date(v: str, name: str) -> str:
    v = (v or "").strip()
    if not DATE.match(v):
        raise HTTPException(400, f"{name} must be a date like 2026-12-31.")
    return v


class EntryIn(BaseModel):
    date: str
    project: str = Field(min_length=2, max_length=120)
    payee: str = Field(min_length=2, max_length=120)
    amount_inr: float = Field(ge=-100_000_000, le=100_000_000)
    receipt_ref: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=300)


@router.get("/ledger")
def ledger():
    with _c() as con:
        rows = con.execute("SELECT * FROM trust_ledger ORDER BY seq").fetchall()
    entries = [{"date": r["date"], "project": r["project"], "payee": r["payee"], "amount_inr": _num(r["amount_inr"]),
                "receipt_ref": r["receipt_ref"], "note": r["note"], "prev": r["prev"], "hash": r["hash"]} for r in rows]
    return {"updated_at": rows[-1]["created_at"][:10] if rows else None, "entries": entries,
            "head": entries[-1]["hash"] if entries else GENESIS}


@router.post("/ledger")
def add_entry(e: EntryIn, request: Request):
    vc.require_staff(request, STAFF_ENV, what="the trust ledger")
    date = _date(e.date, "Date")
    if not e.amount_inr:
        raise HTTPException(400, "Amount cannot be zero.")
    note = vc.clean(e.note, 300)
    if e.amount_inr < 0 and not note:
        raise HTTPException(400, "A negative entry corrects an earlier one: add a note saying which entry and why.")
    project, payee, ref = vc.clean(e.project, 120), vc.clean(e.payee, 120), vc.clean(e.receipt_ref, 120)
    amount = round(e.amount_inr, 2)
    with _c() as con:
        last = con.execute("SELECT seq, hash FROM trust_ledger ORDER BY seq DESC LIMIT 1").fetchone()
        prev, seq = (last["hash"], last["seq"] + 1) if last else (GENESIS, 1)
        h = _hash(date, project, payee, amount, ref, prev)
        con.execute("INSERT INTO trust_ledger(id,seq,date,project,payee,amount_inr,receipt_ref,note,prev,hash,created_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?)", (secrets.token_hex(8), seq, date, project, payee, amount, ref, note, prev, h, vc.now()))
    return {"ok": True, "seq": seq, "hash": h, "prev": prev}


class ReportIn(BaseModel):
    period_from: str
    period_to: str
    program: str = Field(min_length=2, max_length=120)
    spent_inr: float = Field(default=0, ge=0, le=1_000_000_000)
    people_helped: int = Field(default=0, ge=0, le=100_000_000)
    services: str = Field(default="", max_length=600)
    summary: str = Field(default="", max_length=3000)
    source: str = Field(min_length=3, max_length=300)
    reviewer: str = Field(min_length=2, max_length=80)


class ReportPatch(BaseModel):
    status: str = Field(pattern="^(published|withdrawn)$")
    reason: str = Field(default="", max_length=300)


def _report(r) -> dict:
    return {k: r[k] for k in ("id", "period_from", "period_to", "program", "spent_inr", "people_helped", "services",
                              "summary", "source", "reviewer", "status", "withdraw_reason", "created_at")}


@router.get("/reports")
def reports(program: str = ""):
    with _c() as con:
        rows = con.execute("SELECT * FROM trust_reports ORDER BY period_to DESC, created_at DESC").fetchall()
    out = [_report(r) for r in rows if not program or r["program"].lower() == program.strip().lower()]
    live = [r for r in out if r["status"] == "published"]
    return {"reports": out, "totals": {"reports": len(live), "spent_inr": round(sum(r["spent_inr"] for r in live), 2),
                                       "people_helped": sum(r["people_helped"] for r in live)},
            "programs": sorted({r["program"] for r in out})}


@router.post("/reports")
def add_report(b: ReportIn, request: Request):
    vc.require_staff(request, STAFF_ENV, what="trust reports")
    f, t = _date(b.period_from, "Period start"), _date(b.period_to, "Period end")
    if t < f:
        raise HTTPException(400, "The period ends before it starts.")
    import datetime as _dt
    if t > (_dt.datetime.utcnow() + _dt.timedelta(hours=14)).strftime("%Y-%m-%d"):  # allow for time zones ahead of UTC
        raise HTTPException(400, "Report only on a period that has already happened.")
    rid, now = secrets.token_hex(8), vc.now()
    with _c() as con:
        con.execute("INSERT INTO trust_reports(id,period_from,period_to,program,spent_inr,people_helped,services,summary,source,"
                    "reviewer,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,'published',?,?)",
                    (rid, f, t, vc.clean(b.program, 120), round(b.spent_inr, 2), b.people_helped, vc.clean(b.services, 600),
                     b.summary.strip()[:3000], vc.clean(b.source, 300), vc.clean(b.reviewer, 80), now, now))
    return {"ok": True, "id": rid}


@router.patch("/reports/{rid}")
def patch_report(rid: str, p: ReportPatch, request: Request):
    vc.require_staff(request, STAFF_ENV, what="trust reports")
    if p.status == "withdrawn" and not p.reason.strip():
        raise HTTPException(400, "Say why the report is withdrawn; it stays visible as withdrawn.")
    with _c() as con:
        if not con.execute("SELECT 1 FROM trust_reports WHERE id=?", (rid,)).fetchone():
            raise HTTPException(404, "Report not found")
        con.execute("UPDATE trust_reports SET status=?, withdraw_reason=?, updated_at=? WHERE id=?",
                    (p.status, vc.clean(p.reason, 300) if p.status == "withdrawn" else "", vc.now(), rid))
    return {"ok": True}
