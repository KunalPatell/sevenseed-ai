"""Breakdown site punch list: private to each account, kept in the durable store.

Items carry project, location, trade, assignee, due date, rework estimate, status
(open -> in_progress -> ready -> resolved) and up to three photos. The page can
log items offline; each one carries a ``client_id`` so a queued item that is
sent twice is saved once. CSV export here; the printable PDF report is built
in the page from the same data.
"""
from __future__ import annotations

import base64
import csv
import datetime as _dt
import io
import re
import uuid
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from sevenseed_common import store

router = APIRouter(tags=["breakdown-punch-list"])
STATUSES = ("open", "in_progress", "ready", "resolved")
SEVERITIES = ("CRITICAL", "HIGH", "MODERATE", "MINOR")
MAX_PHOTOS = 3
MAX_PHOTO_BYTES = 450_000
_DATA_URL = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)$")
_ready_for: set = set()


def _path() -> str:
    import automusk_router  # same SQLite file offline; tests point it at a temp file
    return automusk_router.DB_PATH


def _c():
    path = _path()
    con = store.connect("breakdown", path)
    if path not in _ready_for:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS punch_items(
                id TEXT PRIMARY KEY, owner_uid TEXT NOT NULL, client_id TEXT, project TEXT DEFAULT '',
                location TEXT, trade TEXT DEFAULT '', defect_type TEXT, severity TEXT DEFAULT 'HIGH',
                notes TEXT DEFAULT '', assignee TEXT DEFAULT '', due_date TEXT DEFAULT '',
                estimated_rework_inr REAL DEFAULT 0, status TEXT DEFAULT 'open',
                created_at TEXT, updated_at TEXT, resolved_at TEXT DEFAULT '')""")
            con.execute("CREATE UNIQUE INDEX IF NOT EXISTS punch_items_client ON punch_items(owner_uid, client_id)")
            con.execute("""CREATE TABLE IF NOT EXISTS punch_photos(
                item_id TEXT NOT NULL, n INTEGER NOT NULL, owner_uid TEXT NOT NULL, mime TEXT, data TEXT,
                PRIMARY KEY(item_id, n))""")
        _ready_for.add(path)
        con = store.connect("breakdown", path)
    return con


def _owner(request: Request) -> str:
    from automusk_router import _site_owner
    return _site_owner(request)


def _now() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _item(con, r) -> dict:
    d = dict(r)
    d["photos"] = [p["n"] for p in con.execute("SELECT n FROM punch_photos WHERE item_id=? ORDER BY n", (d["id"],)).fetchall()]
    d.pop("owner_uid", None)
    return d


class ObservationReq(BaseModel):
    location: str
    defect_type: str
    severity: str = "HIGH"
    notes: str = ""
    estimated_rework_inr: float = 0.0
    project: str = ""
    trade: str = ""
    assignee: str = ""
    due_date: str = ""
    client_id: str = ""
    photos: List[str] = []
    created_at: str = ""   # when it was logged on site (offline items arrive later)


def _clean_date(s: str) -> str:
    s = (s or "").strip()[:10]
    if not s:
        return ""
    try:
        _dt.date.fromisoformat(s)
    except ValueError:
        raise HTTPException(400, "Due date must be a date like 2026-12-31.")
    return s


@router.get("/api/breakdown/observations")
def list_items(request: Request, project: str = "", status: str = ""):
    owner = _owner(request)
    q, args = "SELECT * FROM punch_items WHERE owner_uid=?", [owner]
    if project:
        q += " AND project=?"
        args.append(project)
    if status:
        q += " AND status=?"
        args.append(status)
    with _c() as con:
        items = [_item(con, r) for r in con.execute(q + " ORDER BY created_at DESC LIMIT 500", args).fetchall()]
        projects = [r["project"] for r in con.execute(
            "SELECT DISTINCT project FROM punch_items WHERE owner_uid=? AND project<>'' ORDER BY project", (owner,)).fetchall()]
    today = _dt.date.today().isoformat()
    open_items = [i for i in items if i["status"] != "resolved"]
    return {"status": "ok", "observations": items, "projects": projects,
            "open_count": len(open_items),
            "overdue_count": sum(1 for i in open_items if i["due_date"] and i["due_date"] < today),
            "open_rework_inr": round(sum(float(i["estimated_rework_inr"] or 0) for i in open_items), 2)}


@router.post("/api/breakdown/observations")
def create_item(req: ObservationReq, request: Request):
    owner = _owner(request)
    if not req.location.strip() or not req.defect_type.strip():
        raise HTTPException(400, "location and defect_type are required.")
    sev = req.severity.strip().upper()
    sev = sev if sev in SEVERITIES else "HIGH"
    photos = []
    for p in req.photos[:MAX_PHOTOS]:
        m = _DATA_URL.match(p.strip())
        if not m:
            raise HTTPException(400, "Photos must be JPEG, PNG or WebP images.")
        if len(m.group(2)) * 3 // 4 > MAX_PHOTO_BYTES:
            raise HTTPException(413, "A photo is too large. The page shrinks photos before upload; try again.")
        photos.append((m.group(1), m.group(2)))
    cid = req.client_id.strip()[:64] or None
    created = req.created_at.strip()[:20] if re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d", req.created_at or "") else _now()
    with _c() as con:
        if cid:
            dup = con.execute("SELECT id FROM punch_items WHERE owner_uid=? AND client_id=?", (owner, cid)).fetchone()
            if dup:
                return {"status": "ok", "id": dup["id"], "state": "open", "duplicate": True}
        n = con.execute("SELECT COUNT(*) FROM punch_items WHERE owner_uid=?", (owner,)).fetchone()[0]
        if n >= 5000:
            raise HTTPException(400, "This account has 5,000 punch items. Delete closed ones to add more.")
        oid = "punch_" + uuid.uuid4().hex[:10]
        con.execute(
            "INSERT INTO punch_items(id,owner_uid,client_id,project,location,trade,defect_type,severity,notes,assignee,"
            "due_date,estimated_rework_inr,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (oid, owner, cid, req.project.strip()[:80], req.location.strip()[:140], req.trade.strip()[:60],
             req.defect_type.strip()[:100], sev, req.notes.strip()[:1000], req.assignee.strip()[:80],
             _clean_date(req.due_date), max(0.0, float(req.estimated_rework_inr or 0)), "open", created, _now()))
        for i, (mime, b64) in enumerate(photos, 1):
            con.execute("INSERT INTO punch_photos(item_id,n,owner_uid,mime,data) VALUES(?,?,?,?,?)", (oid, i, owner, mime, b64))
    return {"status": "ok", "id": oid, "state": "open"}


class UpdateReq(BaseModel):
    status: Optional[str] = None
    assignee: Optional[str] = None
    due_date: Optional[str] = None
    notes: Optional[str] = None


@router.patch("/api/breakdown/observations/{obs_id}")
def update_item(obs_id: str, req: UpdateReq, request: Request):
    owner = _owner(request)
    sets, args = ["updated_at=?"], [_now()]
    if req.status is not None:
        if req.status not in STATUSES:
            raise HTTPException(400, "Status must be open, in_progress, ready or resolved.")
        sets += ["status=?", "resolved_at=?"]
        args += [req.status, _now() if req.status == "resolved" else ""]
    if req.assignee is not None:
        sets.append("assignee=?")
        args.append(req.assignee.strip()[:80])
    if req.due_date is not None:
        sets.append("due_date=?")
        args.append(_clean_date(req.due_date))
    if req.notes is not None:
        sets.append("notes=?")
        args.append(req.notes.strip()[:1000])
    with _c() as con:
        n = con.execute(f"UPDATE punch_items SET {', '.join(sets)} WHERE id=? AND owner_uid=?", (*args, obs_id, owner)).rowcount
        row = con.execute("SELECT * FROM punch_items WHERE id=? AND owner_uid=?", (obs_id, owner)).fetchone()
        if not n or not row:
            raise HTTPException(404, "Observation not found.")
        return {"status": "ok", "item": _item(con, row)}


@router.patch("/api/breakdown/observations/{obs_id}/resolve")
def resolve_item(obs_id: str, request: Request):
    res = update_item(obs_id, UpdateReq(status="resolved"), request)
    return {"status": "resolved", "id": obs_id, "resolved_at": res["item"]["resolved_at"]}


@router.delete("/api/breakdown/observations/{obs_id}")
def delete_item(obs_id: str, request: Request):
    owner = _owner(request)
    with _c() as con:
        n = con.execute("DELETE FROM punch_items WHERE id=? AND owner_uid=?", (obs_id, owner)).rowcount
        con.execute("DELETE FROM punch_photos WHERE item_id=? AND owner_uid=?", (obs_id, owner))
    if not n:
        raise HTTPException(404, "Observation not found.")
    return {"status": "deleted"}


@router.get("/api/breakdown/observations/{obs_id}/photos/{n}")
def photo(obs_id: str, n: int, request: Request):
    owner = _owner(request)
    with _c() as con:
        r = con.execute("SELECT mime, data FROM punch_photos WHERE item_id=? AND n=? AND owner_uid=?", (obs_id, n, owner)).fetchone()
    if not r:
        raise HTTPException(404, "Photo not found.")
    return Response(base64.b64decode(r["data"]), media_type=r["mime"],
                    headers={"Cache-Control": "private, max-age=86400"})


@router.get("/api/breakdown/punch-list.csv")
def export_csv(request: Request, project: str = ""):
    data = list_items(request, project=project)["observations"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "project", "location", "trade", "defect", "severity", "status", "assignee", "due_date",
                "estimated_rework_inr", "notes", "photos", "logged_at", "resolved_at"])
    for i in data:
        w.writerow([i["id"], i["project"], i["location"], i["trade"], i["defect_type"], i["severity"], i["status"],
                    i["assignee"], i["due_date"], i["estimated_rework_inr"], i["notes"], len(i["photos"]),
                    i["created_at"], i["resolved_at"]])
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", project or "all").strip("-") or "all"
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="punch-list-{name}.csv"'})
