# -*- coding: utf-8 -*-
"""Saved Brain AI automations: list, test, schedule, signed webhooks, run history and approvals.

* A schedule is a durable Sevenseed background job (survives redeploys). Each run
  re-schedules the next one. Shortest interval is 6 hours.
* A webhook is POST /sevenforce/api/brain/hooks/{automation_id} with an HMAC-SHA256
  of the raw body in ``X-Sevenforce-Signature: sha256=<hex>``. The same event
  (``X-Event-Id`` header, else the body hash) creates one run, however often it is sent.
* Runs made by a schedule or webhook wait in the approval inbox when the automation
  requires approval. Nothing here sends anything outside Sevenforce by itself.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

import brain_workspace as bw

router = APIRouter(prefix="/api/brain", tags=["Brain AI automations"])
EVERY_CHOICES = (0, 6, 12, 24, 168)
HOOK_LIMIT_PER_HOUR = 30


class _NoKeys:
    """Scheduled and webhook runs have no browser, so they use the server's AI keys (or the offline brief)."""
    headers: Dict[str, str] = {}


def _auto(con, auto_id: str, ws_id: str):
    row = con.execute("SELECT * FROM brain_automations WHERE id=? AND ws_id=?", (auto_id, ws_id)).fetchone()
    if not row:
        raise HTTPException(404, "Automation not found in this workspace.")
    return row


def _steps(row) -> List[bw.ChainStep]:
    return [bw.ChainStep(employee=s.get("employee", "maya"), instruction=s.get("instruction", row["name"]))
            for s in json.loads(row["steps_json"] or "[]")]


def _next_run(every_hours: int, at_time: str, tz: int, after: Optional[_dt.datetime] = None) -> str:
    now = after or _dt.datetime.utcnow()
    if every_hours >= 24 and at_time:
        hh, mm = (int(x) for x in at_time.split(":"))
        local = now + _dt.timedelta(minutes=tz)
        cand = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
        while cand <= local:
            cand += _dt.timedelta(days=1)
        if every_hours == 168:
            cand = cand if cand - local >= _dt.timedelta(hours=1) else cand + _dt.timedelta(days=7)
        utc = cand - _dt.timedelta(minutes=tz)
    else:
        utc = now + _dt.timedelta(hours=every_hours)
    return utc.replace(microsecond=0).isoformat() + "Z"


def _public(row, runs: Optional[list] = None) -> Dict[str, Any]:
    d = dict(row)
    out = {k: d.get(k) for k in ("id", "name", "goal", "requires_approval", "every_hours", "at_time",
                                   "tz_offset_min", "next_run_at", "created_at")}
    out["steps"] = json.loads(d.get("steps_json") or "[]")
    out["webhook"] = bool(d.get("hook_secret"))
    out["webhook_path"] = f"/sevenforce/api/brain/hooks/{d['id']}"
    if runs is not None:
        out["recent_runs"] = runs
    return out


def _run_summary(r) -> Dict[str, Any]:
    d = dict(r)
    return {k: d.get(k) for k in ("id", "status", "trigger", "automation_id", "created_at", "error", "decided_at",
                                   "approved_by", "mode")} | {"goal": (d.get("prompt") or "")[:200],
                                                               "steps_done": len(json.loads(d.get("steps_json") or "[]")),
                                                               "steps_total": len(json.loads(d.get("plan_json") or "[]"))}


# ── automations ─────────────────────────────────────────────────────────────
class AutoReq(BaseModel):
    name: str
    goal: str = ""
    steps: List[Dict[str, str]]
    requires_approval: bool = True


@router.get("/automations")
def list_automations(x_sf_workspace: Optional[str] = Header(default=None)):
    ws = bw._get_private_workspace(x_sf_workspace)
    with bw._c() as con:
        rows = con.execute("SELECT * FROM brain_automations WHERE ws_id=? ORDER BY created_at DESC", (ws["id"],)).fetchall()
        out = []
        for r in rows:
            runs = con.execute("SELECT * FROM brain_runs WHERE ws_id=? AND automation_id=? ORDER BY created_at DESC LIMIT 5",
                               (ws["id"], r["id"])).fetchall()
            out.append(_public(r, [_run_summary(x) for x in runs]))
    return {"automations": out, "employees": sorted(bw.EMPLOYEES)}


