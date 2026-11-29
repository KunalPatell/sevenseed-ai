# -*- coding: utf-8 -*-
"""Medicine reminders that work with the page closed.

A signed-in Sevenseed user saves a medicine with the times they take it. The
hub's job runner calls ``meds.scan`` every two minutes; when a dose time
arrives, the user gets a notification in their Sevenseed account (and an email
when email is set up on the server). They can mark each dose taken or skipped,
which gives an honest adherence figure for the last 7 days.

Times are the user's local clock: the browser sends its UTC offset.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sqlite3
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter()
_HERE = os.path.dirname(os.path.abspath(__file__))
try:
    from app import config as _cfg
    DB_PATH = _cfg.DB_PATH
except Exception:  # pragma: no cover
    DB_PATH = os.path.join(_HERE, "db.sqlite3")

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_LATE_LIMIT_MIN = 90      # a dose found later than this after a server pause is not announced
SCAN_EVERY_SECONDS = 120


def _c():
    try:
        from sevenseed_common import store
        return store.connect("pharmacy", DB_PATH)
    except ImportError:
        con = sqlite3.connect(DB_PATH, timeout=15)
        con.row_factory = sqlite3.Row
        return con


def _init() -> None:
    with _c() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS med_schedules(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ss_uid TEXT NOT NULL, medicine TEXT NOT NULL,
            dose TEXT DEFAULT '', times TEXT NOT NULL, tz_offset_min INTEGER DEFAULT 330,
            start_date TEXT DEFAULT '', end_date TEXT DEFAULT '', notes TEXT DEFAULT '',
            active INTEGER DEFAULT 1, last_sent TEXT DEFAULT '', created TEXT)""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_med_uid ON med_schedules(ss_uid)")
        con.execute("""CREATE TABLE IF NOT EXISTS med_dose_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, schedule_id INTEGER, ss_uid TEXT, slot TEXT,
            status TEXT, at TEXT)""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_med_log ON med_dose_log(ss_uid, slot)")


_init()


def _viewer(request: Request) -> dict:
    try:
        from sevenseed_common import identity
        v = identity.current_user(request)
    except Exception:
        v = None
    if not v:
        raise HTTPException(401, "Sign in to your Sevenseed account to save reminders.")
    return v


def _local_now(offset_min: int) -> _dt.datetime:
    return _dt.datetime.utcnow() + _dt.timedelta(minutes=int(offset_min or 0))


def _row(r) -> dict:
    d = dict(r)
    d["times"] = json.loads(d.get("times") or "[]")
    return d


def _in_range(s: dict, day: str) -> bool:
    return (not s["start_date"] or day >= s["start_date"]) and (not s["end_date"] or day <= s["end_date"])


class MedReq(BaseModel):
    medicine: str
    dose: str = ""
    times: list[str]
    tz_offset_min: int = 330
    start_date: str = ""
    end_date: str = ""
    notes: str = ""


class ActiveReq(BaseModel):
    active: bool


class LogReq(BaseModel):
    slot: str          # "YYYY-MM-DD HH:MM" in the user's local time
    status: str        # taken | skipped


def _clean(r: MedReq) -> dict:
    med = r.medicine.strip()
    if not med:
        raise HTTPException(400, "Enter the medicine name.")
    times = sorted({t.strip() for t in r.times if t.strip()})
    if not times or not all(_TIME.match(t) for t in times):
        raise HTTPException(400, "Add at least one time, like 08:00.")
    if len(times) > 8:
        raise HTTPException(400, "Up to 8 times a day.")
    for d in (r.start_date, r.end_date):
        if d and not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
            raise HTTPException(400, "Dates must look like 2026-12-31.")
    if r.start_date and r.end_date and r.end_date < r.start_date:
        raise HTTPException(400, "The end date is before the start date.")
    if not -720 <= r.tz_offset_min <= 840:
        raise HTTPException(400, "Unexpected time zone.")
    return {"medicine": med[:120], "dose": r.dose.strip()[:80], "times": times, "tz": r.tz_offset_min,
            "start": r.start_date, "end": r.end_date, "notes": r.notes.strip()[:500]}


