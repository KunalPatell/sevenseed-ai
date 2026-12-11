# -*- coding: utf-8 -*-
"""Breakdown Factor: the repair professionals who do the work.

* Technicians apply at /breakdown/partner.html (partners.make_partners, codes BP-...).
* The team verifies them on /breakdown/partners-desk.html and assigns a verified technician
  to a repair request: PUT /api/breakdown/repairs/{rid}/assign.
* A verified technician signed in with the account they applied from sees their jobs at
  GET /api/breakdown/partners/my-jobs and updates them (visit time, quote, in progress, done)
  with PATCH /api/breakdown/partners/my-jobs/{rid}. The customer sees each step on tracking.
"""
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

import home_repair_router as hr
import venture_common as vc
from partners import make_partners

STAFF_ENV = "BREAKDOWN_STAFF_EMAILS"
TRADES = {
    "mason": "Mason / civil work",
    "waterproofing": "Waterproofing",
    "plumber": "Plumber",
    "electrician": "Electrician",
    "painter": "Painter",
    "carpenter": "Carpenter",
    "tile_fitter": "Tile fitter",
    "glass": "Glass / aluminium fabricator",
    "pest_control": "Pest control",
    "appliance": "Appliance technician",
    "handyman": "General handyman",
    "engineer": "Civil / structural engineer (inspection)",
}

partners_router, P = make_partners(slug="breakdown", base="/api/breakdown/partners", table="repair_partners",
                                   code_prefix="BP", staff_env=STAFF_ENV, venture="breakdown", kinds=TRADES,
                                   noun="repair partner", desk_page="/breakdown/partners-desk.html")
router = APIRouter(tags=["breakdown-partners"])
router.include_router(partners_router)
_ready: set = set()


def _c():
    con = hr._c()
    import automusk_router
    if automusk_router.DB_PATH not in _ready:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS repair_assignments(
                request_id TEXT PRIMARY KEY, partner_id TEXT NOT NULL, assigned_at TEXT)""")
        _ready.add(automusk_router.DB_PATH)
        con = hr._c()
    return con


def technician_for(request_id: str) -> Optional[dict]:
    """Name and trade of the technician on a request (for the customer's tracking view)."""
    with _c() as con:
        a = con.execute("SELECT partner_id FROM repair_assignments WHERE request_id=?", (request_id,)).fetchone()
    if not a:
        return None
    p = P["lookup"](None, a["partner_id"])
    return {"name": p["name"], "trade": p["kind_label"]} if p else None


class Assign(BaseModel):
    partner_id: str = ""  # empty = unassign


@router.put("/api/breakdown/repairs/{rid}/assign")
def assign(rid: str, a: Assign, request: Request):
    vc.require_staff(request, STAFF_ENV, what="Breakdown repairs")
    p = None
    if a.partner_id:
        p = P["lookup"](None, a.partner_id)
        if not p or p["status"] != "verified":
            raise HTTPException(400, "Only a verified technician can be assigned.")
    with _c() as con:
        r = con.execute("SELECT * FROM repair_requests WHERE id=?", (rid,)).fetchone()
        if not r:
            raise HTTPException(404, "Not found")
        con.execute("DELETE FROM repair_assignments WHERE request_id=?", (rid,))
        if p:
            con.execute("INSERT INTO repair_assignments(request_id, partner_id, assigned_at) VALUES(?,?,?)",
                        (rid, p["id"], vc.now()))
            hr._set_status(con, r, r["status"] if r["status"] != "received" else "contacted",
                           f"Technician assigned: {p['name']} ({p['kind_label']})")
    if p:
        vc.notify_owner(p["owner_uid"], f"New repair job {r['code']}", f"{r['issue_title']} in {r['city']}",
                        app="breakdown", link="/breakdown/partner.html#jobs")
        vc.notify_owner(r["owner_uid"], f"Repair {r['code']}: technician assigned", f"{p['name']} ({p['kind_label']})",
                        app="breakdown", link=f"/breakdown/fix-my-home.html#track={r['code']}")
    return {"ok": True, "technician": {"id": p["id"], "name": p["name"], "phone": p["phone"], "trade": p["kind_label"]} if p else None}


def _my_partner_ids(request: Request) -> list[str]:
    u = vc.uid(request)
    if not u:
        raise HTTPException(401, "Sign in with the account you applied from.")
    ids = [p["id"] for p in P["by_owner"](u)]
    if not ids:
        raise HTTPException(403, "Your technician profile is not verified yet, or you applied while signed out.")
    return ids


def _job(con, r) -> dict:
    d = hr._row(con, r, staff=True)
    for k in ("owner_uid", "staff_note", "email"):
        d.pop(k, None)
    return d


@router.get("/api/breakdown/partners/my-jobs")
def my_jobs(request: Request):
    ids = _my_partner_ids(request)
    with _c() as con:
        q = ",".join("?" * len(ids))
        rows = con.execute(f"SELECT r.* FROM repair_requests r JOIN repair_assignments a ON a.request_id=r.id "
                           f"WHERE a.partner_id IN ({q}) ORDER BY r.updated_at DESC LIMIT 200", ids).fetchall()
        return {"jobs": [_job(con, r) for r in rows]}


class JobUpdate(BaseModel):
    status: Optional[str] = None
    note: str = Field("", max_length=300)
    quote_inr: Optional[int] = Field(None, ge=0, le=50_000_000)
    visit_at: Optional[str] = Field(None, max_length=40)


@router.patch("/api/breakdown/partners/my-jobs/{rid}")
def update_job(rid: str, u: JobUpdate, request: Request):
    ids = _my_partner_ids(request)
    if u.status and u.status not in ("visit_scheduled", "quoted", "in_progress", "completed"):
        raise HTTPException(400, "Status must be visit_scheduled, quoted, in_progress or completed.")
    with _c() as con:
        a = con.execute("SELECT partner_id FROM repair_assignments WHERE request_id=?", (rid,)).fetchone()
        if not a or a["partner_id"] not in ids:
            raise HTTPException(404, "This job is not assigned to you.")
        r = con.execute("SELECT * FROM repair_requests WHERE id=?", (rid,)).fetchone()
        if r["status"] in ("completed", "cancelled"):
            raise HTTPException(409, "This job is closed.")
        extra = {}
        if u.quote_inr is not None:
            extra["quote_inr"] = u.quote_inr
        if u.visit_at is not None:
            extra["visit_at"] = vc.clean(u.visit_at, 40)
        status = u.status or r["status"]
        note = u.note or hr.STATUS_LABEL[status]
        hr._set_status(con, r, status, "Technician: " + note, **extra)
        owner = r["owner_uid"]
        out = _job(con, con.execute("SELECT * FROM repair_requests WHERE id=?", (rid,)).fetchone())
    vc.notify_owner(owner, f"Repair {r['code']}: {hr.STATUS_LABEL[status]}", note, app="breakdown",
                    link=f"/breakdown/fix-my-home.html#track={r['code']}")
    vc.notify_staff(f"Repair {r['code']} updated by technician", f"{hr.STATUS_LABEL[status]}: {note}", STAFF_ENV)
    return out
