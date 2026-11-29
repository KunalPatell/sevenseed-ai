# -*- coding: utf-8 -*-
"""Account sync for browser-saved progress (see static/sync.js).

Many Sevenseed tools keep their state in localStorage (flashcards, streaks,
study plans). For a signed-in user, sync.js mirrors chosen keys here so the
same progress appears on every device. Each key keeps the time it was last
changed and the newest change wins.
"""
from __future__ import annotations

import re
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from sevenseed_common import jobs

router = APIRouter(prefix="/api/platform/sync", tags=["platform"])
_NS = re.compile(r"^[a-z][a-z0-9_-]{0,30}$")
_KEY = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
MAX_KEYS = 200
MAX_VALUE = 256 * 1024
_ready = False


def _init() -> None:
    global _ready
    if _ready:
        return
    with jobs._c() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS user_sync(
            owner_uid TEXT NOT NULL, ns TEXT NOT NULL, k TEXT NOT NULL, v TEXT,
            t REAL NOT NULL, PRIMARY KEY(owner_uid, ns, k))""")
    _ready = True


def _me():
    from auth.auth_router import get_current_user_and_workspace
    return get_current_user_and_workspace


class Item(BaseModel):
    v: Optional[str] = None     # None = deleted
    t: float


class PutReq(BaseModel):
    items: dict[str, Item]


@router.get("/{ns}")
def get_ns(ns: str, uw=Depends(_me())):
    user, _ = uw
    if not _NS.match(ns):
        raise HTTPException(400, "Bad namespace")
    _init()
    with jobs._c() as con:
        rows = con.execute("SELECT k, v, t FROM user_sync WHERE owner_uid=? AND ns=?", (user.id, ns)).fetchall()
    return {"items": {r["k"]: {"v": r["v"], "t": r["t"]} for r in rows}, "server_time": time.time() * 1000}


@router.put("/{ns}")
def put_ns(ns: str, req: PutReq, uw=Depends(_me())):
    user, _ = uw
    if not _NS.match(ns):
        raise HTTPException(400, "Bad namespace")
    if len(req.items) > MAX_KEYS:
        raise HTTPException(400, "Too many keys")
    _init()
    saved = 0
    with jobs._c() as con:
        existing = {r["k"]: r["t"] for r in con.execute(
            "SELECT k, t FROM user_sync WHERE owner_uid=? AND ns=?", (user.id, ns)).fetchall()}
        if len(set(existing) | set(req.items)) > MAX_KEYS:
            raise HTTPException(400, "Too many keys for this tool")
        for k, it in req.items.items():
            if not _KEY.match(k) or (it.v is not None and len(it.v) > MAX_VALUE):
                raise HTTPException(400, f"Key {k[:40]!r} is invalid or too large")
            if k in existing and existing[k] >= it.t:
                continue  # the server already has a newer change
            con.execute("INSERT OR REPLACE INTO user_sync(owner_uid, ns, k, v, t) VALUES(?,?,?,?,?)",
                        (user.id, ns, k, it.v, it.t))
            saved += 1
    return {"saved": saved}
