# -*- coding: utf-8 -*-
"""A request desk any venture can mount: people ask for help, the team works the queue.

make_desk(...) returns a FastAPI router with:
  POST  {base}                 create a request (visitor or signed in) -> public code
  GET   {base}/track           code + last 4 digits of the phone -> status and history
  POST  {base}/cancel          the requester cancels
  GET   {base}/mine            the signed-in account's requests
  GET   {base}/admin           staff queue with counts      (staff only)
  GET   {base}/admin/{id}      one request with photos        (staff only)
  PATCH {base}/admin/{id}      status, message to requester, private note (staff only)

Staff are emailed about new requests (notifications.notify_staff); signed-in
requesters get account notifications when their request moves.
"""

import json
import re
import secrets
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

import venture_common as vc
from app.ratelimit import check_rate_limit
from sevenseed_common import store


def make_desk(*, slug: str, base: str, table: str, code_prefix: str, staff_env: str, venture: str,
              statuses: dict[str, str], open_statuses: tuple[str, ...], categories: dict[str, str],
              page: str, desk_page: str, noun: str = "request") -> APIRouter:
    router = APIRouter(tags=[f"{slug}-desk"])
    ready: set = set()
    first = next(iter(statuses))

    def _path() -> str:
        import automusk_router
        return automusk_router.DB_PATH

    def _c():
        path = _path()
        con = store.connect(slug, path)
        if path not in ready:
            with con:
                con.execute(f"""CREATE TABLE IF NOT EXISTS {table}(
                    id TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL, owner_uid TEXT DEFAULT '', name TEXT, phone TEXT,
                    email TEXT DEFAULT '', city TEXT, pincode TEXT DEFAULT '', category TEXT, title TEXT, details TEXT DEFAULT '',
                    amount REAL DEFAULT 0, extra TEXT DEFAULT '{{}}', status TEXT, staff_note TEXT DEFAULT '',
                    history TEXT DEFAULT '[]', created_at TEXT, updated_at TEXT)""")
                con.execute(f"""CREATE TABLE IF NOT EXISTS {table}_photos(
                    request_id TEXT NOT NULL, n INTEGER NOT NULL, data TEXT, PRIMARY KEY(request_id, n))""")
            ready.add(path)
            con = store.connect(slug, path)
        return con

    def _row(con, r, *, staff=False, photos=False) -> dict:
        d = dict(r)
        d["history"] = json.loads(d.get("history") or "[]")
        d["extra"] = json.loads(d.get("extra") or "{}")
        d["status_label"] = statuses.get(d["status"], d["status"])
        d["category_label"] = categories.get(d["category"], d["category"])
        if photos:
            d["photos"] = [p["data"] for p in con.execute(
                f"SELECT data FROM {table}_photos WHERE request_id=? ORDER BY n", (d["id"],)).fetchall()]
        if not staff:
            for k in ("owner_uid", "staff_note"):
                d.pop(k, None)
        return d

    def _log(con, r, status: str, note: str, **extra) -> None:
        hist = json.loads(r["history"] or "[]")
        hist.append({"at": vc.now(), "status": status, "note": note[:300]})
        sets, vals = ["status=?", "history=?", "updated_at=?"], [status, json.dumps(hist[-60:]), vc.now()]
        for k, v in extra.items():
            sets.append(f"{k}=?")
            vals.append(v)
        con.execute(f"UPDATE {table} SET {', '.join(sets)} WHERE id=?", (*vals, r["id"]))

    def _find(con, code: str, last4: str):
        l4 = vc.digits(last4)[-4:]
        r = con.execute(f"SELECT * FROM {table} WHERE code=?", (code.strip().upper(),)).fetchone()
        if not r or len(l4) < 4 or not r["phone"].endswith(l4):
            raise HTTPException(404, f"No {noun} matches that code and phone number.")
        return r

    class NewReq(BaseModel):
        name: str = Field(min_length=2, max_length=80)
        phone: str = Field(min_length=8, max_length=20)
        email: str = Field(default="", max_length=120)
        city: str = Field(min_length=2, max_length=60)
        pincode: str = Field(default="", max_length=10)
        category: str
        title: str = Field(min_length=3, max_length=160)
        details: str = Field(default="", max_length=4000)
        amount: float = Field(default=0, ge=0, le=100_000_000)
        extra: dict[str, str] = Field(default_factory=dict)
        photos: list[str] = Field(default_factory=list)
        consent: bool = False

    @router.get(f"{base}/meta")
    def meta(request: Request):
        return {"statuses": [{"key": k, "label": v} for k, v in statuses.items()],
                "categories": [{"key": k, "label": v} for k, v in categories.items()],
                "is_staff": vc.is_staff(request, staff_env)}

    @router.post(base)
    def create(req: NewReq, request: Request):
        check_rate_limit(request, bucket=f"{slug}_desk_new", limit=6, window_s=3600, global_limit=500)
        if not req.consent:
            raise HTTPException(400, "Please agree that the team may contact you about this.")
        if req.category not in categories:
            raise HTTPException(400, "Choose what kind of help you need.")
        phone = vc.digits(req.phone)
        if not 10 <= len(phone) <= 13:
            raise HTTPException(400, "Enter a valid phone number.")
        if req.email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", req.email):
            raise HTTPException(400, "Enter a valid email or leave it empty.")
        photos = vc.check_photos(req.photos)
        extra = {vc.clean(k, 40): vc.clean(v, 300) for k, v in list(req.extra.items())[:20] if vc.clean(k)}
        rid, code, t = secrets.token_hex(8), vc.code(code_prefix), vc.now()
        owner = vc.uid(request)
        with _c() as con:
            con.execute(f"INSERT INTO {table}(id,code,owner_uid,name,phone,email,city,pincode,category,title,details,amount,extra,"
                        "status,history,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (rid, code, owner, vc.clean(req.name, 80), phone, req.email.strip(), vc.clean(req.city, 60),
                         vc.clean(req.pincode, 10), req.category, vc.clean(req.title, 160), req.details.strip()[:4000],
                         req.amount, json.dumps(extra), first,
                         json.dumps([{"at": t, "status": first, "note": statuses[first]}]), t, t))
            for i, p in enumerate(photos):
                con.execute(f"INSERT INTO {table}_photos(request_id,n,data) VALUES(?,?,?)", (rid, i, p))
        vc.notify_staff(f"New {noun} {code}: {categories[req.category]} — {req.title[:80]}",
                        f"{req.name} ({phone}{', ' + req.email if req.email else ''}), {req.city} {req.pincode}\n\n"
                        f"{req.title}\n{req.details}\n" + "".join(f"\n{k}: {v}" for k, v in extra.items()) +
                        (f"\nAmount: Rs {req.amount:,.0f}" if req.amount else "") + f"\n\nOpen the desk: {desk_page}", staff_env)
        vc.notify_owner(owner, f"{noun.capitalize()} {code} received", f"{req.title}. We'll contact you on {phone}.",
                        app=venture, link=f"{page}#track={code}")
        return {"ok": True, "code": code, "status": first, "status_label": statuses[first]}

    @router.get(f"{base}/track")
    def track(code: str, phone_last4: str, request: Request):
        check_rate_limit(request, bucket=f"{slug}_desk_track", limit=40, window_s=600)
        with _c() as con:
            d = _row(con, _find(con, code, phone_last4))
        for k in ("phone", "email"):
            d.pop(k, None)
        return d

    class CodeReq(BaseModel):
        code: str
        phone_last4: str

    @router.post(f"{base}/cancel")
    def cancel(req: CodeReq, request: Request):
        check_rate_limit(request, bucket=f"{slug}_desk_track", limit=40, window_s=600)
        with _c() as con:
            r = _find(con, req.code, req.phone_last4)
            if r["status"] not in open_statuses:
                raise HTTPException(409, f"This {noun} is already closed.")
            _log(con, r, "cancelled", "Cancelled by the requester")
        return {"ok": True}

    @router.get(f"{base}/mine")
    def mine(request: Request):
        u = vc.uid(request)
        if not u:
            raise HTTPException(401, "Sign in to see your requests.")
        with _c() as con:
            return {"requests": [_row(con, r) for r in con.execute(
                f"SELECT * FROM {table} WHERE owner_uid=? ORDER BY created_at DESC LIMIT 100", (u,)).fetchall()]}

    @router.get(f"{base}/admin")
    def admin_list(request: Request, status: str = "", category: str = "", q: str = ""):
        vc.require_staff(request, staff_env, what=venture)
        where, args = [], []
        if status:
            where.append("status=?")
            args.append(status)
        if category:
            where.append("category=?")
            args.append(category)
        if q:
            where.append("(code LIKE ? OR name LIKE ? OR city LIKE ? OR title LIKE ? OR phone LIKE ?)")
            args += [f"%{q}%"] * 5
        sql = f"SELECT * FROM {table}" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY created_at DESC LIMIT 300"
        with _c() as con:
            rows = [_row(con, r, staff=True) for r in con.execute(sql, args).fetchall()]
            counts = {s: 0 for s in statuses}
            for r in con.execute(f"SELECT status, COUNT(*) AS n FROM {table} GROUP BY status").fetchall():
                counts[r["status"]] = r["n"]
        return {"requests": rows, "counts": counts}

    @router.get(f"{base}/admin/{{rid}}")
    def admin_get(rid: str, request: Request):
        vc.require_staff(request, staff_env, what=venture)
        with _c() as con:
            r = con.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone()
            if not r:
                raise HTTPException(404, "Not found")
            return _row(con, r, staff=True, photos=True)

    class Update(BaseModel):
        status: Optional[str] = None
        note: str = Field(default="", max_length=300)
        staff_note: Optional[str] = Field(default=None, max_length=4000)

    @router.patch(f"{base}/admin/{{rid}}")
    def admin_update(rid: str, u: Update, request: Request):
        vc.require_staff(request, staff_env, what=venture)
        if u.status and u.status not in statuses:
            raise HTTPException(400, "Unknown status")
        with _c() as con:
            r = con.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone()
            if not r:
                raise HTTPException(404, "Not found")
            status = u.status or r["status"]
            note = u.note or (statuses[status] if u.status and u.status != r["status"] else "")
            extra = {"staff_note": u.staff_note} if u.staff_note is not None else {}
            if note:
                _log(con, r, status, note, **extra)
            elif extra:
                con.execute(f"UPDATE {table} SET staff_note=?, updated_at=? WHERE id=?", (u.staff_note, vc.now(), rid))
        if note:
            vc.notify_owner(r["owner_uid"], f"{noun.capitalize()} {r['code']}: {statuses[status]}", note,
                            app=venture, link=f"{page}#track={r['code']}")
        return {"ok": True}

    return router
