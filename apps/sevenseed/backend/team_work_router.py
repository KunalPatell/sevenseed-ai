# -*- coding: utf-8 -*-
"""Sevenforce Team Work: one shared place for a team's daily work.

A team (workspace) is created by one signed-in person, who shares a join code. Members get:
  * tasks with an owner, due date, priority and repeat (daily/weekly/monthly tasks come back
    by themselves when ticked off, so routine work never has to be re-entered);
  * "My day": what is overdue, due today and coming up, in the order to do it;
  * a 1-minute daily stand-up (done / doing / blocked) instead of a status meeting;
  * leave requests that an admin approves, visible to the whole team.

All under /api/sevenforce/team. Every call needs a signed-in Sevenseed account and, inside a
team, membership of it. Roles: owner > admin > member.
"""

import datetime as dt
import secrets
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

import venture_common as vc
from app.ratelimit import check_rate_limit
from sevenseed_common import store

router = APIRouter(prefix="/api/sevenforce/team", tags=["sevenforce-team"])
PRIORITIES = ("high", "normal", "low")
STATUSES = ("todo", "doing", "done")
REPEATS = ("none", "daily", "weekdays", "weekly", "monthly")
ROLES = ("owner", "admin", "member")
LEAVE_STATUSES = ("pending", "approved", "rejected", "cancelled")
_ready: set = set()


