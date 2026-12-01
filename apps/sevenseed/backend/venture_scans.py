"""Recurring venture scans run inside the hub process.

The server keeps only one venture process alive at a time (memory limit), so a
job that had to start Pharmacy every 2 minutes would keep killing whatever
venture the user had open. These scans only read the venture's tables and drop
notifications, so the hub does them straight from the shared store instead.
Same logic as med_reminders.scan (pharmacy) and _followups_scan (comonk).
"""
from __future__ import annotations

import datetime as _dt
import json
import time
from pathlib import Path

from sevenseed_common import notifications, store

_APPS = Path(__file__).resolve().parents[2]
PHARMACY_DB = str(_APPS / "decode-forest-pharmacy" / "backend" / "db.sqlite3")
COMONK_DB = str(_APPS / "comonk-ai" / "comonk.db")
_LATE_LIMIT_MIN = 90
MEDS_EVERY = 120


def _has_table(con, name: str) -> bool:
    try:
        con.execute(f"SELECT 1 FROM {name} LIMIT 1").fetchall()
        return True
    except Exception:
        return False


def meds_scan(job: dict) -> dict:
    sent = 0
    with store.connect("pharmacy", PHARMACY_DB) as con:
        if not _has_table(con, "med_schedules"):
            return {"result": {"skipped": "no schedules yet"}, "requeue": {"payload": {}, "delay": MEDS_EVERY}}
        for r in con.execute("SELECT * FROM med_schedules WHERE active=1").fetchall():
            s = dict(r)
            times = json.loads(s.get("times") or "[]")
            now = _dt.datetime.utcnow() + _dt.timedelta(minutes=int(s.get("tz_offset_min") or 0))
            now_s = now.strftime("%Y-%m-%d %H:%M")
            last = s.get("last_sent") or ""
            newest = last
            for back in (1, 0):  # yesterday too, for doses just after midnight
                day = (now - _dt.timedelta(days=back)).strftime("%Y-%m-%d")
                if (s.get("start_date") and day < s["start_date"]) or (s.get("end_date") and day > s["end_date"]):
                    continue
                for t in times:
                    slot = f"{day} {t}"
                    if not (last < slot <= now_s):
                        continue
                    newest = max(newest, slot)
                    age = (now - _dt.datetime.strptime(slot, "%Y-%m-%d %H:%M")).total_seconds() / 60
                    if age > _LATE_LIMIT_MIN:
                        continue  # the server was asleep; a reminder hours late does more harm than good
                    notifications.notify(
                        s["ss_uid"], f"Time to take {s['medicine']}" + (f" ({s['dose']})" if s.get("dose") else ""),
                        f"Your {t} dose." + (f" {s['notes']}" if s.get("notes") else "") +
                        " Open your reminders to mark it taken.",
                        app="pharmacy", link="/pharmacy/medicine-reminders.html", level="action")
                    sent += 1
            if newest != last:
                con.execute("UPDATE med_schedules SET last_sent=? WHERE id=?", (newest, s["id"]))
    return {"result": {"reminders": sent}, "requeue": {"payload": {}, "delay": MEDS_EVERY}}


def followups_scan(job: dict) -> dict:
    sent = 0
    with store.connect("comonk", COMONK_DB) as con:
        if not _has_table(con, "applications"):
            return {"result": {"skipped": "no applications yet"}, "requeue": {"payload": {}, "delay": 3600}}
        rows = con.execute(
            "SELECT a.id, a.custom_company_name, a.next_followup_at, u.ss_uid "
            "FROM applications a JOIN users u ON u.id=a.user_id "
            "WHERE a.status='applied' AND a.next_followup_at>0 AND a.next_followup_at<=? "
            "AND (a.followup_notified_at IS NULL OR a.followup_notified_at<a.next_followup_at-1) "
            "AND u.ss_uid<>''", (time.time(),)).fetchall()
        for r in rows[:200]:
            name = r["custom_company_name"]
            notifications.notify(r["ss_uid"], f"Time to follow up with {name}" if name else "Time to follow up on an application",
                                 "You applied a while ago and haven't heard back. A short, polite follow-up "
                                 "email often gets a reply. Comonk can draft it for you.",
                                 app="comonk-ai", link="/comonk-ai/app/", level="action")
            con.execute("UPDATE applications SET followup_notified_at=? WHERE id=?", (r["next_followup_at"], r["id"]))
            sent += 1
    return {"result": {"reminders": sent}, "requeue": {"payload": {}, "delay": 3600}}


# (venture app, job kind) -> handler run in the hub instead of the venture
IN_HUB = {("pharmacy", "meds.scan"): meds_scan, ("comonk-ai", "followups.scan"): followups_scan}
