# -*- coding: utf-8 -*-
"""Decode Forest Pharmacy: free health camps the team actually organises.

Only camps the team has entered are listed; nothing is pre-filled. Communities ask for a camp
in their area through the pharmacy help desk (category "camp").

  GET   /api/pharmacy/camps                      upcoming planned/confirmed camps (?city=)
  POST  /api/pharmacy/camps/{cid}/register       a person registers -> code CP-XXXXXX
  GET   /api/pharmacy/camps/registration         code + last 4 phone digits -> camp + status
  POST  /api/pharmacy/camps/registration/cancel
  GET   /api/pharmacy/camps/admin                staff: every camp with counts
  POST  /api/pharmacy/camps/admin                staff: add a camp
  PATCH /api/pharmacy/camps/admin/{cid}          staff: edit / confirm / cancel / mark done
  GET   /api/pharmacy/camps/admin/{cid}/registrations   staff: who registered (with phones)
  PATCH /api/pharmacy/camps/admin/registrations/{code}  staff: mark attended / no-show

Operators: SEVENSEED_ADMIN_EMAILS or PHARMACY_STAFF_EMAILS (or X-Admin-Key).
"""

import json
import secrets
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

import venture_common as vc
from app.ratelimit import check_rate_limit
from sevenseed_common import store

router = APIRouter(prefix="/api/pharmacy/camps", tags=["pharmacy-camps"])
STAFF_ENV = "PHARMACY_STAFF_EMAILS"
KINDS = {
    "general": "General health check-up",
    "eye": "Eye check-up / cataract screening",
    "diabetes_bp": "Diabetes & blood pressure screening",
    "blood_donation": "Blood donation drive",
    "women": "Women's health",
    "child": "Child health & vaccination",
    "dental": "Dental check-up",
    "ayush": "Ayurveda / yoga / AYUSH",
    "other": "Other",
}
CAMP_STATUSES = ("planned", "confirmed", "done", "cancelled")
REG_STATUSES = ("registered", "attended", "no_show", "cancelled")
_ready: set = set()


