# -*- coding: utf-8 -*-
"""Durable background jobs shared by the hub and every venture.

A job is a row: which app runs it, what kind it is, a JSON payload and when
it is due. Anyone (hub or venture) can ``enqueue``; only the hub's runner
(jobs_runner.py) claims and executes them. Hub jobs run in the hub; venture
jobs are POSTed to that venture's ``/api/_jobs/run`` with an HMAC signature,
so the work happens in the code that owns it (e.g. Sevenforce sends its own
WhatsApp broadcasts).

Jobs live in the shared Postgres schema ``app_platform`` (SQLite file
apps/shared/platform.sqlite3 offline), so a scheduled broadcast survives a
redeploy and a crashed run is retried instead of lost.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any, Optional

from . import store

SLUG = "platform"
JOB_HEADER = "X-Sevenseed-Job-Signature"
_SQLITE = str(Path(__file__).resolve().parent.parent / "platform.sqlite3")
_ready = False


def _c():
    return store.connect(SLUG, os.environ.get("SEVENSEED_PLATFORM_DB", _SQLITE))


def now() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def iso(ts: _dt.datetime) -> str:
    if ts.tzinfo is not None:
        ts = ts.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return ts.replace(microsecond=0).isoformat() + "Z"


def parse_when(value: Optional[str]) -> str:
    """Normalise an ISO time from a browser ("2026-12-01T09:30:00.000Z") to ours."""
    if not value:
        return now()
    v = value.strip().replace("Z", "+00:00")
    ts = _dt.datetime.fromisoformat(v)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=_dt.timezone.utc)
    return iso(ts)


def init() -> None:
    global _ready
    if _ready:
        return
    with _c() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}',
            owner_uid TEXT DEFAULT '', scope TEXT DEFAULT '', label TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'queued', run_at TEXT NOT NULL,
            attempts INTEGER DEFAULT 0, max_attempts INTEGER DEFAULT 3,
            locked_until TEXT DEFAULT '', last_error TEXT DEFAULT '', result TEXT DEFAULT '',
            created TEXT NOT NULL, updated TEXT NOT NULL)""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_jobs_due ON jobs(status, run_at)")
        con.execute("CREATE INDEX IF NOT EXISTS ix_jobs_scope ON jobs(app, scope)")
        con.execute("CREATE INDEX IF NOT EXISTS ix_jobs_owner ON jobs(owner_uid)")
    _ready = True


def _row(r) -> dict:
    d = dict(r)
    for k in ("payload", "result"):
        try:
            d[k] = json.loads(d[k]) if d.get(k) else ({} if k == "payload" else None)
        except ValueError:
            pass
    return d


# ── producing ──────────────────────────────────────────────────────────────
def enqueue(app: str, kind: str, payload: dict, *, run_at: Optional[str] = None, owner_uid: str = "",
            scope: str = "", label: str = "", max_attempts: int = 3) -> int:
    init()
    t = now()
    with _c() as con:
        cur = con.execute(
            "INSERT INTO jobs(app,kind,payload,owner_uid,scope,label,status,run_at,max_attempts,created,updated) "
            "VALUES(?,?,?,?,?,?,'queued',?,?,?,?)",
            (app, kind, json.dumps(payload), owner_uid or "", scope or "", label[:200], run_at or t, max_attempts, t, t))
        return int(cur.lastrowid)


def list_jobs(*, app: Optional[str] = None, scope: Optional[str] = None, owner_uid: Optional[str] = None,
              kind: Optional[str] = None, limit: int = 50) -> list[dict]:
    init()
    where, args = [], []
    for col, val in (("app", app), ("scope", scope), ("owner_uid", owner_uid), ("kind", kind)):
        if val is not None:
            where.append(f"{col}=?")
            args.append(val)
    sql = "SELECT * FROM jobs" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ?"
    with _c() as con:
        return [_row(r) for r in con.execute(sql, (*args, int(limit))).fetchall()]


def get(job_id: int) -> Optional[dict]:
    init()
    with _c() as con:
        r = con.execute("SELECT * FROM jobs WHERE id=?", (int(job_id),)).fetchone()
    return _row(r) if r else None


def cancel(job_id: int, *, app: str, scope: str) -> bool:
    """Cancel a job that hasn't started. app+scope must match (ownership check)."""
    init()
    with _c() as con:
        cur = con.execute("UPDATE jobs SET status='cancelled', updated=? WHERE id=? AND app=? AND scope=? AND status='queued'",
                          (now(), int(job_id), app, scope))
        return cur.rowcount > 0


# ── running (hub only) ─────────────────────────────────────────────────────
def claim(limit: int = 5, lease_seconds: int = 300) -> list[dict]:
    """Take up to `limit` due jobs. A job whose run crashed (lease expired) is due again."""
    init()
    t = now()
    lease = iso(_dt.datetime.utcnow() + _dt.timedelta(seconds=lease_seconds))
    pick = ("SELECT id FROM jobs WHERE (status='queued' AND run_at<=?) OR (status='running' AND locked_until<?) "
            "ORDER BY run_at, id LIMIT ?")
    if store.backend() == "postgres":
        pick += " FOR UPDATE SKIP LOCKED"   # two hubs never take the same job
    with _c() as con:
        rows = con.execute(
            f"UPDATE jobs SET status='running', attempts=attempts+1, locked_until=?, updated=? WHERE id IN ({pick}) RETURNING *",
            (lease, t, t, t, int(limit))).fetchall()
    return [_row(r) for r in rows]


def finish(job_id: int, result: Any = None) -> None:
    with _c() as con:
        con.execute("UPDATE jobs SET status='done', result=?, last_error='', locked_until='', updated=? WHERE id=?",
                    (json.dumps(result) if result is not None else "", now(), int(job_id)))


def fail(job_id: int, error: str) -> str:
    """Record a failure; retry later with backoff until max_attempts. Returns the new status."""
    j = get(job_id)
    if not j:
        return "missing"
    if j["attempts"] >= j["max_attempts"]:
        status, run_at = "failed", j["run_at"]
    else:
        status = "queued"
        run_at = iso(_dt.datetime.utcnow() + _dt.timedelta(minutes=2 ** j["attempts"]))
    with _c() as con:
        con.execute("UPDATE jobs SET status=?, run_at=?, last_error=?, locked_until='', updated=? WHERE id=?",
                    (status, run_at, str(error)[:1000], now(), int(job_id)))
    return status


def requeue(job_id: int, payload: dict, result: Any = None, delay_seconds: int = 0) -> None:
    """Continue a long job in another run (e.g. the next batch of a broadcast)."""
    run_at = iso(_dt.datetime.utcnow() + _dt.timedelta(seconds=delay_seconds))
    with _c() as con:
        con.execute("UPDATE jobs SET status='queued', payload=?, result=?, run_at=?, attempts=0, locked_until='', "
                    "updated=? WHERE id=?",
                    (json.dumps(payload), json.dumps(result) if result is not None else "", run_at, now(), int(job_id)))


# ── hub → venture call signing ─────────────────────────────────────────────
def _secret() -> bytes:
    return os.environ.get("SEVENSEED_INTERNAL_SECRET", "").strip().encode()


def sign_body(body: bytes) -> str:
    key = _secret()
    if not key:
        raise RuntimeError("SEVENSEED_INTERNAL_SECRET is not set")
    return hmac.new(key, body, hashlib.sha256).hexdigest()


def verify_body(body: bytes, signature: Optional[str]) -> bool:
    key = _secret()
    if not key or not signature:
        return False
    return hmac.compare_digest(hmac.new(key, body, hashlib.sha256).hexdigest(), signature)