@router.put("/automations/{auto_id}")
def update_automation(auto_id: str, req: AutoReq, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = bw._get_private_workspace(x_sf_workspace)
    steps = [{"employee": s.get("employee", "maya")[:30], "instruction": s.get("instruction", "")[:1000]}
             for s in req.steps[:5] if s.get("instruction", "").strip()]
    if not steps:
        raise HTTPException(400, "Add at least one step with an instruction.")
    with bw._c() as con:
        _auto(con, auto_id, ws["id"])
        con.execute("UPDATE brain_automations SET name=?, goal=?, steps_json=?, requires_approval=? WHERE id=?",
                    (req.name[:120], req.goal[:1000], json.dumps(steps), 1 if req.requires_approval else 0, auto_id))
    return {"status": "ok"}


@router.delete("/automations/{auto_id}")
def delete_automation(auto_id: str, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = bw._get_private_workspace(x_sf_workspace)
    with bw._c() as con:
        row = _auto(con, auto_id, ws["id"])
        con.execute("DELETE FROM brain_automations WHERE id=?", (auto_id,))
    _cancel_job(row["job_id"], ws["id"])
    return {"status": "deleted"}


class RunNowReq(BaseModel):
    goal: str = ""
    test: bool = False


@router.post("/automations/{auto_id}/run")
def run_now(auto_id: str, req: RunNowReq, request: Request, x_sf_workspace: Optional[str] = Header(default=None)):
    """Run now. ``test`` runs record as a test and can never be approved for use."""
    ws = bw._get_private_workspace(x_sf_workspace)
    with bw._c() as con:
        row = _auto(con, auto_id, ws["id"])
    goal = req.goal.strip()[:2000] or row["goal"] or row["name"]
    return bw.execute_chain(ws, goal, _steps(row), bool(row["requires_approval"]), request,
                            trigger="test" if req.test else "manual", automation_id=auto_id)


# ── schedule ────────────────────────────────────────────────────────────────
class ScheduleReq(BaseModel):
    every_hours: int = 0
    at_time: str = ""
    tz_offset_min: int = 330


def _cancel_job(job_id, ws_id: str) -> None:
    if not job_id:
        return
    try:
        from sevenseed_common import jobs
        jobs.cancel(int(job_id), app="sevenforce", scope=f"brain:{ws_id}")
    except Exception:
        pass


@router.put("/automations/{auto_id}/schedule")
def set_schedule(auto_id: str, req: ScheduleReq, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = bw._get_private_workspace(x_sf_workspace)
    if req.every_hours not in EVERY_CHOICES:
        raise HTTPException(400, "Choose off, every 6 hours, every 12 hours, daily or weekly.")
    at = req.at_time.strip()
    if at:
        try:
            hh, mm = (int(x) for x in at.split(":"))
            assert 0 <= hh < 24 and 0 <= mm < 60
            at = f"{hh:02d}:{mm:02d}"
        except Exception:
            raise HTTPException(400, "Time must look like 09:30.")
    tz = max(-720, min(840, int(req.tz_offset_min)))
    with bw._c() as con:
        row = _auto(con, auto_id, ws["id"])
    _cancel_job(row["job_id"], ws["id"])
    job_id, nxt = 0, ""
    if req.every_hours:
        try:
            from sevenseed_common import jobs
        except Exception:
            raise HTTPException(503, "Scheduling needs the Sevenseed background job service, which is not available here.")
        nxt = _next_run(req.every_hours, at, tz)
        job_id = jobs.enqueue("sevenforce", "brain.automation.run", {"automation_id": auto_id, "ws_id": ws["id"]},
                              run_at=nxt, scope=f"brain:{ws['id']}", label=f"Automation: {row['name'][:80]}")
    with bw._c() as con:
        con.execute("UPDATE brain_automations SET every_hours=?, at_time=?, tz_offset_min=?, next_run_at=?, job_id=? WHERE id=?",
                    (req.every_hours, at, tz, nxt, job_id, auto_id))
    return {"status": "ok", "every_hours": req.every_hours, "at_time": at, "next_run_at": nxt}


def scheduled_run_job(job: dict) -> dict:
    """Background job: run one scheduled automation, then book the next run."""
    p = job.get("payload") or {}
    with bw._c() as con:
        row = con.execute("SELECT * FROM brain_automations WHERE id=? AND ws_id=?",
                          (p.get("automation_id"), p.get("ws_id"))).fetchone()
        ws = con.execute("SELECT * FROM brain_workspaces WHERE id=?", (p.get("ws_id"),)).fetchone()
    if not row or not ws or not row["every_hours"] or int(row["job_id"] or 0) != int(job.get("id") or 0):
        return {"ok": True, "result": {"skipped": "schedule removed"}}
    try:
        res = bw.execute_chain(ws, row["goal"] or row["name"], _steps(row), bool(row["requires_approval"]), _NoKeys(),
                               trigger="schedule", automation_id=row["id"],
                               event_key=f"schedule:{job.get('id')}:{row['next_run_at']}")
        result = {"run_id": res["run_id"], "status": res["status"]}
    except HTTPException as exc:
        result = {"error": exc.detail}
    except Exception as exc:  # the same slot already produced a run (retry after a crash)
        result = {"error": f"{type(exc).__name__}: {exc}"}
    nxt = _next_run(int(row["every_hours"]), row["at_time"] or "", int(row["tz_offset_min"] or 0))
    with bw._c() as con:
        con.execute("UPDATE brain_automations SET next_run_at=? WHERE id=?", (nxt, row["id"]))
    delay = (_dt.datetime.fromisoformat(nxt.rstrip("Z")) - _dt.datetime.utcnow()).total_seconds()
    return {"ok": True, "result": result, "requeue": {"payload": p, "delay": max(60, int(delay))}}


# ── signed webhooks ─────────────────────────────────────────────────────────
@router.post("/automations/{auto_id}/webhook")
def enable_webhook(auto_id: str, disable: bool = False, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = bw._get_private_workspace(x_sf_workspace)
    secret = "" if disable else "whsec_" + secrets.token_urlsafe(24)
    with bw._c() as con:
        _auto(con, auto_id, ws["id"])
        con.execute("UPDATE brain_automations SET hook_secret=? WHERE id=?", (secret, auto_id))
    if disable:
        return {"status": "disabled"}
    return {"status": "enabled", "path": f"/sevenforce/api/brain/hooks/{auto_id}", "secret": secret,
            "note": "Copy the secret now; it is shown only once. Creating a new one stops the old one."}


@router.post("/hooks/{auto_id}")
async def incoming_webhook(auto_id: str, request: Request):
    body = await request.body()
    if len(body) > 20_000:
        raise HTTPException(413, "Event body is larger than 20 KB.")
    with bw._c() as con:
        row = con.execute("SELECT * FROM brain_automations WHERE id=?", (auto_id,)).fetchone()
    sig = (request.headers.get("x-sevenforce-signature") or "").removeprefix("sha256=").strip()
    if not row or not row["hook_secret"] or not sig:
        raise HTTPException(404, "Not Found")
    good = hmac.new(row["hook_secret"].encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(good, sig):
        raise HTTPException(401, "Signature does not match.")
    event = (request.headers.get("x-event-id") or "").strip()[:120] or hashlib.sha256(body).hexdigest()
    with bw._c() as con:
        dup = con.execute("SELECT id, status FROM brain_runs WHERE automation_id=? AND event_key=?",
                          (auto_id, "hook:" + event)).fetchone()
        if dup:
            return {"status": "duplicate", "run_id": dup["id"], "run_status": dup["status"]}
        since = (_dt.datetime.utcnow() - _dt.timedelta(hours=1)).replace(microsecond=0).isoformat() + "Z"
        n = con.execute("SELECT COUNT(*) FROM brain_runs WHERE automation_id=? AND trigger='webhook' AND created_at>?",
                        (auto_id, since)).fetchone()[0]
        ws = con.execute("SELECT * FROM brain_workspaces WHERE id=?", (row["ws_id"],)).fetchone()
    if n >= HOOK_LIMIT_PER_HOUR:
        raise HTTPException(429, f"This automation already ran {HOOK_LIMIT_PER_HOUR} times from its webhook in the last hour.")
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        data = {"text": body.decode("utf-8", "replace")}
    goal = (row["goal"] or row["name"])
    detail = data.get("goal") if isinstance(data, dict) and isinstance(data.get("goal"), str) else ""
    goal = f"{goal}\n\nEvent: {detail or json.dumps(data, ensure_ascii=False)[:1500]}"
    from starlette.concurrency import run_in_threadpool
    try:
        res = await run_in_threadpool(bw.execute_chain, ws, goal, _steps(row), bool(row["requires_approval"]), _NoKeys(),
                                      trigger="webhook", automation_id=auto_id, event_key="hook:" + event)
    except HTTPException:
        raise
    except Exception:  # two copies of the same event arrived at once; the other one made the run
        with bw._c() as con:
            dup = con.execute("SELECT id, status FROM brain_runs WHERE automation_id=? AND event_key=?",
                              (auto_id, "hook:" + event)).fetchone()
        if dup:
            return {"status": "duplicate", "run_id": dup["id"], "run_status": dup["status"]}
        raise
    return {"status": "accepted", "run_id": res["run_id"], "run_status": res["status"]}


# ── run history, approvals, resume ──────────────────────────────────────────
@router.get("/runs")
def list_runs(status: str = "", automation_id: str = "", x_sf_workspace: Optional[str] = Header(default=None)):
    ws = bw._get_private_workspace(x_sf_workspace)
    q, args = "SELECT * FROM brain_runs WHERE ws_id=?", [ws["id"]]
    if status:
        q += " AND status=?"
        args.append(status)
    if automation_id:
        q += " AND automation_id=?"
        args.append(automation_id)
    with bw._c() as con:
        rows = con.execute(q + " ORDER BY created_at DESC LIMIT 100", args).fetchall()
    return {"runs": [_run_summary(r) for r in rows]}


@router.get("/runs/{run_id}")
def get_run(run_id: str, x_sf_workspace: Optional[str] = Header(default=None)):
    ws = bw._get_private_workspace(x_sf_workspace)
    with bw._c() as con:
        r = con.execute("SELECT * FROM brain_runs WHERE id=? AND ws_id=?", (run_id, ws["id"])).fetchone()
    if not r:
        raise HTTPException(404, "Run not found in this workspace.")
    d = _run_summary(r)
    d.update(goal=r["prompt"], output=r["output_text"], steps=json.loads(r["steps_json"] or "[]"),
             plan=json.loads(r["plan_json"] or "[]"), evidence=json.loads(r["context_used_json"] or "[]"))
    return d


class DecideReq(BaseModel):
    approve: bool
    by: str = ""


@router.post("/runs/{run_id}/decide")
def decide_run(run_id: str, req: DecideReq, x_sf_workspace: Optional[str] = Header(default=None)):
    """Approve or reject a run waiting in the inbox. A decision is final."""
    ws = bw._get_private_workspace(x_sf_workspace)
    status = "approved" if req.approve else "rejected"
    with bw._c() as con:
        n = con.execute("UPDATE brain_runs SET status=?, approved_by=?, decided_at=? WHERE id=? AND ws_id=? "
                        "AND status='awaiting_approval'",
                        (status, (req.by or "Workspace owner")[:80], bw._now(), run_id, ws["id"])).rowcount
    if not n:
        raise HTTPException(409, "Only a run that is waiting for approval can be approved or rejected.")
    return {"status": status, "run_id": run_id}


@router.post("/runs/{run_id}/resume")
def resume_run(run_id: str, request: Request, x_sf_workspace: Optional[str] = Header(default=None)):
    """Continue a failed run from its last saved step."""
    ws = bw._get_private_workspace(x_sf_workspace)
    with bw._c() as con:
        r = con.execute("SELECT * FROM brain_runs WHERE id=? AND ws_id=?", (run_id, ws["id"])).fetchone()
    if not r:
        raise HTTPException(404, "Run not found in this workspace.")
    if r["status"] != "failed":
        raise HTTPException(409, "Only a failed run can be resumed.")
    plan = [bw.ChainStep(**s) for s in json.loads(r["plan_json"] or "[]")]
    return bw.execute_chain(ws, r["prompt"], plan, bool(r["require_approval"]), request, trigger=r["trigger"] or "manual",
                            automation_id=r["automation_id"] or "", event_key=r["event_key"], run_id=run_id,
                            done=json.loads(r["steps_json"] or "[]"))


JOB_HANDLERS = {"brain.automation.run": scheduled_run_job}
