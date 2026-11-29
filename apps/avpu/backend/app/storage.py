# -*- coding: utf-8 -*-
"""The one place AVPU opens its main database.

Postgres (schema app_avpu) when the hub provides DATABASE_URL, so accounts,
grades, attendance and study history survive redeploys; the local SQLite file
otherwise. (Face-login data stays in its own local file on purpose.)
"""
from __future__ import annotations

import sqlite3

from . import config


def connect(path: str | None = None):
    try:
        from sevenseed_common import store
        return store.connect("avpu", path or config.DB_PATH)
    except ImportError:
        con = sqlite3.connect(path or config.DB_PATH)
        con.row_factory = sqlite3.Row
        return con


def account_user(request) -> dict | None:
    """The AVPU user for a signed-in Sevenseed account (created on first visit)."""
    try:
        from sevenseed_common import identity
        ss = identity.current_user(request)
    except Exception:
        ss = None
    if not ss or not ss.get("email"):
        return None
    import datetime
    import secrets
    from .auth import _hash_pw
    email = ss["email"].strip().lower()
    with connect() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not row:
            h, salt = _hash_pw(secrets.token_urlsafe(24))
            c.execute("INSERT INTO users (created_at, name, email, pw_hash, pw_salt) VALUES (?,?,?,?,?)",
                      (datetime.datetime.utcnow().isoformat(), ss.get("name") or "Student", email, h, salt))
            row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not row:
        return None
    return {"id": row["id"], "name": row["name"], "email": row["email"],
            "program": row["program"] if "program" in row.keys() else ""}
