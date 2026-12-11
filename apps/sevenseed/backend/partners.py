# -*- coding: utf-8 -*-
"""A professionals network any venture can mount: people apply to work with us, the team verifies them.

make_partners(...) returns (router, helpers) with:
  POST  {base}/apply               a professional applies -> code (status pending)
  GET   {base}/status              code + last 4 phone digits -> application status
  GET   {base}/public              verified partners who agreed to be listed (only if public_listing=True)
  GET   {base}/admin               staff: applications, filter by status/kind/city
  PATCH {base}/admin/{pid}         staff: verify / reject / pause, private note

Nobody is listed or assigned work until a team member marks them verified after checking
their documents. Phone numbers are shown publicly only for partners who opted in to listing.
"""

import secrets
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

import venture_common as vc
from app.ratelimit import check_rate_limit
from sevenseed_common import store

STATUSES = ("pending", "verified", "rejected", "paused")


def make_partners(*, slug: str, base: str, table: str, code_prefix: str, staff_env: str, venture: str,
                  kinds: dict[str, str], noun: str, desk_page: str, public_listing: bool = False):
    router = APIRouter(tags=[f"{slug}-partners"])
    ready: set = set()

    def _c():
        import automusk_router
        path = automusk_router.DB_PATH
        con = store.connect(slug, path)
        if path not in ready:
            with con:
                con.execute(f"""CREATE TABLE IF NOT EXISTS {table}(
                    id TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL, owner_uid TEXT DEFAULT '', name TEXT, phone TEXT,
                    email TEXT DEFAULT '', city TEXT, pincode TEXT DEFAULT '', areas TEXT DEFAULT '', kind TEXT,
                    experience_years INTEGER DEFAULT 0, registration_no TEXT DEFAULT '', languages TEXT DEFAULT '',
                    about TEXT DEFAULT '', availability TEXT DEFAULT '', list_publicly INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'pending', staff_note TEXT DEFAULT '', created_at TEXT, updated_at TEXT)""")
            ready.add(path)
            con = store.connect(slug, path)
        return con

    def _row(r, *, staff=False) -> dict:
        d = dict(r)
        d["kind_label"] = kinds.get(d.get("kind"), d.get("kind"))
        d["list_publicly"] = bool(d.get("list_publicly"))
        if not staff:
            for k in ("owner_uid", "staff_note", "email", "registration_no", "pincode"):
                d.pop(k, None)
        return d

    class Apply(BaseModel):
        name: str = Field(min_length=2, max_length=80)
        phone: str = Field(min_length=10, max_length=16)
        email: str = Field("", max_length=120)
        city: str = Field(min_length=2, max_length=80)
        pincode: str = Field("", max_length=10)
        areas: str = Field("", max_length=300)
        kind: str
        experience_years: int = Field(0, ge=0, le=70)
        registration_no: str = Field("", max_length=80)
        languages: str = Field("", max_length=120)
        about: str = Field("", max_length=1500)
        availability: str = Field("", max_length=200)
        list_publicly: bool = False
        consent: bool = False

    class CodeQ(BaseModel):
        code: str
        phone_last4: str

    class Patch(BaseModel):
        status: Optional[str] = None
        staff_note: Optional[str] = Field(None, max_length=2000)

    @router.get(f"{base}/meta")
    def meta(request: Request):
        return {"kinds": [{"key": k, "label": v} for k, v in kinds.items()], "public_listing": public_listing,
                "is_staff": vc.is_staff(request, staff_env)}

    @router.post(f"{base}/apply")
    def apply(a: Apply, request: Request):
        check_rate_limit(request, bucket=f"{slug}_partner_apply", limit=5, window_s=3600, global_limit=300)
        if not a.consent:
            raise HTTPException(400, "Please agree that the team may call you and check your documents.")
        if a.kind not in kinds:
            raise HTTPException(400, "Choose what kind of work you do.")
        phone = vc.digits(a.phone)[-10:]
        if len(phone) != 10:
            raise HTTPException(400, "Enter a 10-digit mobile number.")
        with _c() as con:
            dup = con.execute(f"SELECT code FROM {table} WHERE phone=? AND kind=? AND status IN ('pending','verified')",
                              (phone, a.kind)).fetchone()
            if dup:
                return {"code": dup["code"], "already": True}
            pid, c, t = secrets.token_hex(6), vc.code(code_prefix), vc.now()
            con.execute(f"INSERT INTO {table}(id,code,owner_uid,name,phone,email,city,pincode,areas,kind,experience_years,"
                        "registration_no,languages,about,availability,list_publicly,status,created_at,updated_at)"
                        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (pid, c, vc.uid(request), vc.clean(a.name, 80), phone, vc.clean(a.email, 120).lower(),
                         vc.clean(a.city, 80), vc.digits(a.pincode)[:6], vc.clean(a.areas, 300), a.kind, a.experience_years,
                         vc.clean(a.registration_no, 80), vc.clean(a.languages, 120), a.about.strip()[:1500],
                         vc.clean(a.availability, 200), int(a.list_publicly and public_listing), "pending", t, t))
        vc.notify_staff(f"New {noun} application {c}", f"{a.name} ({kinds[a.kind]}), {a.city}. Review: {desk_page}", staff_env)
        return {"code": c, "already": False}

    @router.get(f"{base}/status")
    def status(code: str, phone_last4: str, request: Request):
        check_rate_limit(request, bucket=f"{slug}_partner_status", limit=40, window_s=600)
        with _c() as con:
            r = con.execute(f"SELECT * FROM {table} WHERE code=?", (code.strip().upper(),)).fetchone()
        if not r or not secrets.compare_digest(str(r["phone"])[-4:], vc.digits(phone_last4)):
            raise HTTPException(404, "No application matches that code and phone number.")
        return {"code": r["code"], "name": r["name"], "kind_label": kinds.get(r["kind"], r["kind"]), "status": r["status"]}

    if public_listing:
        @router.get(f"{base}/public")
        def public(kind: str = "", city: str = ""):
            sql, args = f"SELECT * FROM {table} WHERE status='verified' AND list_publicly=1", []
            if kind in kinds:
                sql += " AND kind=?"
                args.append(kind)
            if city.strip():
                sql += " AND (LOWER(city) LIKE ? OR LOWER(areas) LIKE ?)"
                args += [f"%{city.strip().lower()}%"] * 2
            with _c() as con:
                rows = [_row(r) for r in con.execute(sql + " ORDER BY city, name LIMIT 300", args).fetchall()]
            return {"partners": rows, "count": len(rows)}

    @router.get(f"{base}/admin")
    def admin(request: Request, status: str = "", kind: str = "", city: str = ""):
        vc.require_staff(request, staff_env, what=f"the {noun} network")
        sql, args = f"SELECT * FROM {table} WHERE 1=1", []
        if status in STATUSES:
            sql += " AND status=?"
            args.append(status)
        if kind in kinds:
            sql += " AND kind=?"
            args.append(kind)
        if city.strip():
            sql += " AND (LOWER(city) LIKE ? OR LOWER(areas) LIKE ?)"
            args += [f"%{city.strip().lower()}%"] * 2
        with _c() as con:
            rows = [_row(r, staff=True) for r in con.execute(sql + " ORDER BY created_at DESC LIMIT 500", args).fetchall()]
            counts = {s: 0 for s in STATUSES}
            for r in con.execute(f"SELECT status, COUNT(*) AS n FROM {table} GROUP BY status").fetchall():
                counts[r["status"]] = r["n"]
        return {"partners": rows, "counts": counts, "kinds": [{"key": k, "label": v} for k, v in kinds.items()]}

    @router.patch(f"{base}/admin/{{pid}}")
    def admin_patch(pid: str, p: Patch, request: Request):
        vc.require_staff(request, staff_env, what=f"the {noun} network")
        if p.status is not None and p.status not in STATUSES:
            raise HTTPException(400, "Status must be pending, verified, rejected or paused.")
        with _c() as con:
            r = con.execute(f"SELECT * FROM {table} WHERE id=?", (pid,)).fetchone()
            if not r:
                raise HTTPException(404, "No such partner.")
            f = p.model_dump(exclude_none=True)
            if f:
                f["updated_at"] = vc.now()
                con.execute(f"UPDATE {table} SET {', '.join(k + '=?' for k in f)} WHERE id=?", (*f.values(), pid))
            out = _row(con.execute(f"SELECT * FROM {table} WHERE id=?", (pid,)).fetchone(), staff=True)
        if p.status and p.status != r["status"]:
            vc.notify_owner(r["owner_uid"], f"Your {noun} application: {p.status}", f"Code {r['code']}", app=venture, link=desk_page)
        return out

    def lookup(con_unused, pid: str) -> Optional[dict]:
        with _c() as con:
            r = con.execute(f"SELECT * FROM {table} WHERE id=?", (pid,)).fetchone()
        return _row(r, staff=True) if r else None

    def by_owner(uid: str) -> list[dict]:
        if not uid:
            return []
        with _c() as con:
            return [_row(r, staff=True) for r in con.execute(
                f"SELECT * FROM {table} WHERE owner_uid=? AND status='verified'", (uid,)).fetchall()]

    return router, {"lookup": lookup, "by_owner": by_owner}