def _c():
    import automusk_router
    path = automusk_router.DB_PATH
    con = store.connect("sevenforce", path)
    if path not in _ready:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS sf_team_ws(
                id TEXT PRIMARY KEY, name TEXT, join_code TEXT UNIQUE, owner_uid TEXT, created_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS sf_team_members(
                ws_id TEXT NOT NULL, uid TEXT NOT NULL, name TEXT, role TEXT, joined_at TEXT, PRIMARY KEY(ws_id, uid))""")
            con.execute("""CREATE TABLE IF NOT EXISTS sf_team_tasks(
                id TEXT PRIMARY KEY, ws_id TEXT NOT NULL, title TEXT, notes TEXT DEFAULT '', assignee_uid TEXT DEFAULT '',
                created_by TEXT, due TEXT DEFAULT '', priority TEXT DEFAULT 'normal', status TEXT DEFAULT 'todo',
                repeat TEXT DEFAULT 'none', created_at TEXT, updated_at TEXT, done_at TEXT DEFAULT '')""")
            con.execute("""CREATE TABLE IF NOT EXISTS sf_team_checkins(
                ws_id TEXT NOT NULL, uid TEXT NOT NULL, day TEXT NOT NULL, done TEXT DEFAULT '', doing TEXT DEFAULT '',
                blocked TEXT DEFAULT '', updated_at TEXT, PRIMARY KEY(ws_id, uid, day))""")
            con.execute("""CREATE TABLE IF NOT EXISTS sf_team_leaves(
                id TEXT PRIMARY KEY, ws_id TEXT NOT NULL, uid TEXT, start TEXT, end_day TEXT, kind TEXT DEFAULT 'leave',
                reason TEXT DEFAULT '', status TEXT DEFAULT 'pending', decided_by TEXT DEFAULT '', created_at TEXT, updated_at TEXT)""")
        _ready.add(path)
        con = store.connect("sevenforce", path)
    return con


def _today() -> str:
    return dt.date.today().isoformat()


def _me(request: Request) -> str:
    u = vc.uid(request)
    if not u:
        raise HTTPException(401, "Sign in to use Team Work.")
    return u


def _member(con, ws: str, uid: str, *, need: str = "member") -> dict:
    r = con.execute("SELECT * FROM sf_team_members WHERE ws_id=? AND uid=?", (ws, uid)).fetchone()
    if not r:
        raise HTTPException(404, "Team not found, or you are not in it.")
    if ROLES.index(r["role"]) > ROLES.index(need):
        raise HTTPException(403, f"Only a team {need} can do this.")
    return dict(r)


def _names(con, ws: str) -> dict:
    return {r["uid"]: r["name"] for r in con.execute("SELECT uid, name FROM sf_team_members WHERE ws_id=?", (ws,)).fetchall()}


def _task(r, names: dict) -> dict:
    d = dict(r)
    d["assignee_name"] = names.get(d.get("assignee_uid") or "", "")
    d["created_by_name"] = names.get(d.get("created_by") or "", "")
    return d


def _next_due(due: str, repeat: str) -> str:
    try:
        d = dt.date.fromisoformat(due) if due else dt.date.today()
    except ValueError:
        d = dt.date.today()
    base = max(d, dt.date.today() - dt.timedelta(days=1))
    if repeat == "daily":
        n = base + dt.timedelta(days=1)
    elif repeat == "weekdays":
        n = base + dt.timedelta(days=1)
        while n.weekday() >= 5:
            n += dt.timedelta(days=1)
    elif repeat == "weekly":
        n = d + dt.timedelta(days=7)
        while n <= dt.date.today() - dt.timedelta(days=1):
            n += dt.timedelta(days=7)
    else:  # monthly
        m = d.month % 12 + 1
        y = d.year + (1 if d.month == 12 else 0)
        n = dt.date(y, m, min(d.day, 28))
    return n.isoformat()


# ---------------------------------------------------------------- teams
class NewTeam(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    your_name: str = Field(min_length=1, max_length=60)


class JoinTeam(BaseModel):
    code: str = Field(min_length=6, max_length=20)
    your_name: str = Field(min_length=1, max_length=60)


class MemberPatch(BaseModel):
    role: Optional[str] = None
    name: Optional[str] = Field(None, min_length=1, max_length=60)


@router.post("")
def create_team(t: NewTeam, request: Request):
    me = _me(request)
    check_rate_limit(request, bucket="sf_team_new", limit=10, window_s=3600)
    ws, now = secrets.token_hex(6), vc.now()
    with _c() as con:
        con.execute("INSERT INTO sf_team_ws(id,name,join_code,owner_uid,created_at) VALUES(?,?,?,?,?)",
                    (ws, vc.clean(t.name, 80), vc.code("TEAM", 6), me, now))
        con.execute("INSERT INTO sf_team_members(ws_id,uid,name,role,joined_at) VALUES(?,?,?,?,?)",
                    (ws, me, vc.clean(t.your_name, 60), "owner", now))
    return team(ws, request)


@router.get("")
def my_teams(request: Request):
    me = _me(request)
    with _c() as con:
        rows = con.execute("SELECT w.id, w.name, m.role, (SELECT COUNT(*) FROM sf_team_members x WHERE x.ws_id=w.id) AS members "
                           "FROM sf_team_ws w JOIN sf_team_members m ON m.ws_id=w.id WHERE m.uid=? ORDER BY w.name", (me,)).fetchall()
    return {"teams": [dict(r) for r in rows]}


@router.post("/join")
def join_team(j: JoinTeam, request: Request):
    me = _me(request)
    check_rate_limit(request, bucket="sf_team_join", limit=20, window_s=600)
    with _c() as con:
        w = con.execute("SELECT id FROM sf_team_ws WHERE join_code=?", (j.code.strip().upper(),)).fetchone()
        if not w:
            raise HTTPException(404, "No team has that join code. Ask your team owner for the current code.")
        if not con.execute("SELECT 1 FROM sf_team_members WHERE ws_id=? AND uid=?", (w["id"], me)).fetchone():
            con.execute("INSERT INTO sf_team_members(ws_id,uid,name,role,joined_at) VALUES(?,?,?,?,?)",
                        (w["id"], me, vc.clean(j.your_name, 60), "member", vc.now()))
    return team(w["id"], request)


@router.get("/{ws}")
def team(ws: str, request: Request):
    me = _me(request)
    with _c() as con:
        m = _member(con, ws, me)
        w = con.execute("SELECT * FROM sf_team_ws WHERE id=?", (ws,)).fetchone()
        members = [dict(r) for r in con.execute(
            "SELECT uid, name, role, joined_at FROM sf_team_members WHERE ws_id=? ORDER BY name", (ws,)).fetchall()]
    out = {"id": ws, "name": w["name"], "my_role": m["role"], "my_uid": me, "members": members}
    if m["role"] in ("owner", "admin"):
        out["join_code"] = w["join_code"]
    return out


@router.post("/{ws}/new-code")
def new_join_code(ws: str, request: Request):
    me = _me(request)
    with _c() as con:
        _member(con, ws, me, need="admin")
        c = vc.code("TEAM", 6)
        con.execute("UPDATE sf_team_ws SET join_code=? WHERE id=?", (c, ws))
    return {"join_code": c}


@router.patch("/{ws}/members/{uid}")
def edit_member(ws: str, uid: str, p: MemberPatch, request: Request):
    me = _me(request)
    with _c() as con:
        mine = _member(con, ws, me)
        target = _member(con, ws, uid)
        if p.name is not None:
            if uid != me and mine["role"] == "member":
                raise HTTPException(403, "You can only change your own name.")
            con.execute("UPDATE sf_team_members SET name=? WHERE ws_id=? AND uid=?", (vc.clean(p.name, 60), ws, uid))
        if p.role is not None:
            if mine["role"] != "owner":
                raise HTTPException(403, "Only the owner can change roles.")
            if p.role not in ("admin", "member") or target["role"] == "owner":
                raise HTTPException(400, "Role must be admin or member, and the owner's role can't change.")
            con.execute("UPDATE sf_team_members SET role=? WHERE ws_id=? AND uid=?", (p.role, ws, uid))
    return team(ws, request)


@router.delete("/{ws}/members/{uid}")
def remove_member(ws: str, uid: str, request: Request):
    me = _me(request)
    with _c() as con:
        mine = _member(con, ws, me)
        target = _member(con, ws, uid)
        if target["role"] == "owner":
            raise HTTPException(400, "The owner can't leave or be removed.")
        if uid != me and (mine["role"] == "member" or (mine["role"] == "admin" and target["role"] == "admin")):
            raise HTTPException(403, "You can't remove this person.")
        con.execute("DELETE FROM sf_team_members WHERE ws_id=? AND uid=?", (ws, uid))
        con.execute("UPDATE sf_team_tasks SET assignee_uid='' WHERE ws_id=? AND assignee_uid=? AND status!='done'", (ws, uid))
    return {"ok": True}


# ---------------------------------------------------------------- tasks
class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    notes: str = Field("", max_length=4000)
    assignee_uid: str = ""
    due: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    priority: str = "normal"
    repeat: str = "none"


class TaskPatch(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    notes: Optional[str] = Field(None, max_length=4000)
    assignee_uid: Optional[str] = None
    due: Optional[str] = Field(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    priority: Optional[str] = None
    status: Optional[str] = None
    repeat: Optional[str] = None


def _check_task(con, ws: str, priority, status, repeat, assignee) -> None:
    if priority is not None and priority not in PRIORITIES:
        raise HTTPException(400, "Priority must be high, normal or low.")
    if status is not None and status not in STATUSES:
        raise HTTPException(400, "Status must be todo, doing or done.")
    if repeat is not None and repeat not in REPEATS:
        raise HTTPException(400, "Repeat must be none, daily, weekdays, weekly or monthly.")
    if assignee and not con.execute("SELECT 1 FROM sf_team_members WHERE ws_id=? AND uid=?", (ws, assignee)).fetchone():
        raise HTTPException(400, "That person is not in this team.")


def _notify_assignee(ws_name: str, who: str, me: str, title: str, due: str) -> None:
    if who and who != me:
        vc.notify_owner(who, f"New task in {ws_name}", title + (f" — due {due}" if due else ""),
                        app="sevenforce", link="/sevenforce/team.html")


@router.get("/{ws}/tasks")
def list_tasks(ws: str, request: Request, assignee: str = "", status: str = "", q: str = ""):
    me = _me(request)
    sql, args = "SELECT * FROM sf_team_tasks WHERE ws_id=?", [ws]
    if assignee:
        sql += " AND assignee_uid=?"
        args.append(me if assignee == "me" else ("" if assignee == "none" else assignee))
    if status in STATUSES:
        sql += " AND status=?"
        args.append(status)
    elif status == "open":
        sql += " AND status!='done'"
    if q.strip():
        sql += " AND (LOWER(title) LIKE ? OR LOWER(notes) LIKE ?)"
        args += [f"%{q.strip().lower()}%"] * 2
    with _c() as con:
        _member(con, ws, me)
        names = _names(con, ws)
        rows = con.execute(sql + " ORDER BY CASE WHEN due='' THEN 1 ELSE 0 END, due, "
                           "CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, created_at LIMIT 500", args).fetchall()
        return {"tasks": [_task(r, names) for r in rows]}


@router.post("/{ws}/tasks")
def add_task(ws: str, t: TaskIn, request: Request):
    me = _me(request)
    check_rate_limit(request, bucket="sf_team_task", limit=300, window_s=3600)
    tid, now = secrets.token_hex(6), vc.now()
    with _c() as con:
        _member(con, ws, me)
        _check_task(con, ws, t.priority, None, t.repeat, t.assignee_uid)
        if t.repeat != "none" and not t.due:
            t.due = _today()
        con.execute("INSERT INTO sf_team_tasks(id,ws_id,title,notes,assignee_uid,created_by,due,priority,status,repeat,created_at,updated_at)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (tid, ws, vc.clean(t.title, 200), t.notes.strip()[:4000], t.assignee_uid, me, t.due, t.priority, "todo",
                     t.repeat, now, now))
        names = _names(con, ws)
        r = con.execute("SELECT * FROM sf_team_tasks WHERE id=?", (tid,)).fetchone()
        wsname = con.execute("SELECT name FROM sf_team_ws WHERE id=?", (ws,)).fetchone()["name"]
    _notify_assignee(wsname, t.assignee_uid, me, t.title, t.due)
    return _task(r, names)


@router.patch("/{ws}/tasks/{tid}")
def edit_task(ws: str, tid: str, p: TaskPatch, request: Request):
    me = _me(request)
    nxt = None
    with _c() as con:
        _member(con, ws, me)
        r = con.execute("SELECT * FROM sf_team_tasks WHERE id=? AND ws_id=?", (tid, ws)).fetchone()
        if not r:
            raise HTTPException(404, "No such task.")
        _check_task(con, ws, p.priority, p.status, p.repeat, p.assignee_uid)
        f = p.model_dump(exclude_none=True)
        if "title" in f:
            f["title"] = vc.clean(f["title"], 200)
        now = vc.now()
        if f.get("status") == "done" and r["status"] != "done":
            f["done_at"] = now
            rep = f.get("repeat", r["repeat"])
            if rep != "none":
                nxt = secrets.token_hex(6)
                con.execute("INSERT INTO sf_team_tasks(id,ws_id,title,notes,assignee_uid,created_by,due,priority,status,repeat,created_at,updated_at)"
                            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            (nxt, ws, f.get("title", r["title"]), f.get("notes", r["notes"]),
                             f.get("assignee_uid", r["assignee_uid"]), r["created_by"],
                             _next_due(f.get("due", r["due"]), rep), f.get("priority", r["priority"]), "todo", rep, now, now))
                f["repeat"] = "none"  # the finished copy stays as history
        elif f.get("status") in ("todo", "doing"):
            f["done_at"] = ""
        if f:
            f["updated_at"] = now
            con.execute(f"UPDATE sf_team_tasks SET {', '.join(k + '=?' for k in f)} WHERE id=?", (*f.values(), tid))
        names = _names(con, ws)
        out = _task(con.execute("SELECT * FROM sf_team_tasks WHERE id=?", (tid,)).fetchone(), names)
        if nxt:
            out["next"] = _task(con.execute("SELECT * FROM sf_team_tasks WHERE id=?", (nxt,)).fetchone(), names)
        wsname = con.execute("SELECT name FROM sf_team_ws WHERE id=?", (ws,)).fetchone()["name"]
    if p.assignee_uid and p.assignee_uid != r["assignee_uid"]:
        _notify_assignee(wsname, p.assignee_uid, me, out["title"], out["due"])
    return out


@router.delete("/{ws}/tasks/{tid}")
def delete_task(ws: str, tid: str, request: Request):
    me = _me(request)
    with _c() as con:
        m = _member(con, ws, me)
        r = con.execute("SELECT created_by FROM sf_team_tasks WHERE id=? AND ws_id=?", (tid, ws)).fetchone()
        if not r:
            raise HTTPException(404, "No such task.")
        if r["created_by"] != me and m["role"] == "member":
            raise HTTPException(403, "Only the person who added a task, or an admin, can delete it.")
        con.execute("DELETE FROM sf_team_tasks WHERE id=?", (tid,))
    return {"ok": True}


@router.get("/{ws}/my-day")
def my_day(ws: str, request: Request):
    me = _me(request)
    today = _today()
    week = (dt.date.today() + dt.timedelta(days=7)).isoformat()
    with _c() as con:
        _member(con, ws, me)
        names = _names(con, ws)
        open_rows = [_task(r, names) for r in con.execute(
            "SELECT * FROM sf_team_tasks WHERE ws_id=? AND assignee_uid=? AND status!='done'", (ws, me)).fetchall()]
        # done_at is stored in UTC; count from the start of the local day, not
        # the UTC date (they differ for 5.5 hours after midnight in India).
        day_start = dt.datetime.combine(dt.date.today(), dt.time()).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        done_today = con.execute("SELECT COUNT(*) AS n FROM sf_team_tasks WHERE ws_id=? AND assignee_uid=? AND status='done' AND done_at>=?",
                                 (ws, me, day_start)).fetchone()["n"]
        unassigned = con.execute("SELECT COUNT(*) AS n FROM sf_team_tasks WHERE ws_id=? AND assignee_uid='' AND status!='done'",
                                 (ws,)).fetchone()["n"]
        ci = con.execute("SELECT * FROM sf_team_checkins WHERE ws_id=? AND uid=? AND day=?", (ws, me, today)).fetchone()
        blocked = [{"name": names.get(r["uid"], ""), "blocked": r["blocked"]} for r in con.execute(
            "SELECT uid, blocked FROM sf_team_checkins WHERE ws_id=? AND day=? AND blocked!='' AND uid!=?", (ws, today, me)).fetchall()]
        on_leave = [names.get(r["uid"], "") for r in con.execute(
            "SELECT uid FROM sf_team_leaves WHERE ws_id=? AND status='approved' AND start<=? AND end_day>=?", (ws, today, today)).fetchall()]
    pr = {"high": 0, "normal": 1, "low": 2}
    key = lambda t: (0 if t["status"] == "doing" else 1, pr.get(t["priority"], 1), t["due"] or "9999", t["created_at"])
    overdue = sorted([t for t in open_rows if t["due"] and t["due"] < today], key=key)
    due_today = sorted([t for t in open_rows if t["due"] == today], key=key)
    soon = sorted([t for t in open_rows if t["due"] and today < t["due"] <= week], key=lambda t: (t["due"], pr.get(t["priority"], 1)))
    no_date = sorted([t for t in open_rows if not t["due"]], key=key)
    return {"date": today, "overdue": overdue, "today": due_today, "next_7_days": soon, "no_date": no_date,
            "done_today": done_today, "unassigned_open": unassigned, "checked_in": bool(ci),
            "checkin": dict(ci) if ci else None, "team_blocked": blocked, "on_leave_today": on_leave}


# ---------------------------------------------------------------- stand-up
class CheckIn(BaseModel):
    done: str = Field("", max_length=2000)
    doing: str = Field("", max_length=2000)
    blocked: str = Field("", max_length=1000)


@router.post("/{ws}/checkin")
def checkin(ws: str, c: CheckIn, request: Request):
    me = _me(request)
    if not (c.done.strip() or c.doing.strip() or c.blocked.strip()):
        raise HTTPException(400, "Write at least one line.")
    today = _today()
    with _c() as con:
        _member(con, ws, me)
        con.execute("DELETE FROM sf_team_checkins WHERE ws_id=? AND uid=? AND day=?", (ws, me, today))
        con.execute("INSERT INTO sf_team_checkins(ws_id,uid,day,done,doing,blocked,updated_at) VALUES(?,?,?,?,?,?,?)",
                    (ws, me, today, c.done.strip(), c.doing.strip(), c.blocked.strip(), vc.now()))
    return {"ok": True, "day": today}


@router.get("/{ws}/checkins")
def checkins(ws: str, request: Request, day: str = ""):
    me = _me(request)
    day = day if len(day) == 10 else _today()
    with _c() as con:
        _member(con, ws, me)
        names = _names(con, ws)
        rows = {r["uid"]: dict(r) for r in con.execute("SELECT * FROM sf_team_checkins WHERE ws_id=? AND day=?", (ws, day)).fetchall()}
    board = [{**(rows.get(u) or {}), "uid": u, "name": n, "checked_in": u in rows} for u, n in sorted(names.items(), key=lambda x: x[1].lower())]
    return {"day": day, "board": board, "checked_in": len(rows), "members": len(names)}


# ---------------------------------------------------------------- leave
class LeaveIn(BaseModel):
    start: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    kind: str = Field("leave", pattern=r"^(leave|sick|half_day|work_from_home)$")
    reason: str = Field("", max_length=500)


class LeavePatch(BaseModel):
    status: str


@router.post("/{ws}/leaves")
def ask_leave(ws: str, l: LeaveIn, request: Request):
    me = _me(request)
    if l.end < l.start:
        raise HTTPException(400, "The last day can't be before the first day.")
    lid, now = secrets.token_hex(6), vc.now()
    with _c() as con:
        m = _member(con, ws, me)
        con.execute("INSERT INTO sf_team_leaves(id,ws_id,uid,start,end_day,kind,reason,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (lid, ws, me, l.start, l.end, l.kind, vc.clean(l.reason, 500), "pending", now, now))
        admins = [r["uid"] for r in con.execute(
            "SELECT uid FROM sf_team_members WHERE ws_id=? AND role IN ('owner','admin') AND uid!=?", (ws, me)).fetchall()]
    for a in admins:
        vc.notify_owner(a, "Leave request", f"{m['name']}: {l.kind.replace('_', ' ')} {l.start} to {l.end}",
                        app="sevenforce", link="/sevenforce/team.html#leave")
    return {"id": lid, "status": "pending"}


@router.get("/{ws}/leaves")
def list_leaves(ws: str, request: Request, scope: str = "upcoming"):
    me = _me(request)
    with _c() as con:
        _member(con, ws, me)
        names = _names(con, ws)
        sql, args = "SELECT * FROM sf_team_leaves WHERE ws_id=?", [ws]
        if scope == "upcoming":
            sql += " AND end_day>=? AND status IN ('pending','approved')"
            args.append(_today())
        rows = con.execute(sql + " ORDER BY start DESC LIMIT 300", args).fetchall()
    return {"leaves": [{**dict(r), "name": names.get(r["uid"], "(left team)"), "decided_by_name": names.get(r["decided_by"], "")} for r in rows]}


@router.patch("/{ws}/leaves/{lid}")
def decide_leave(ws: str, lid: str, p: LeavePatch, request: Request):
    me = _me(request)
    if p.status not in LEAVE_STATUSES[1:]:
        raise HTTPException(400, "Status must be approved, rejected or cancelled.")
    with _c() as con:
        m = _member(con, ws, me)
        r = con.execute("SELECT * FROM sf_team_leaves WHERE id=? AND ws_id=?", (lid, ws)).fetchone()
        if not r:
            raise HTTPException(404, "No such leave request.")
        if p.status == "cancelled":
            if r["uid"] != me:
                raise HTTPException(403, "Only the person who asked can cancel.")
        else:
            if m["role"] == "member":
                raise HTTPException(403, "Only an owner or admin can approve or reject leave.")
            if r["uid"] == me and m["role"] != "owner":
                raise HTTPException(403, "Another admin has to decide your own leave.")
        con.execute("UPDATE sf_team_leaves SET status=?, decided_by=?, updated_at=? WHERE id=?",
                    (p.status, me if p.status != "cancelled" else "", vc.now(), lid))
    if p.status in ("approved", "rejected") and r["uid"] != me:
        vc.notify_owner(r["uid"], f"Leave {p.status}", f"{r['start']} to {r['end_day']}", app="sevenforce",
                        link="/sevenforce/team.html#leave")
    return {"ok": True, "status": p.status}