@router.get("/api/meds")
def list_meds(request: Request):
    v = _viewer(request)
    with _c() as con:
        rows = [_row(r) for r in con.execute("SELECT * FROM med_schedules WHERE ss_uid=? ORDER BY id", (v["uid"],))]
        since = (_dt.datetime.utcnow() - _dt.timedelta(days=8)).strftime("%Y-%m-%d")
        logs = {(r["schedule_id"], r["slot"]): r["status"] for r in con.execute(
            "SELECT schedule_id, slot, status FROM med_dose_log WHERE ss_uid=? AND slot>=?", (v["uid"], since))}
    today, expected, taken = [], 0, 0
    for s in rows:
        now = _local_now(s["tz_offset_min"])
        day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
        if s["active"] and _in_range(s, day):
            for t in s["times"]:
                slot = f"{day} {t}"
                st = logs.get((s["id"], slot)) or ("due" if t <= hm else "upcoming")
                today.append({"schedule_id": s["id"], "medicine": s["medicine"], "dose": s["dose"], "time": t,
                              "slot": slot, "status": st})
        # adherence over the last 7 full days, only for doses that were scheduled
        for back in range(1, 8):
            d = (now - _dt.timedelta(days=back)).strftime("%Y-%m-%d")
            created_day = (s["created"] or "")[:10]
            if not s["active"] or not _in_range(s, d) or (created_day and d < created_day):
                continue
            for t in s["times"]:
                expected += 1
                if logs.get((s["id"], f"{d} {t}")) == "taken":
                    taken += 1
    today.sort(key=lambda x: x["time"])
    return {"schedules": rows, "today": today,
            "adherence_7d": {"taken": taken, "scheduled": expected,
                             "rate": round(taken / expected, 3) if expected else None}}


@router.post("/api/meds")
def add_med(r: MedReq, request: Request):
    v = _viewer(request)
    m = _clean(r)
    now = _local_now(m["tz"])
    # Don't announce doses that were already in the past when the reminder was created.
    last = now.strftime("%Y-%m-%d %H:%M")
    with _c() as con:
        n = con.execute("SELECT COUNT(*) FROM med_schedules WHERE ss_uid=?", (v["uid"],)).fetchone()[0]
        if n >= 40:
            raise HTTPException(400, "You can keep up to 40 medicines.")
        cur = con.execute(
            "INSERT INTO med_schedules(ss_uid,medicine,dose,times,tz_offset_min,start_date,end_date,notes,active,last_sent,created) "
            "VALUES(?,?,?,?,?,?,?,?,1,?,?)",
            (v["uid"], m["medicine"], m["dose"], json.dumps(m["times"]), m["tz"], m["start"] or now.strftime("%Y-%m-%d"),
             m["end"], m["notes"], last, now.strftime("%Y-%m-%d %H:%M")))
    return {"id": cur.lastrowid}


@router.put("/api/meds/{sid}")
def edit_med(sid: int, r: MedReq, request: Request):
    v = _viewer(request)
    m = _clean(r)
    with _c() as con:
        cur = con.execute("UPDATE med_schedules SET medicine=?,dose=?,times=?,tz_offset_min=?,start_date=?,end_date=?,notes=? "
                          "WHERE id=? AND ss_uid=?", (m["medicine"], m["dose"], json.dumps(m["times"]), m["tz"],
                                                     m["start"], m["end"], m["notes"], sid, v["uid"]))
    if not cur.rowcount:
        raise HTTPException(404, "Reminder not found.")
    return {"ok": True}


@router.patch("/api/meds/{sid}")
def set_active(sid: int, r: ActiveReq, request: Request):
    v = _viewer(request)
    with _c() as con:
        cur = con.execute("UPDATE med_schedules SET active=? WHERE id=? AND ss_uid=?", (int(r.active), sid, v["uid"]))
        if r.active:  # resume from "now" in the user's own time, so paused doses aren't sent in a burst
            row = con.execute("SELECT tz_offset_min FROM med_schedules WHERE id=?", (sid,)).fetchone()
            if row:
                con.execute("UPDATE med_schedules SET last_sent=? WHERE id=?",
                            (_local_now(row["tz_offset_min"]).strftime("%Y-%m-%d %H:%M"), sid))
    if not cur.rowcount:
        raise HTTPException(404, "Reminder not found.")
    return {"ok": True}


@router.delete("/api/meds/{sid}")
def delete_med(sid: int, request: Request):
    v = _viewer(request)
    with _c() as con:
        cur = con.execute("DELETE FROM med_schedules WHERE id=? AND ss_uid=?", (sid, v["uid"]))
        con.execute("DELETE FROM med_dose_log WHERE schedule_id=? AND ss_uid=?", (sid, v["uid"]))
    if not cur.rowcount:
        raise HTTPException(404, "Reminder not found.")
    return {"deleted": True}


