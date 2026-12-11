# -*- coding: utf-8 -*-
"""In-app notifications for Sevenseed accounts, with optional email.

Any venture calls ``notify(owner_uid, ...)`` when something needs the user:
a customer asked for a person, a scheduled broadcast finished, a job failed.
The notification shows on /account/ right away. If the user allows email and
the server has an email provider configured, a hub job emails it too.
"""
from __future__ import annotations

import os
from typing import Optional

from . import jobs

_ready = False


def _c():
    return jobs._c()


def init() -> None:
    global _ready
    if _ready:
        return
    with _c() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS notifications(
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner_uid TEXT NOT NULL, app TEXT DEFAULT '',
            title TEXT NOT NULL, body TEXT DEFAULT '', link TEXT DEFAULT '', level TEXT DEFAULT 'info',
            created TEXT NOT NULL, read_at TEXT DEFAULT '')""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_notif_owner ON notifications(owner_uid, id)")
        con.execute("""CREATE TABLE IF NOT EXISTS notify_prefs(
            owner_uid TEXT PRIMARY KEY, email INTEGER DEFAULT 1, updated TEXT DEFAULT '')""")
    _ready = True


def email_configured() -> bool:
    """Same rule as the hub's app/mailer.py: is any email provider fully set up?"""
    e = lambda k: os.environ.get(k, "").strip()  # noqa: E731
    return bool((e("RESEND_API_KEY") and e("NOTIFY_FROM")) or (e("BREVO_API_KEY") and e("NOTIFY_FROM"))
                or (e("SMTP_HOST") and e("SMTP_USER") and e("SMTP_PASSWORD")))


def email_wanted(owner_uid: str) -> bool:
    init()
    with _c() as con:
        r = con.execute("SELECT email FROM notify_prefs WHERE owner_uid=?", (owner_uid,)).fetchone()
    return True if r is None else bool(r["email"])


def set_email(owner_uid: str, on: bool) -> None:
    init()
    with _c() as con:
        con.execute("INSERT OR REPLACE INTO notify_prefs(owner_uid,email,updated) VALUES(?,?,?)",
                    (owner_uid, int(bool(on)), jobs.now()))


def notify(owner_uid: str, title: str, body: str = "", *, app: str = "", link: str = "",
           level: str = "info", email: bool = True) -> Optional[int]:
    """Create a notification. Silently does nothing for visitors (no owner)."""
    if not owner_uid:
        return None
    init()
    with _c() as con:
        cur = con.execute(
            "INSERT INTO notifications(owner_uid,app,title,body,link,level,created) VALUES(?,?,?,?,?,?,?)",
            (owner_uid, app, title[:200], body[:2000], link[:500], level, jobs.now()))
        nid = int(cur.lastrowid)
    if email and email_configured() and email_wanted(owner_uid):
        jobs.enqueue("hub", "notify.email", {"notification_id": nid}, owner_uid=owner_uid,
                     label=f"Email: {title[:80]}", max_attempts=3)
    return nid


def list_for(owner_uid: str, limit: int = 50) -> dict:
    init()
    with _c() as con:
        rows = [dict(r) for r in con.execute(
            "SELECT * FROM notifications WHERE owner_uid=? ORDER BY id DESC LIMIT ?", (owner_uid, int(limit))).fetchall()]
        unread = con.execute("SELECT COUNT(*) FROM notifications WHERE owner_uid=? AND (read_at IS NULL OR read_at='')",
                             (owner_uid,)).fetchone()[0]
    return {"notifications": rows, "unread": int(unread)}


def get(nid: int) -> Optional[dict]:
    init()
    with _c() as con:
        r = con.execute("SELECT * FROM notifications WHERE id=?", (int(nid),)).fetchone()
    return dict(r) if r else None


def mark_read(owner_uid: str, ids: Optional[list[int]] = None) -> int:
    init()
    with _c() as con:
        if ids:
            marks = ",".join("?" for _ in ids)
            cur = con.execute(f"UPDATE notifications SET read_at=? WHERE owner_uid=? AND id IN ({marks}) "
                              "AND (read_at IS NULL OR read_at='')", (jobs.now(), owner_uid, *[int(i) for i in ids]))
        else:
            cur = con.execute("UPDATE notifications SET read_at=? WHERE owner_uid=? AND (read_at IS NULL OR read_at='')",
                              (jobs.now(), owner_uid))
        return cur.rowcount


def staff_emails(env_names: tuple = ()) -> list[str]:
    """Operators to alert: SEVENSEED_ADMIN_EMAILS plus any venture-specific env vars named."""
    out: list[str] = []
    for name in ("SEVENSEED_ADMIN_EMAILS",) + tuple(env_names):
        for e in os.environ.get(name, "").split(","):
            e = e.strip().lower()
            if e and e not in out:
                out.append(e)
    return out


def notify_staff(subject: str, text: str, *, env_names: tuple = ()) -> Optional[int]:
    """Email this deployment's operators (a new order, help or repair request) via the hub job queue.

    Does nothing when no operator email or no email provider is set up; the
    request itself is already stored, and staff see it in their queue page.
    """
    if not staff_emails(env_names) or not email_configured():
        return None
    return jobs.enqueue("hub", "notify.staff", {"subject": subject[:200], "text": text[:8000],
                                                "env_names": list(env_names)},
                        label=f"Staff alert: {subject[:80]}", max_attempts=3)
