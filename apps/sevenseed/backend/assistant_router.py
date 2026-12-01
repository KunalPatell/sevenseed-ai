"""Sevenseed Assistant: say what you need in plain words, and it gets done.

One message ("remind me to call the bank at 5, I take Metformin 500 at 8am and
8pm, I applied to Infosys today") becomes real actions in the user's account:

  remind       a reminder at a time -> a hub job that drops a notification
               (and an email, if the user turned email alerts on)
  add_medicine a daily medicine schedule in Pharmacy (dose reminders)
  track_job    a job application in Comonk (with follow-up reminders)
  my_day       what's on the user's plate today, read from their own data

The model only *plans* (strict JSON). Every action is validated here and runs
with the signed-in user's identity, so nothing touches anyone else's data.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
from pathlib import Path
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from sevenseed_common import identity, jobs, notifications

router = APIRouter(prefix="/api/assistant", tags=["assistant"])
_APPS = Path(__file__).resolve().parents[2]


def _me():
    from auth.auth_router import get_current_user_and_workspace
    return get_current_user_and_workspace


class RunReq(BaseModel):
    message: str
    tz_offset_min: int = 330   # minutes east of UTC; the page sends the browser's


class CancelReq(BaseModel):
    id: int


# ── planning ──────────────────────────────────────────────────────────────
_SYSTEM = """You turn a user's message into actions for their Sevenseed account.
Reply with STRICT JSON only: {"reply": "<one or two friendly sentences>", "actions": [ ... ]}
Each action is one of:
 {"tool":"remind","text":"<what to remind>","at":"YYYY-MM-DDTHH:MM"}       (user's local time, must be in the future)
 {"tool":"add_medicine","medicine":"<name>","dose":"<e.g. 500 mg, 1 tablet>","times":["HH:MM",...],"days":<number of days or 0 for ongoing>}
 {"tool":"track_job","company":"<company name>","role":"<role or empty>","status":"saved|applied"}
 {"tool":"my_day"}
Rules: only use these tools; extract every task in the message (there may be several);
resolve words like "tomorrow", "tonight" (21:00), "morning" (09:00), "evening" (18:00), "in 2 hours" from NOW;
if something is unclear or impossible, leave it out and ask about it in "reply". Never invent tasks.
If the user just asks what they have today or for a summary, use my_day. No markdown, JSON only."""


def _plan(request: Request, message: str, now_local: _dt.datetime) -> dict:
    from llm_gateway import try_complete
    out = try_complete(request, [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": f"NOW (user's local time): {now_local:%A %Y-%m-%d %H:%M}\nMessage: {message}"},
    ], temperature=0.1, max_tokens=900)
    if not out:
        raise HTTPException(503, "AI is busy right now. Add your own free Groq or Gemini key in your account (/account/) and try again.")
    text = out["text"] or ""
    try:
        plan = json.loads(text[text.find("{"): text.rfind("}") + 1])
    except Exception:
        raise HTTPException(502, "The AI's answer couldn't be understood. Please try again in simpler words.")
    if not isinstance(plan, dict):
        plan = {}
    acts = plan.get("actions") if isinstance(plan.get("actions"), list) else []
    return {"reply": str(plan.get("reply") or "")[:600], "actions": [a for a in acts if isinstance(a, dict)][:8],
            "provider": out.get("provider")}


# ── running actions ───────────────────────────────────────────────────────
_HM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _sign(user, ws) -> str:
    return identity.sign({"uid": user.id, "email": user.email, "name": user.full_name or "",
                          "ws": ws.id if ws else "", "plan": ws.plan_tier if ws else "FREE_BYOK"})


async def _venture(prefix: str, method: str, path: str, user, ws, body: Optional[dict] = None) -> dict:
    """Call a venture's API as this user (the same way the hub proxy does)."""
    from child_processes import CHILDREN, ensure_child_running
    await ensure_child_running(prefix)
    url = f"http://127.0.0.1:{int(CHILDREN[prefix]['port'])}/api/{path}"
    headers = {identity.HEADER: _sign(user, ws), "Content-Type": "application/json"}
    import asyncio
    last = None
    async with httpx.AsyncClient(timeout=30) as client:
        for _ in range(45):  # a cold venture can take a while to start
            try:
                r = await client.request(method, url, headers=headers, json=body)
                break
            except httpx.TransportError as e:
                last = e
                await asyncio.sleep(2)
        else:
            raise RuntimeError(f"{prefix} didn't start ({type(last).__name__})")
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 300:
        raise RuntimeError(str(data.get("detail") or data.get("error") or f"HTTP {r.status_code}"))
    return data


def _do_remind(a: dict, user, tz: int, now_local: _dt.datetime) -> dict:
    text = str(a.get("text") or "").strip()[:200]
    try:
        at = _dt.datetime.fromisoformat(str(a.get("at") or "")[:16])
    except ValueError:
        raise ValueError("I couldn't tell when to remind you.")
    if not text:
        raise ValueError("The reminder had no text.")
    if at <= now_local - _dt.timedelta(minutes=1):
        raise ValueError(f"{at:%d %b %H:%M} is already in the past.")
    if at > now_local + _dt.timedelta(days=366):
        raise ValueError("Reminders can be at most a year ahead.")
    run_at = (at - _dt.timedelta(minutes=tz)).replace(microsecond=0).isoformat() + "Z"
    jid = jobs.enqueue("hub", "assistant.remind", {"text": text, "local": f"{at:%a %d %b, %H:%M}", "at": f"{at:%Y-%m-%dT%H:%M}"},
                       run_at=run_at, owner_uid=user.id, scope=f"user:{user.id}", label=f"Reminder: {text[:80]}")
    return {"tool": "remind", "ok": True, "id": jid, "summary": f"Reminder set for {at:%a %d %b, %H:%M}: {text}"}


async def _do_medicine(a: dict, user, ws, tz: int, now_local: _dt.datetime) -> dict:
    med = str(a.get("medicine") or "").strip()[:80]
    times = sorted({f"{int(m.group(1)):02d}:{m.group(2)}" for t in (a.get("times") or [])
                    if (m := _HM.match(str(t).strip()))})
    if not med or not times:
        raise ValueError("I need the medicine name and at least one time.")
    try:
        days = max(0, min(int(a.get("days") or 0), 3650))
    except (TypeError, ValueError):
        days = 0
    end = (now_local + _dt.timedelta(days=days - 1)).strftime("%Y-%m-%d") if days else ""
    body = {"medicine": med, "dose": str(a.get("dose") or "")[:60], "times": times, "tz_offset_min": tz,
            "start_date": now_local.strftime("%Y-%m-%d"), "end_date": end, "notes": "Added by the Sevenseed Assistant"}
    d = await _venture("pharmacy", "POST", "meds", user, ws, body)
    span = f" for {days} days" if days else ""
    return {"tool": "add_medicine", "ok": True, "id": d.get("id"), "link": "/pharmacy/medicine-reminders.html",
            "summary": f"{med} {body['dose']} at {', '.join(times)} every day{span}".replace("  ", " ")}


async def _do_job(a: dict, user, ws) -> dict:
    company = str(a.get("company") or "").strip()[:100]
    if not company:
        raise ValueError("Which company was it?")
    role = str(a.get("role") or "").strip()[:100]
    status = "applied" if str(a.get("status")).lower() == "applied" else "saved"
    await _venture("comonk-ai", "POST", "applications", user, ws, {
        "company_id": -1, "custom_company_name": company, "status": status,
        "notes": (f"Role: {role}. " if role else "") + "Added by the Sevenseed Assistant"})
    what = "Applied to" if status == "applied" else "Saved"
    return {"tool": "track_job", "ok": True, "link": "/comonk-ai/app/",
            "summary": f"{what} {company}" + (f" ({role})" if role else "") +
                       (" — Comonk will remind you to follow up" if status == "applied" else "")}


def _do_my_day(user, tz: int, now_local: _dt.datetime) -> dict:
    """Read today's plate straight from the user's own data (no venture start-up needed)."""
    from sevenseed_common import store
    day, hm = now_local.strftime("%Y-%m-%d"), now_local.strftime("%H:%M")
    items: list[dict] = []
    # reminders still to come
    for j in jobs.list_jobs(owner_uid=user.id, kind="assistant.remind", limit=50):
        if j["status"] == "queued":
            items.append({"kind": "reminder", "id": j["id"], "text": j["payload"].get("text", ""),
                          "when": j["payload"].get("local", ""), "sort": j["payload"].get("at") or j["run_at"]})
    # medicines due today
    try:
        with store.connect("pharmacy", str(_APPS / "decode-forest-pharmacy" / "backend" / "db.sqlite3")) as con:
            rows = con.execute("SELECT * FROM med_schedules WHERE ss_uid=? AND active=1", (user.id,)).fetchall()
            logs = {(r["schedule_id"], r["slot"]): r["status"] for r in con.execute(
                "SELECT schedule_id, slot, status FROM med_dose_log WHERE ss_uid=? AND slot>=?", (user.id, day))}
        for r in rows:
            r = dict(r)
            if (r.get("start_date") and day < r["start_date"]) or (r.get("end_date") and day > r["end_date"]):
                continue
            for t in json.loads(r.get("times") or "[]"):
                st = logs.get((r["id"], f"{day} {t}")) or ("due" if t <= hm else "upcoming")
                items.append({"kind": "medicine", "schedule_id": r["id"], "slot": f"{day} {t}", "text": f"{r['medicine']} {r.get('dose') or ''}".strip(),
                              "when": t, "status": st, "link": "/pharmacy/medicine-reminders.html", "sort": f"{day}T{t}"})
    except Exception:
        pass  # no medicines yet (table not created)
    # job follow-ups that are due
    try:
        import time as _t
        with store.connect("comonk", str(_APPS / "comonk-ai" / "comonk.db")) as con:
            rows = con.execute(
                "SELECT a.custom_company_name AS name, a.next_followup_at AS f FROM applications a "
                "JOIN users u ON u.id=a.user_id WHERE u.ss_uid=? AND a.status='applied' AND a.next_followup_at>0 "
                "AND a.next_followup_at<=?", (user.id, _t.time() + 86400)).fetchall()
        for r in rows:
            items.append({"kind": "followup", "text": f"Follow up with {r['name'] or 'a company you applied to'}",
                          "when": "today", "link": "/comonk-ai/app/", "sort": f"{day}T00:00"})
    except Exception:
        pass
    unread = notifications.list_for(user.id, limit=20).get("unread", 0)
    items.sort(key=lambda x: str(x.get("sort", "")))
    for x in items:
        x.pop("sort", None)
    return {"tool": "my_day", "ok": True, "items": items, "unread": unread,
            "summary": f"{len(items)} thing{'s' if len(items) != 1 else ''} on your plate"}


@router.post("/run")
async def run(req: RunReq, request: Request, uw=Depends(_me())):
    user, ws = uw
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(400, "Tell me what you need.")
    if len(msg) > 2000:
        raise HTTPException(400, "Please keep it under 2000 characters.")
    tz = max(-720, min(int(req.tz_offset_min), 840))
    now_local = _dt.datetime.utcnow() + _dt.timedelta(minutes=tz)
    import asyncio
    plan = await asyncio.to_thread(_plan, request, msg, now_local)
    results = []
    for a in plan["actions"]:
        tool = a.get("tool")
        try:
            if tool == "remind":
                results.append(_do_remind(a, user, tz, now_local))
            elif tool == "add_medicine":
                results.append(await _do_medicine(a, user, ws, tz, now_local))
            elif tool == "track_job":
                results.append(await _do_job(a, user, ws))
            elif tool == "my_day":
                results.append(await asyncio.to_thread(_do_my_day, user, tz, now_local))
        except Exception as e:
            results.append({"tool": tool, "ok": False, "summary": str(e)[:300]})
    return {"reply": plan["reply"], "results": results, "provider": plan["provider"]}


@router.get("/today")
def today(request: Request, tz_offset_min: int = 330, uw=Depends(_me())):
    user, _ = uw
    tz = max(-720, min(int(tz_offset_min), 840))
    return _do_my_day(user, tz, _dt.datetime.utcnow() + _dt.timedelta(minutes=tz))


@router.post("/reminders/cancel")
def cancel(req: CancelReq, uw=Depends(_me())):
    user, _ = uw
    if not jobs.cancel(req.id, app="hub", scope=f"user:{user.id}"):
        raise HTTPException(404, "That reminder isn't waiting any more.")
    return {"cancelled": True}


# Hub job handler (registered in jobs_runner.HUB_HANDLERS)
def remind_job(job: dict) -> dict:
    p = job["payload"]
    notifications.notify(job["owner_uid"], f"⏰ {p.get('text', 'Reminder')}", f"Your reminder for {p.get('local', 'now')}.",
                         app="assistant", link="/assistant/", level="action")
    return {"notified": True}