@router.post("/api/meds/{sid}/log")
def log_dose(sid: int, r: LogReq, request: Request):
    v = _viewer(request)
    if r.status not in ("taken", "skipped"):
        raise HTTPException(400, "Status must be taken or skipped.")
    if not re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$", r.slot):
        raise HTTPException(400, "Bad dose time.")
    with _c() as con:
        if not con.execute("SELECT 1 FROM med_schedules WHERE id=? AND ss_uid=?", (sid, v["uid"])).fetchone():
            raise HTTPException(404, "Reminder not found.")
        con.execute("DELETE FROM med_dose_log WHERE schedule_id=? AND slot=?", (sid, r.slot))
        con.execute("INSERT INTO med_dose_log(schedule_id,ss_uid,slot,status,at) VALUES(?,?,?,?,?)",
                    (sid, v["uid"], r.slot, r.status, _dt.datetime.utcnow().isoformat()))
    return {"ok": True}


# ── background: send due reminders ─────────────────────────────────────────
def scan(job: dict) -> dict:
    """Notify every dose whose time has arrived since the last scan."""
    try:
        from sevenseed_common import notifications
    except Exception:
        return {"ok": True, "result": {"skipped": "notifications unavailable"}}
    sent = 0
    with _c() as con:
        rows = [_row(r) for r in con.execute("SELECT * FROM med_schedules WHERE active=1")]
        for s in rows:
            now = _local_now(s["tz_offset_min"])
            now_s = now.strftime("%Y-%m-%d %H:%M")
            last = s["last_sent"] or ""
            newest = last
            for back in (1, 0):  # yesterday too, for doses just after midnight
                day = (now - _dt.timedelta(days=back)).strftime("%Y-%m-%d")
                if not _in_range(s, day):
                    continue
                for t in s["times"]:
                    slot = f"{day} {t}"
                    if not (last < slot <= now_s):
                        continue
                    newest = max(newest, slot)
                    age = (now - _dt.datetime.strptime(slot, "%Y-%m-%d %H:%M")).total_seconds() / 60
                    if age > _LATE_LIMIT_MIN:
                        continue  # the server was asleep; a reminder hours late does more harm than good
                    notifications.notify(
                        s["ss_uid"], f"Time to take {s['medicine']}" + (f" ({s['dose']})" if s["dose"] else ""),
                        f"Your {t} dose." + (f" {s['notes']}" if s["notes"] else "") +
                        " Open your reminders to mark it taken.",
                        app="pharmacy", link="/pharmacy/medicine-reminders.html", level="action")
                    sent += 1
            if newest != last:
                con.execute("UPDATE med_schedules SET last_sent=? WHERE id=?", (newest, s["id"]))
    return {"ok": True, "result": {"reminders": sent}, "requeue": {"payload": {}, "delay": SCAN_EVERY_SECONDS}}


JOB_HANDLERS = {"meds.scan": scan}


@router.post("/api/_jobs/run")
async def run_job(request: Request):
    """Called only by the Sevenseed hub's job runner (HMAC-signed body)."""
    body = await request.body()
    try:
        from sevenseed_common import jobs
    except Exception:
        return JSONResponse({"ok": False, "error": "background jobs are not available"}, status_code=503)
    if not jobs.verify_body(body, request.headers.get(jobs.JOB_HEADER)):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    job = json.loads(body)
    handler = JOB_HANDLERS.get(job.get("kind"))
    if not handler:
        return JSONResponse({"ok": False, "error": f"unknown job kind {job.get('kind')!r}"}, status_code=400)
    from starlette.concurrency import run_in_threadpool
    try:
        return await run_in_threadpool(handler, job)
    except Exception as exc:
        return JSONResponse({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, status_code=500)


def ensure_scan_job() -> None:
    try:
        from sevenseed_common import jobs
        live = [j for j in jobs.list_jobs(app="pharmacy", kind="meds.scan", limit=20) if j["status"] in ("queued", "running")]
        if not live:
            jobs.enqueue("pharmacy", "meds.scan", {}, label="Medicine reminders", max_attempts=5)
    except Exception as e:
        print(f"[pharmacy] reminder job not scheduled: {e}")


ensure_scan_job()
