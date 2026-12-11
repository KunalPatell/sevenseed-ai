# -*- coding: utf-8 -*-
"""Runs Sevenseed background jobs, and serves notifications to signed-in users.

The hub is the only always-on process (ventures start on demand and stop when
idle), so it owns the job loop:

  * hub jobs (app="hub") run here, e.g. ``notify.email``;
  * venture jobs are POSTed to ``/api/_jobs/run`` on that venture's own port,
    signed with SEVENSEED_INTERNAL_SECRET, after starting the venture if needed.

A venture answers ``{"ok": true, "result": ..., "requeue": {...}, "notify": {...}}``.
``requeue`` continues a long job in the next run (one broadcast batch at a time),
``notify`` tells the job's owner it finished.

On hosting that sleeps when idle (Render's free plan), nothing runs while the
server sleeps. Point any free uptime/cron service at
``POST /api/platform/tick?token=$JOBS_TICK_TOKEN`` every few minutes to keep
schedules on time.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from sevenseed_common import jobs, notifications

log = logging.getLogger("sevenseed.jobs")
POLL_SECONDS = int(os.environ.get("JOBS_POLL_SECONDS", "20"))
_state: dict[str, Any] = {"last_tick": None, "last_error": None, "ran": 0, "running": False}
_tick_lock = asyncio.Lock()


def _public_base() -> str:
    return (os.environ.get("PUBLIC_BASE_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")


# ── hub job handlers ───────────────────────────────────────────────────────
def _user_email(uid: str) -> Optional[str]:
    from db.db import SessionLocal
    from db.models import User
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.id == uid).first()
        return u.email if u else None
    finally:
        db.close()


def _notify_email(job: dict) -> dict:
    from app import mailer
    n = notifications.get(job["payload"].get("notification_id", 0))
    if not n:
        return {"skipped": "notification no longer exists"}
    if not mailer.provider():
        return {"skipped": "email is not configured on this server"}
    to = _user_email(n["owner_uid"])
    if not to:
        return {"skipped": "account has no email"}
    link = n["link"]
    if link.startswith("/") and _public_base():
        link = _public_base() + link
    text = f"{n['title']}\n\n{n['body']}\n\n" + (f"Open: {link}\n\n" if link else "") + \
        "You get this because email alerts are on in your Sevenseed account (/account/)."
    ok, detail = mailer.send(to, f"[Sevenseed] {n['title']}", text)
    if not ok:
        raise RuntimeError(detail)
    return {"emailed": True}


HUB_HANDLERS = {"notify.email": _notify_email}


def _notify_staff(job: dict) -> dict:
    """Email every operator (notifications.notify_staff) about a new order, help or repair request."""
    from app import mailer
    if not mailer.provider():
        return {"skipped": "email is not configured on this server"}
    p = job["payload"]
    to = notifications.staff_emails(tuple(p.get("env_names") or ()))
    if not to:
        return {"skipped": "no operator emails are set"}
    text = p.get("text", "")
    base = _public_base()
    if base:
        text = text.replace(" /", " " + base + "/").replace("\n/", "\n" + base + "/")
    failed = []
    for addr in to:
        ok, detail = mailer.send(addr, f"[Sevenseed] {p.get('subject', 'New request')}", text)
        if not ok:
            failed.append(f"{addr}: {detail}")
    if failed and len(failed) == len(to):
        raise RuntimeError("; ".join(failed))
    return {"emailed": len(to) - len(failed), "failed": failed}


HUB_HANDLERS["notify.staff"] = _notify_staff


def _assistant_remind(job: dict) -> dict:
    from assistant_router import remind_job
    return remind_job(job)


HUB_HANDLERS["assistant.remind"] = _assistant_remind


def _assistant_briefing(job: dict) -> dict:
    from assistant_router import briefing_job
    return briefing_job(job)


HUB_HANDLERS["assistant.briefing"] = _assistant_briefing


# ── venture jobs ───────────────────────────────────────────────────────────
async def _call_venture(job: dict) -> dict:
    from child_processes import CHILDREN, _last_used, ensure_child_running
    prefix = job["app"]
    if prefix not in CHILDREN:
        raise RuntimeError(f"unknown app {prefix!r}")
    await ensure_child_running(prefix)
    body = json.dumps({"id": job["id"], "kind": job["kind"], "payload": job["payload"],
                       "owner_uid": job["owner_uid"], "scope": job["scope"], "attempt": job["attempts"]}).encode()
    headers = {"Content-Type": "application/json", jobs.JOB_HEADER: jobs.sign_body(body)}
    url = f"http://127.0.0.1:{CHILDREN[prefix]['port']}/api/_jobs/run"
    async with httpx.AsyncClient(timeout=240) as client:
        for _ in range(45):  # a cold venture can take a while to import its models
            try:
                r = await client.post(url, content=body, headers=headers)
                _last_used[prefix] = time.monotonic()
                break
            except httpx.ConnectError:
                await asyncio.sleep(2)
        else:
            raise RuntimeError(f"{prefix} did not start")
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 300 or not data.get("ok"):
        raise RuntimeError(data.get("error") or data.get("detail") or f"HTTP {r.status_code}")
    return data


async def _run_job(job: dict) -> None:
    try:
        if job["app"] == "hub":
            handler = HUB_HANDLERS.get(job["kind"])
            if not handler:
                raise RuntimeError(f"no handler for {job['kind']}")
            result = await asyncio.to_thread(handler, job)
            at = result.pop("_requeue_at", None) if isinstance(result, dict) else None
            if at:  # a repeating hub job (e.g. the daily briefing)
                import datetime as _dt
                delay = (_dt.datetime.fromisoformat(at.rstrip("Z")) - _dt.datetime.utcnow()).total_seconds()
                await asyncio.to_thread(jobs.requeue, job["id"], job["payload"], result, max(60, int(delay)))
            else:
                await asyncio.to_thread(jobs.finish, job["id"], result)
            return
        from venture_scans import IN_HUB
        local = IN_HUB.get((job["app"], job["kind"]))
        # Read-only scans run here, so they never start (and swap out) a venture process.
        data = await asyncio.to_thread(local, job) if local else await _call_venture(job)
        if data.get("requeue"):
            rq = data["requeue"]
            await asyncio.to_thread(jobs.requeue, job["id"], rq.get("payload", job["payload"]),
                                    data.get("result"), int(rq.get("delay", 0)))
        else:
            await asyncio.to_thread(jobs.finish, job["id"], data.get("result"))
        n = data.get("notify")
        if n and job["owner_uid"]:
            await asyncio.to_thread(notifications.notify, job["owner_uid"], n.get("title", "Job finished"),
                                    n.get("body", ""), app=job["app"], link=n.get("link", ""),
                                    level=n.get("level", "info"))
    except Exception as exc:
        status = await asyncio.to_thread(jobs.fail, job["id"], f"{type(exc).__name__}: {exc}")
        log.warning("job %s (%s/%s) failed: %s -> %s", job["id"], job["app"], job["kind"], exc, status)
        if status == "failed" and job["owner_uid"] and job["kind"] != "notify.email":
            try:
                await asyncio.to_thread(notifications.notify, job["owner_uid"], f"A background task failed: {job['label'] or job['kind']}",
                                        str(exc)[:500], app=job["app"], level="error")
            except Exception:
                pass


async def tick(limit: int = 5) -> int:
    """Run every job that is due right now. Returns how many were run."""
    if _tick_lock.locked():
        return 0
    async with _tick_lock:
        ran = 0
        try:
            while True:
                batch = await asyncio.to_thread(jobs.claim, limit)
                if not batch:
                    break
                await asyncio.gather(*(_run_job(j) for j in batch))
                ran += len(batch)
            _state["last_error"] = None
        except Exception as exc:
            _state["last_error"] = f"{type(exc).__name__}: {exc}"
            log.exception("job tick failed")
        _state["last_tick"] = jobs.now()
        _state["ran"] += ran
        return ran


async def run_forever() -> None:
    _state["running"] = True
    log.info("background jobs: polling every %ss", POLL_SECONDS)
    try:
        while True:
            await tick()
            await asyncio.sleep(POLL_SECONDS)
    finally:
        _state["running"] = False


def start() -> Optional[asyncio.Task]:
    if os.environ.get("JOBS_RUNNER", "1") == "0":
        return None
    return asyncio.create_task(run_forever())


# ── API ────────────────────────────────────────────────────────────────────
router = APIRouter(prefix="/api/platform", tags=["platform"])


def _me():
    from auth.auth_router import get_current_user_and_workspace
    return get_current_user_and_workspace


class ReadReq(BaseModel):
    ids: list[int] = []


class PrefsReq(BaseModel):
    email: bool


@router.get("/notifications")
def my_notifications(uw=Depends(_me())):
    user, _ = uw
    from app import mailer
    out = notifications.list_for(user.id)
    out["email"] = {**mailer.status(), "on": notifications.email_wanted(user.id)}
    return out


@router.post("/notifications/read")
def read_notifications(req: ReadReq, uw=Depends(_me())):
    user, _ = uw
    return {"marked": notifications.mark_read(user.id, req.ids or None)}


@router.put("/notifications/prefs")
def notification_prefs(req: PrefsReq, uw=Depends(_me())):
    user, _ = uw
    notifications.set_email(user.id, req.email)
    return {"email": req.email}


@router.get("/jobs")
def my_jobs(uw=Depends(_me())):
    user, _ = uw
    rows = jobs.list_jobs(owner_uid=user.id, limit=50)
    return {"jobs": [{k: j[k] for k in ("id", "app", "kind", "label", "status", "run_at", "attempts",
                                        "last_error", "result", "created", "updated")} for j in rows]}


@router.get("/status")
def runner_status():
    from app import mailer
    return {"runner": {k: _state[k] for k in ("running", "last_tick", "ran")},
            "poll_seconds": POLL_SECONDS, "email": mailer.status(),
            "tick_endpoint_enabled": bool(os.environ.get("JOBS_TICK_TOKEN", "").strip())}


@router.post("/tick")
async def external_tick(token: str = Query("")):
    """For a free cron/uptime service: wakes a sleeping server and runs due jobs."""
    want = os.environ.get("JOBS_TICK_TOKEN", "").strip()
    import hmac as _h
    if not want or not _h.compare_digest(token, want):
        raise HTTPException(status_code=403, detail="Set JOBS_TICK_TOKEN on the server and pass the same value in the token query parameter.")
    return {"ran": await tick()}
