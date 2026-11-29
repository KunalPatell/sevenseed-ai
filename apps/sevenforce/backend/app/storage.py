# -*- coding: utf-8 -*-
"""The one place Sevenforce opens its database.

Postgres (schema app_sevenforce) when the hub provides DATABASE_URL, so
workspaces, contacts and messages survive redeploys; the local SQLite file
otherwise (local development, tests, standalone runs without apps/shared).
"""
from __future__ import annotations

import sqlite3

from . import config

try:
    from sevenseed_common import store as _store
except Exception:  # standalone run without apps/shared on the path
    _store = None

SLUG = "sevenforce"


def connect(db_path: str | None = None, timeout: float = 15):
    path = db_path or config.DB_PATH
    if _store is not None:
        return _store.connect(SLUG, path, timeout=timeout)
    con = sqlite3.connect(path, timeout=timeout)
    con.row_factory = sqlite3.Row
    return con


def backend() -> str:
    return _store.backend() if _store is not None else "sqlite"