def _c():
    import automusk_router
    path = automusk_router.DB_PATH
    con = store.connect("pharmacy", path)
    if path not in _ready:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS pharmacy_camps(
                id TEXT PRIMARY KEY, title TEXT, kind TEXT, city TEXT, venue TEXT, address TEXT DEFAULT '',
                date TEXT, time TEXT DEFAULT '', organizer TEXT DEFAULT '', services TEXT DEFAULT '[]',
                contact TEXT DEFAULT '', capacity INTEGER DEFAULT 0, status TEXT, notes TEXT DEFAULT '',
                created_at TEXT, updated_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS pharmacy_camp_regs(
                code TEXT PRIMARY KEY, camp_id TEXT NOT NULL, owner_uid TEXT DEFAULT '', name TEXT, phone TEXT,
                age INTEGER DEFAULT 0, note TEXT DEFAULT '', status TEXT, created_at TEXT, updated_at TEXT)""")
        _ready.add(path)
        con = store.connect("pharmacy", path)
    return con


def _count(con, cid: str) -> int:
    r = con.execute("SELECT COUNT(*) AS n FROM pharmacy_camp_regs WHERE camp_id=? AND status IN ('registered','attended')",
                    (cid,)).fetchone()
    return int(r["n"] if r else 0)


def _camp(con, r, *, staff=False) -> dict:
    d = dict(r)
    d["services"] = json.loads(d.get("services") or "[]")
    d["kind_label"] = KINDS.get(d.get("kind"), "Health camp")
    d["registered"] = _count(con, d["id"])
    cap = int(d.get("capacity") or 0)
    d["seats_left"] = max(cap - d["registered"], 0) if cap else None
    if not staff:
        d.pop("notes", None)
    return d


class CampIn(BaseModel):
    title: str = Field(min_length=3, max_length=140)
    kind: str = "general"
    city: str = Field(min_length=2, max_length=80)
    venue: str = Field(min_length=2, max_length=160)
    address: str = Field("", max_length=300)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field("", max_length=40)
    organizer: str = Field("Decode Forest Pharmacy", max_length=120)
    services: list[str] = Field(default_factory=list, max_length=20)
    contact: str = Field("", max_length=80)
    capacity: int = Field(0, ge=0, le=100000)
    status: str = "planned"
    notes: str = Field("", max_length=2000)


class CampPatch(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=140)
    kind: Optional[str] = None
    city: Optional[str] = Field(None, min_length=2, max_length=80)
    venue: Optional[str] = Field(None, min_length=2, max_length=160)
    address: Optional[str] = Field(None, max_length=300)
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: Optional[str] = Field(None, max_length=40)
    organizer: Optional[str] = Field(None, max_length=120)
    services: Optional[list[str]] = Field(None, max_length=20)
    contact: Optional[str] = Field(None, max_length=80)
    capacity: Optional[int] = Field(None, ge=0, le=100000)
    status: Optional[str] = None
    notes: Optional[str] = Field(None, max_length=2000)


class RegIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=10, max_length=16)
    age: int = Field(0, ge=0, le=120)
    note: str = Field("", max_length=300)
    consent: bool = False


class CodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=20)
    phone_last4: str = Field(min_length=4, max_length=4)


class RegPatch(BaseModel):
    status: str


def _check_camp_fields(kind: Optional[str], status: Optional[str]) -> None:
    if kind is not None and kind not in KINDS:
        raise HTTPException(400, "Unknown camp type.")
    if status is not None and status not in CAMP_STATUSES:
        raise HTTPException(400, "Status must be planned, confirmed, done or cancelled.")


@router.get("")
def list_camps(city: str = "", kind: str = ""):
    today = vc.now()[:10]
    sql = "SELECT * FROM pharmacy_camps WHERE status IN ('planned','confirmed') AND date>=?"
    args: list = [today]
    if city.strip():
        sql += " AND LOWER(city) LIKE ?"
        args.append(f"%{city.strip().lower()}%")
    if kind in KINDS:
        sql += " AND kind=?"
        args.append(kind)
    with _c() as con:
        camps = [_camp(con, r) for r in con.execute(sql + " ORDER BY date, title", args).fetchall()]
    return {"camps": camps, "count": len(camps), "kinds": [{"key": k, "label": v} for k, v in KINDS.items()],
            "request_camp_page": "/pharmacy/ask.html?category=camp"}


@router.post("/{cid}/register")
def register(cid: str, req: RegIn, request: Request):
    check_rate_limit(request, bucket="pharmacy_camp_reg", limit=8, window_s=3600, global_limit=1000)
    if not req.consent:
        raise HTTPException(400, "Please agree that the camp team may call you about this camp.")
    phone = vc.digits(req.phone)[-10:]
    if len(phone) != 10:
        raise HTTPException(400, "Enter a 10-digit mobile number.")
    with _c() as con:
        r = con.execute("SELECT * FROM pharmacy_camps WHERE id=?", (cid,)).fetchone()
        if not r or r["status"] not in ("planned", "confirmed") or r["date"] < vc.now()[:10]:
            raise HTTPException(404, "This camp is not open for registration.")
        dup = con.execute("SELECT code FROM pharmacy_camp_regs WHERE camp_id=? AND phone=? AND status='registered'",
                          (cid, phone)).fetchone()
        if dup:
            return {"code": dup["code"], "already": True, "camp": _camp(con, r)}
        cap = int(r["capacity"] or 0)
        if cap and _count(con, cid) >= cap:
            raise HTTPException(409, "This camp is full. Ask us to tell you about the next one.")
        c = vc.code("CP")
        t = vc.now()
        con.execute("INSERT INTO pharmacy_camp_regs(code,camp_id,owner_uid,name,phone,age,note,status,created_at,updated_at)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (c, cid, vc.uid(request), vc.clean(req.name, 80), phone, req.age, vc.clean(req.note, 300),
                     "registered", t, t))
        camp = _camp(con, r)
    vc.notify_owner(vc.uid(request), "Camp registration confirmed", f"{camp['title']} on {camp['date']} — code {c}",
                    app="pharmacy", link="/pharmacy/health-camps.html")
    return {"code": c, "already": False, "camp": camp}


def _find_reg(con, code: str, last4: str):
    r = con.execute("SELECT * FROM pharmacy_camp_regs WHERE code=?", (code.strip().upper(),)).fetchone()
    if not r or not secrets.compare_digest(str(r["phone"])[-4:], vc.digits(last4)):
        raise HTTPException(404, "No registration matches that code and phone number.")
    return r


@router.get("/registration")
def registration(code: str, phone_last4: str, request: Request):
    check_rate_limit(request, bucket="pharmacy_camp_track", limit=40, window_s=600)
    with _c() as con:
        r = _find_reg(con, code, phone_last4)
        camp = con.execute("SELECT * FROM pharmacy_camps WHERE id=?", (r["camp_id"],)).fetchone()
        return {"code": r["code"], "name": r["name"], "status": r["status"],
                "camp": _camp(con, camp) if camp else None}


@router.post("/registration/cancel")
def cancel_registration(req: CodeIn, request: Request):
    check_rate_limit(request, bucket="pharmacy_camp_track", limit=40, window_s=600)
    with _c() as con:
        r = _find_reg(con, req.code, req.phone_last4)
        if r["status"] != "registered":
            raise HTTPException(400, "This registration can no longer be cancelled.")
        con.execute("UPDATE pharmacy_camp_regs SET status='cancelled', updated_at=? WHERE code=?", (vc.now(), r["code"]))
    return {"ok": True, "status": "cancelled"}


@router.get("/admin")
def admin_camps(request: Request):
    vc.require_staff(request, STAFF_ENV, what="the health camps")
    with _c() as con:
        camps = [_camp(con, r, staff=True) for r in con.execute(
            "SELECT * FROM pharmacy_camps ORDER BY date DESC, title").fetchall()]
    return {"camps": camps, "kinds": [{"key": k, "label": v} for k, v in KINDS.items()],
            "statuses": list(CAMP_STATUSES)}


@router.post("/admin")
def add_camp(c: CampIn, request: Request):
    vc.require_staff(request, STAFF_ENV, what="the health camps")
    _check_camp_fields(c.kind, c.status)
    cid = secrets.token_hex(6)
    t = vc.now()
    services = [vc.clean(s, 120) for s in c.services if vc.clean(s, 120)]
    with _c() as con:
        con.execute("INSERT INTO pharmacy_camps(id,title,kind,city,venue,address,date,time,organizer,services,contact,"
                    "capacity,status,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, vc.clean(c.title, 140), c.kind, vc.clean(c.city, 80), vc.clean(c.venue, 160),
                     vc.clean(c.address, 300), c.date, vc.clean(c.time, 40), vc.clean(c.organizer, 120),
                     json.dumps(services), vc.clean(c.contact, 80), c.capacity, c.status, c.notes.strip()[:2000], t, t))
        r = con.execute("SELECT * FROM pharmacy_camps WHERE id=?", (cid,)).fetchone()
        return _camp(con, r, staff=True)


@router.patch("/admin/{cid}")
def edit_camp(cid: str, p: CampPatch, request: Request):
    vc.require_staff(request, STAFF_ENV, what="the health camps")
    _check_camp_fields(p.kind, p.status)
    fields = p.model_dump(exclude_none=True)
    if "services" in fields:
        fields["services"] = json.dumps([vc.clean(s, 120) for s in fields["services"] if vc.clean(s, 120)])
    with _c() as con:
        r = con.execute("SELECT * FROM pharmacy_camps WHERE id=?", (cid,)).fetchone()
        if not r:
            raise HTTPException(404, "No such camp.")
        if fields:
            fields["updated_at"] = vc.now()
            con.execute(f"UPDATE pharmacy_camps SET {', '.join(k + '=?' for k in fields)} WHERE id=?",
                        (*fields.values(), cid))
        new = con.execute("SELECT * FROM pharmacy_camps WHERE id=?", (cid,)).fetchone()
        owners = []
        if p.status in ("confirmed", "cancelled") and p.status != r["status"]:
            owners = [x["owner_uid"] for x in con.execute(
                "SELECT owner_uid FROM pharmacy_camp_regs WHERE camp_id=? AND status='registered' AND owner_uid!=''",
                (cid,)).fetchall()]
        out = _camp(con, new, staff=True)
    for o in owners:
        vc.notify_owner(o, f"Camp {p.status}: {out['title']}", f"{out['date']} {out['time']} at {out['venue']}, {out['city']}",
                        app="pharmacy", link="/pharmacy/health-camps.html")
    return out


@router.get("/admin/{cid}/registrations")
def camp_registrations(cid: str, request: Request):
    vc.require_staff(request, STAFF_ENV, what="the health camps")
    with _c() as con:
        rows = [dict(r) for r in con.execute(
            "SELECT code,name,phone,age,note,status,created_at FROM pharmacy_camp_regs WHERE camp_id=? ORDER BY created_at",
            (cid,)).fetchall()]
    return {"registrations": rows, "count": len(rows)}


@router.patch("/admin/registrations/{code}")
def mark_registration(code: str, p: RegPatch, request: Request):
    vc.require_staff(request, STAFF_ENV, what="the health camps")
    if p.status not in REG_STATUSES:
        raise HTTPException(400, "Status must be registered, attended, no_show or cancelled.")
    with _c() as con:
        r = con.execute("SELECT code FROM pharmacy_camp_regs WHERE code=?", (code.upper(),)).fetchone()
        if not r:
            raise HTTPException(404, "No such registration.")
        con.execute("UPDATE pharmacy_camp_regs SET status=?, updated_at=? WHERE code=?", (p.status, vc.now(), r["code"]))
    return {"ok": True, "code": r["code"], "status": p.status}
