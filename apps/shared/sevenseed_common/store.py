# -*- coding: utf-8 -*-
"""Durable storage for venture backends.

Every venture was written against ``sqlite3`` with a local ``db.sqlite3`` file.
On Render that file is wiped on every redeploy and restart, so users lose their
work. This module gives each venture a connection object that behaves like a
``sqlite3.Connection`` (``execute``/``executemany``/``executescript``,
``with con:`` commits, rows readable as ``row["col"]``, ``row[0]`` and
``dict(row)``, ``cursor.lastrowid``) but is backed by Postgres when
``DATABASE_URL`` is set.

Each venture gets its own Postgres schema (``app_<slug>``), so two ventures
that both have a ``users`` table never collide, and nothing touches the hub's
tables in ``public``.

Without ``DATABASE_URL`` (local development, tests) a plain sqlite3 connection
is returned, so nothing changes for code that runs offline.

The SQL translation covers the SQLite dialect the ventures actually use:
``?`` placeholders, ``INTEGER PRIMARY KEY [AUTOINCREMENT]``,
``INSERT OR IGNORE``, ``INSERT OR REPLACE``, ``datetime('now')``,
``lastrowid``, ``PRAGMA table_info(t)`` and listing tables from
``sqlite_master``. Any other SQLite-only statement raises ``UnsupportedSQL``
instead of silently doing the wrong thing.
"""
from __future__ import annotations

import logging
import os
import re
import sqlite3
import threading
from typing import Any, Iterable, Optional, Sequence

log = logging.getLogger("sevenseed.store")

_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")


class UnsupportedSQL(RuntimeError):
    """A SQLite-only statement that has no safe Postgres translation."""


# ── configuration ──────────────────────────────────────────────────────────
def database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql+"):
        # SQLAlchemy style (postgresql+psycopg2://) -> plain libpq URL
        url = "postgresql://" + url.split("://", 1)[1]
    return url if url.startswith("postgresql://") else ""


def _schema_prefix() -> str:
    return os.environ.get("SEVENSEED_SCHEMA_PREFIX", "app").strip() or "app"


def backend() -> str:
    """'postgres' when a database URL is configured, else 'sqlite'.

    Under pytest the real schemas (prefix "app") are never used, even if a
    .env file put the production DATABASE_URL into the environment: the hub's
    main.py calls load_dotenv(), and one test importing it once sent another
    venture's test rows into production. Tests reach Postgres only with a
    throwaway SEVENSEED_SCHEMA_PREFIX.
    """
    if not database_url():
        return "sqlite"
    if "PYTEST_CURRENT_TEST" in os.environ and _schema_prefix() == "app":
        return "sqlite"
    return "postgres"


# ── rows ───────────────────────────────────────────────────────────────────
class Row(tuple):
    """A tuple that can also be read by column name, like sqlite3.Row."""

    _index: dict

    def __new__(cls, values: Sequence[Any], index: dict):
        obj = super().__new__(cls, values)
        obj._index = index
        return obj

    def __getitem__(self, key):  # type: ignore[override]
        if isinstance(key, str):
            try:
                return tuple.__getitem__(self, self._index[key])
            except KeyError:
                lower = {k.lower(): v for k, v in self._index.items()}
                if key.lower() in lower:
                    return tuple.__getitem__(self, lower[key.lower()])
                raise IndexError(f"No item with that key: {key}") from None
        return tuple.__getitem__(self, key)

    def keys(self):
        return list(self._index.keys())

    def get(self, key, default=None):
        try:
            return self[key]
        except (IndexError, KeyError):
            return default


# ── SQL translation ────────────────────────────────────────────────────────
def _split_outside_quotes(sql: str, sep: str) -> list[str]:
    parts, buf, quote = [], [], None
    for ch in sql:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            buf.append(ch)
        elif ch == sep:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def _placeholders(sql: str) -> str:
    """'?' -> '%s', ':name' -> '%(name)s', '%' -> '%%' (placeholders only outside quotes)."""
    out, quote, i, n = [], None, 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch == "%":
            out.append("%%")
        elif quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            out.append(ch)
        elif ch == "?":
            out.append("%s")
        elif ch == ":" and i + 1 < n and (sql[i + 1].isalpha() or sql[i + 1] == "_") and (i == 0 or sql[i - 1] != ":"):
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            out.append(f"%({sql[i + 1:j]})s")
            i = j
            continue
        else:
            out.append(ch)
        i += 1
    return "".join(out)


_RE_AUTOINC = re.compile(r"\bINTEGER\s+PRIMARY\s+KEY(\s+AUTOINCREMENT)?\b", re.I)
_RE_OR_IGNORE = re.compile(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", re.I)
_RE_OR_REPLACE = re.compile(r"^\s*(?:INSERT\s+OR\s+REPLACE|REPLACE)\s+INTO\s+(\w+)\s*\(([^)]*)\)", re.I)
_RE_INSERT = re.compile(r"^\s*INSERT\s+INTO\s+(\w+)", re.I)
_RE_NOW = re.compile(r"datetime\(\s*'now'\s*\)", re.I)
_RE_PRAGMA_INFO = re.compile(r"^\s*PRAGMA\s+table_info\(\s*['\"`]?(\w+)['\"`]?\s*\)\s*;?\s*$", re.I)
_RE_MASTER_TABLES = re.compile(r"^\s*SELECT\s+name\s+FROM\s+sqlite_master\s+WHERE\s+type\s*=\s*'table'", re.I)
_RE_SQLITE_ONLY = re.compile(r"\bPRAGMA\b|\bsqlite_master\b|\bsqlite_sequence\b", re.I)


class _Translator:
    """Per-schema SQL translation with a small cache of table metadata."""

    def __init__(self, schema: str):
        self.schema = schema
        self._pk: dict[str, list[str]] = {}
        self._serial_id: dict[str, bool] = {}

    def table_pk(self, raw_cur, table: str) -> list[str]:
        t = table.lower()
        if t not in self._pk:
            raw_cur.execute(
                """SELECT a.attname FROM pg_index i
                   JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
                   WHERE i.indrelid = (quote_ident(%s) || '.' || quote_ident(%s))::regclass
                     AND i.indisprimary""",
                (self.schema, t),
            )
            self._pk[t] = [r[0] for r in raw_cur.fetchall()]
        return self._pk[t]

    def has_serial_id(self, raw_cur, table: str) -> bool:
        t = table.lower()
        if t not in self._serial_id:
            raw_cur.execute(
                """SELECT column_default FROM information_schema.columns
                   WHERE table_schema=%s AND table_name=%s AND column_name='id'""",
                (self.schema, t),
            )
            row = raw_cur.fetchone()
            self._serial_id[t] = bool(row and row[0] and "nextval" in str(row[0]))
        return self._serial_id[t]

    def forget(self) -> None:
        self._pk.clear()
        self._serial_id.clear()

    def _introspection(self, sql: str) -> Optional[str]:
        """The two SQLite introspection forms ventures use, answered from this schema."""
        sch = self.schema.replace("'", "")
        m = _RE_PRAGMA_INFO.match(sql)
        if m:
            table = m.group(1).replace("'", "").lower()
            # Same columns as SQLite: cid, name, type, notnull, dflt_value, pk
            return (
                "SELECT c.ordinal_position - 1 AS cid, c.column_name AS name, upper(c.data_type) AS type, "
                "CASE WHEN c.is_nullable = 'NO' THEN 1 ELSE 0 END AS notnull, c.column_default AS dflt_value, "
                "CASE WHEN EXISTS (SELECT 1 FROM information_schema.key_column_usage k "
                "JOIN information_schema.table_constraints t ON t.constraint_name = k.constraint_name "
                "AND t.table_schema = k.table_schema WHERE t.constraint_type = 'PRIMARY KEY' "
                "AND k.table_schema = c.table_schema AND k.table_name = c.table_name "
                "AND k.column_name = c.column_name) THEN 1 ELSE 0 END AS pk "
                f"FROM information_schema.columns c WHERE c.table_schema = '{sch}' "
                f"AND c.table_name = '{table}' ORDER BY c.ordinal_position"
            )
        if _RE_MASTER_TABLES.search(sql):
            return (
                "SELECT table_name AS name FROM information_schema.tables "
                f"WHERE table_schema = '{sch}' AND table_type = 'BASE TABLE' ORDER BY table_name"
            )
        return None

    def translate(self, raw_cur, sql: str) -> tuple[str, bool]:
        """Return (postgres_sql, returns_id)."""
        intro = self._introspection(sql)
        if intro is not None:
            return intro, False
        if _RE_SQLITE_ONLY.search(sql):
            raise UnsupportedSQL(f"SQLite-only statement: {sql.strip()[:80]}")
        s = _RE_AUTOINC.sub("BIGSERIAL PRIMARY KEY", sql)
        s = _RE_NOW.sub("to_char(now() AT TIME ZONE 'utc', 'YYYY-MM-DD HH24:MI:SS')", s)
        s = re.sub(r"\bADD\s+COLUMN\s+(?!IF\s+NOT\s+EXISTS)", "ADD COLUMN IF NOT EXISTS ", s, flags=re.I)
        # SQLite's REAL is an 8-byte double; Postgres REAL is a 4-byte float that
        # silently rounds unix timestamps by minutes. Use DOUBLE PRECISION.
        if re.match(r"^\s*(CREATE|ALTER)\b", s, re.I):
            s = re.sub(r"\bREAL\b", "DOUBLE PRECISION", s, flags=re.I)
        # Unix time "now" and SQLite's rowid helper, both common in venture code.
        s = re.sub(r"strftime\(\s*'%s'\s*,\s*'now'\s*\)", "CAST(extract(epoch from now()) AS DOUBLE PRECISION)", s, flags=re.I)
        s = re.sub(r"\blast_insert_rowid\(\s*\)", "lastval()", s, flags=re.I)
        s = s.rstrip().rstrip(";")
        returns_id = False

        m = _RE_OR_REPLACE.match(s)
        if m:
            table, cols = m.group(1), [c.strip() for c in m.group(2).split(",") if c.strip()]
            pk = self.table_pk(raw_cur, table)
            s = re.sub(r"^\s*(?:INSERT\s+OR\s+REPLACE|REPLACE)\s+INTO", "INSERT INTO", s, flags=re.I)
            if pk:
                upd = [c for c in cols if c.lower() not in {p.lower() for p in pk}]
                action = ("DO UPDATE SET " + ", ".join(f"{c}=EXCLUDED.{c}" for c in upd)) if upd else "DO NOTHING"
                s += f" ON CONFLICT ({', '.join(pk)}) {action}"
        elif _RE_OR_IGNORE.match(s):
            s = re.sub(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", s, flags=re.I) + " ON CONFLICT DO NOTHING"

        mi = _RE_INSERT.match(s)
        if mi and "RETURNING" not in s.upper() and self.has_serial_id(raw_cur, mi.group(1)):
            s += " RETURNING id"
            returns_id = True
        if re.match(r"^\s*CREATE\s+TABLE", s, re.I):
            self.forget()
        return _placeholders(s), returns_id


def _as_sqlite_error(exc: Exception) -> Exception:
    """Re-raise psycopg2 errors as the sqlite3 classes venture code already catches."""
    try:
        import psycopg2
    except Exception:  # pragma: no cover
        return exc
    if isinstance(exc, psycopg2.IntegrityError):
        return sqlite3.IntegrityError(str(exc).strip())
    if isinstance(exc, psycopg2.ProgrammingError):
        return sqlite3.OperationalError(str(exc).strip())
    if isinstance(exc, psycopg2.OperationalError):
        return sqlite3.OperationalError(str(exc).strip())
    if isinstance(exc, psycopg2.DataError):
        return sqlite3.DataError(str(exc).strip())
    if isinstance(exc, psycopg2.Error):
        return sqlite3.DatabaseError(str(exc).strip())
    return exc


def _adapt(params: Optional[Iterable[Any]]) -> tuple:
    if params is None:
        return ()
    if isinstance(params, dict):
        return {k: int(v) if isinstance(v, bool) else v for k, v in params.items()}  # type: ignore[return-value]
    # SQLite stores booleans as integers; Postgres INTEGER columns reject booleans.
    return tuple(int(p) if isinstance(p, bool) else p for p in params)


# ── Postgres connection that looks like sqlite3 ────────────────────────────
class PgCursor:
    def __init__(self, conn: "PgConnection"):
        self._conn = conn
        self._rows: list = []
        self._pos = 0
        self.lastrowid: Optional[int] = None
        self.rowcount = -1
        self.description = None

    def execute(self, sql: str, params: Optional[Iterable[Any]] = None) -> "PgCursor":
        raw = self._conn._raw_cursor()
        pg_sql, returns_id = self._conn._tr.translate(raw, sql)
        # In SQLite a failed statement fails alone; venture code relies on that
        # (try: INSERT ... except IntegrityError, try: ALTER TABLE ...). In
        # Postgres it would poison the whole transaction and silently discard
        # every earlier write at commit. A savepoint sent in the same round trip
        # keeps SQLite's behaviour at no extra latency.
        try:
            raw.execute("SAVEPOINT ss_stmt; " + pg_sql, _adapt(params))
        except Exception as exc:
            try:
                raw.execute("ROLLBACK TO SAVEPOINT ss_stmt")
            except Exception:
                pass
            raise _as_sqlite_error(exc) from exc
        self.rowcount = raw.rowcount
        self.description = raw.description
        self._rows, self._pos, self.lastrowid = [], 0, None
        if raw.description is not None:
            index = {d[0]: i for i, d in enumerate(raw.description)}
            fetched = raw.fetchall()
            if returns_id:
                self.lastrowid = fetched[0][0] if fetched else None
                self.description = None
            else:
                self._rows = [Row(r, index) for r in fetched]
        return self

    def executemany(self, sql: str, seq: Iterable[Iterable[Any]]) -> "PgCursor":
        total = 0
        for params in seq:
            self.execute(sql, params)
            total += max(self.rowcount, 0)
        self.rowcount = total
        return self

    def fetchone(self):
        if self._pos >= len(self._rows):
            return None
        r = self._rows[self._pos]
        self._pos += 1
        return r

    def fetchall(self):
        rest = self._rows[self._pos:]
        self._pos = len(self._rows)
        return rest

    def fetchmany(self, size: int = 1):
        chunk = self._rows[self._pos:self._pos + size]
        self._pos += len(chunk)
        return chunk

    def __iter__(self):
        while True:
            r = self.fetchone()
            if r is None:
                return
            yield r

    def close(self) -> None:
        self._rows = []


class PgConnection:
    """sqlite3.Connection look-alike over a pooled psycopg2 connection."""

    def __init__(self, pool: "_Pool"):
        self._pool = pool
        self._tr = pool.translator
        self._pg = None
        self._tx_open = False
        self.row_factory = None  # accepted and ignored: rows are always Row

    # pooled connection handling
    def _ensure(self):
        if self._pg is None:
            self._pg = self._pool.get()
            self._tx_open = False
        return self._pg

    def _raw_cursor(self):
        pg = self._ensure()
        cur = pg.cursor()
        if not self._tx_open:
            # The Supabase pooler runs in transaction mode, where a session-level
            # SET can be lost between transactions; SET LOCAL lasts exactly one.
            cur.execute(f'SET LOCAL search_path TO "{self._pool.schema}", public')
            self._tx_open = True
        return cur

    def cursor(self) -> PgCursor:
        return PgCursor(self)

    def execute(self, sql: str, params: Optional[Iterable[Any]] = None) -> PgCursor:
        return PgCursor(self).execute(sql, params)

    def executemany(self, sql: str, seq: Iterable[Iterable[Any]]) -> PgCursor:
        return PgCursor(self).executemany(sql, seq)

    def executescript(self, script: str) -> PgCursor:
        cur = PgCursor(self)
        for stmt in _split_outside_quotes(script, ";"):
            if stmt.strip():
                cur.execute(stmt)
        return cur

    def commit(self) -> None:
        if self._pg is not None:
            self._pg.commit()
            self._tx_open = False

    def rollback(self) -> None:
        if self._pg is not None:
            self._pg.rollback()
            self._tx_open = False

    def close(self) -> None:
        if self._pg is not None:
            try:
                self._pg.rollback()
            finally:
                self._pool.put(self._pg)
                self._pg, self._tx_open = None, False

    def __enter__(self) -> "PgConnection":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        # Same as sqlite3: commit on success, roll back on error. Unlike sqlite3
        # the pooled connection is handed back too; using this object again
        # simply checks out a new one.
        try:
            if exc_type is None:
                self.commit()
            else:
                self.rollback()
        finally:
            self.close()
        return False

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class _Pool:
    def __init__(self, url: str, schema: str, maxconn: int = 5):
        from psycopg2.pool import ThreadedConnectionPool

        self.schema = schema
        self.translator = _Translator(schema)
        self._pool = ThreadedConnectionPool(1, maxconn, url, connect_timeout=15)
        conn = self._pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
            conn.commit()
        finally:
            self._pool.putconn(conn)

    def get(self):
        conn = self._pool.getconn()
        if conn.closed:
            self._pool.putconn(conn, close=True)
            conn = self._pool.getconn()
        return conn

    def put(self, conn) -> None:
        self._pool.putconn(conn, close=bool(conn.closed))


_pools: dict[str, _Pool] = {}
_pools_lock = threading.Lock()


def _pool_for(slug: str) -> _Pool:
    # SEVENSEED_SCHEMA_PREFIX lets tests use throwaway schemas (e.g. "test").
    prefix = _schema_prefix()
    if not _SLUG_RE.match(prefix):
        raise ValueError("invalid SEVENSEED_SCHEMA_PREFIX")
    schema = f"{prefix}_{slug}"
    with _pools_lock:
        if schema not in _pools:
            _pools[schema] = _Pool(database_url(), schema)
            log.info("store: venture '%s' uses Postgres schema %s", slug, schema)
        return _pools[schema]


def connect(app_slug: str, sqlite_path: str, timeout: float = 15):
    """Open a connection for one venture.

    app_slug    short lowercase id ('sevenforce', 'avpu', ...); names the schema.
    sqlite_path the venture's existing SQLite file, used when no DATABASE_URL.
    """
    if not _SLUG_RE.match(app_slug):
        raise ValueError(f"invalid app slug {app_slug!r}")
    if backend() == "postgres":
        return PgConnection(_pool_for(app_slug))
    con = sqlite3.connect(sqlite_path, timeout=timeout)
    con.row_factory = sqlite3.Row
    return con


def describe(app_slug: str) -> dict:
    """Small status dict for health endpoints. Never includes credentials."""
    if backend() != "postgres":
        return {"backend": "sqlite", "durable": False,
                "note": "Data is stored in a local file and is lost when the server is redeployed."}
    try:
        with connect(app_slug, "") as con:
            con.execute("SELECT 1").fetchone()
        return {"backend": "postgres", "durable": True, "ok": True}
    except Exception as exc:  # pragma: no cover - network
        return {"backend": "postgres", "durable": True, "ok": False, "error": type(exc).__name__}
