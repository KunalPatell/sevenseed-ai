# -*- coding: utf-8 -*-
"""Shared foundation: durable store (apps/shared/sevenseed_common/store.py),
signed identity (identity.py) and account-owned WhatsApp workspaces.

Offline by default. Set SEVENSEED_TEST_DATABASE_URL to a throwaway Postgres
database to also run the store against real Postgres (schema sstest_*).
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHARED = os.path.join(ROOT, "apps", "shared")
SF_BACKEND = os.path.join(ROOT, "apps", "sevenforce", "backend")
if SHARED not in sys.path:
    sys.path.insert(0, SHARED)

from sevenseed_common import identity, store  # noqa: E402


# ── store: SQL translation ────────────────────────────────────────────────
class FakeCursor:
    """Answers the two metadata lookups _Translator makes."""

    def __init__(self, pk=("ws", "k"), serial=True):
        self.pk, self.serial, self._last = list(pk), serial, None

    def execute(self, sql, params=()):
        self._last = sql

    def fetchall(self):
        return [(c,) for c in self.pk]

    def fetchone(self):
        return ("nextval('t_id_seq'::regclass)",) if self.serial else None


def tr(sql, **kw):
    return store._Translator("app_x").translate(FakeCursor(**kw), sql)


def test_placeholders_and_percent_escaping():
    assert store._placeholders("SELECT * FROM t WHERE a=? AND b LIKE '%?%'") == \
        "SELECT * FROM t WHERE a=%s AND b LIKE '%%?%%'"


def test_named_parameters():
    assert store._placeholders("SELECT * FROM t WHERE a=:name AND b::text=:b2") == \
        "SELECT * FROM t WHERE a=%(name)s AND b::text=%(b2)s"


def test_autoincrement_and_add_column():
    sql, _ = tr("CREATE TABLE t(id INTEGER PRIMARY KEY AUTOINCREMENT, x TEXT)")
    assert "BIGSERIAL PRIMARY KEY" in sql and "AUTOINCREMENT" not in sql
    sql, _ = tr("ALTER TABLE t ADD COLUMN y TEXT DEFAULT ''")
    assert "ADD COLUMN IF NOT EXISTS y" in sql


def test_insert_or_ignore_and_replace():
    sql, _ = tr("INSERT OR IGNORE INTO kv(ws,k) VALUES(?,?)", serial=False)
    assert sql.startswith("INSERT INTO kv") and sql.endswith("ON CONFLICT DO NOTHING")
    sql, _ = tr("INSERT OR REPLACE INTO kv(ws,k,v) VALUES(?,?,?)", serial=False)
    assert "ON CONFLICT (ws, k) DO UPDATE SET v=EXCLUDED.v" in sql


def test_insert_returns_id_for_serial_tables():
    sql, returns_id = tr("INSERT INTO t(x) VALUES(?)")
    assert returns_id and sql.endswith("RETURNING id")
    _, returns_id = tr("INSERT INTO kv(ws,k) VALUES(?,?)", serial=False)
    assert not returns_id


def test_introspection_is_answered_from_the_schema():
    sql, _ = tr("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    assert "information_schema.tables" in sql and "'app_x'" in sql
    sql, _ = tr("PRAGMA table_info(users)")
    assert "information_schema.columns" in sql and "'users'" in sql


def test_other_sqlite_only_sql_is_refused():
    with pytest.raises(store.UnsupportedSQL):
        tr("PRAGMA journal_mode=WAL")


def test_row_reads_like_sqlite_row():
    r = store.Row((1, "a"), {"id": 0, "Name": 1})
    assert r[0] == 1 and r["id"] == 1 and r["name"] == "a" and dict(r) == {"id": 1, "Name": "a"}


def test_without_database_url_it_is_plain_sqlite(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert store.backend() == "sqlite"
    con = store.connect("unit", str(tmp_path / "x.sqlite3"))
    assert isinstance(con, sqlite3.Connection)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///elsewhere.db")
    assert store.backend() == "sqlite"  # only postgres URLs switch backends


def test_slug_is_validated():
    with pytest.raises(ValueError):
        store.connect("Bad Slug;", "x")


@pytest.mark.skipif(not os.environ.get("SEVENSEED_TEST_DATABASE_URL"), reason="no test Postgres configured")
def test_postgres_round_trip(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["SEVENSEED_TEST_DATABASE_URL"])
    monkeypatch.setenv("SEVENSEED_SCHEMA_PREFIX", "sstest")
    try:
        with store.connect("unit", "") as c:
            c.executescript("DROP TABLE IF EXISTS t; CREATE TABLE t(id INTEGER PRIMARY KEY AUTOINCREMENT, v TEXT);")
        with store.connect("unit", "") as c:
            assert c.execute("INSERT INTO t(v) VALUES(?)", ("a",)).lastrowid == 1
            with pytest.raises(sqlite3.IntegrityError):
                c.execute("INSERT INTO t(id,v) VALUES(1,'dup')")
            c.execute("INSERT INTO t(v) VALUES(?)", (True,))  # earlier write must survive the failure
        with store.connect("unit", "") as c:
            assert [r["v"] for r in c.execute("SELECT v FROM t ORDER BY id")] == ["a", "1"]
            assert [r[1] for r in c.execute("PRAGMA table_info(t)")] == ["id", "v"]
    finally:
        import psycopg2
        p = psycopg2.connect(store.database_url())
        p.cursor().execute("DROP SCHEMA IF EXISTS sstest_unit CASCADE")
        p.commit()
        p.close()


# ── identity ──────────────────────────────────────────────────────────────
@pytest.fixture
def secret(monkeypatch):
    monkeypatch.setenv("SEVENSEED_INTERNAL_SECRET", "unit-test-secret")


def test_identity_round_trip(secret):
    v = identity.sign({"uid": "u1", "email": "a@b.co", "name": "A", "ws": "w1"})
    assert identity.verify(v)["uid"] == "u1"


def test_identity_rejects_tampering_and_other_secrets(secret, monkeypatch):
    v = identity.sign({"uid": "u1"})
    payload, mac = v.rsplit(".", 1)
    forged = identity._b64(b'{"uid":"admin","exp":9999999999}')
    assert identity.verify(f"{forged}.{mac}") is None
    monkeypatch.setenv("SEVENSEED_INTERNAL_SECRET", "different")
    assert identity.verify(v) is None


def test_identity_expires(secret, monkeypatch):
    v = identity.sign({"uid": "u1"})
    monkeypatch.setattr(time, "time", lambda: 10 ** 11)
    assert identity.verify(v) is None


def test_no_secret_means_nobody_is_signed_in(monkeypatch):
    monkeypatch.delenv("SEVENSEED_INTERNAL_SECRET", raising=False)
    assert identity.verify("x.y") is None


# ── account-owned WhatsApp workspaces ─────────────────────────────────────
@pytest.fixture
def wa_client(tmp_path, monkeypatch, secret):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "wa.sqlite3"))
    spec = importlib.util.spec_from_file_location("wa_under_test", os.path.join(SF_BACKEND, "whatsapp.py"))
    wa = importlib.util.module_from_spec(spec)
    sys.modules["wa_under_test"] = wa
    spec.loader.exec_module(wa)
    wa.DB_PATH = str(tmp_path / "wa.sqlite3")
    wa._c = lambda: _sqlite(wa.DB_PATH)  # this test is about ownership, not the store
    wa._init()
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app = FastAPI()
    app.include_router(wa.router)
    yield TestClient(app)
    sys.modules.pop("wa_under_test", None)


def _sqlite(path):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    return c


def _as(uid):
    return {identity.HEADER: identity.sign({"uid": uid, "email": f"{uid}@example.com"})}


def test_workspace_created_while_signed_in_belongs_to_the_account(wa_client):
    assert wa_client.get("/api/whatsapp/workspaces/mine").json() == {"signed_in": False, "workspaces": []}
    r = wa_client.post("/api/whatsapp/workspaces", json={"name": "Shop"}, headers=_as("alice")).json()
    assert r["workspace"]["on_account"] is True
    mine = wa_client.get("/api/whatsapp/workspaces/mine", headers=_as("alice")).json()["workspaces"]
    assert [w["name"] for w in mine] == ["Shop"]
    # Opens on another device with no key, by account alone.
    assert wa_client.get("/api/whatsapp/workspace", headers=_as("alice")).json()["name"] == "Shop"


def test_other_accounts_and_visitors_cannot_open_it(wa_client):
    r = wa_client.post("/api/whatsapp/workspaces", json={"name": "Shop"}, headers=_as("alice")).json()
    wid = r["workspace"]["id"]
    assert wa_client.get("/api/whatsapp/workspace", headers={**_as("mallory"), "X-SF-Workspace": wid}).status_code == 401
    assert wa_client.get("/api/whatsapp/workspace", headers={"X-SF-Workspace": wid}).status_code == 401
    assert wa_client.get("/api/whatsapp/workspaces/mine", headers=_as("mallory")).json()["workspaces"] == []
    # A forged header is just a visitor.
    assert wa_client.get("/api/whatsapp/workspaces/mine", headers={identity.HEADER: "e30.forged"}).json()["signed_in"] is False


def test_key_holder_who_signs_in_links_an_old_workspace(wa_client):
    cred = wa_client.post("/api/whatsapp/workspaces", json={"name": "Old"}).json()["credential"]
    assert wa_client.get("/api/whatsapp/workspace", headers={"X-SF-Workspace": cred}).json()["on_account"] is False
    wa_client.get("/api/whatsapp/workspace", headers={**_as("bob"), "X-SF-Workspace": cred})
    assert [w["name"] for w in wa_client.get("/api/whatsapp/workspaces/mine", headers=_as("bob")).json()["workspaces"]] == ["Old"]


def test_tests_never_reach_the_real_schemas(monkeypatch):
    # A production URL leaking in from .env must not send test rows to prod.
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db.example.invalid:5432/postgres")
    monkeypatch.delenv("SEVENSEED_SCHEMA_PREFIX", raising=False)
    assert store.backend() == "sqlite"
    monkeypatch.setenv("SEVENSEED_SCHEMA_PREFIX", "sstest")
    assert store.backend() == "postgres"


# ── background jobs + notifications ───────────────────────────────────────
from sevenseed_common import jobs, notifications  # noqa: E402


def _fresh_platform(monkeypatch, tmp_path, pg=False):
    if pg:
        monkeypatch.setenv("DATABASE_URL", os.environ["SEVENSEED_TEST_DATABASE_URL"])
        monkeypatch.setenv("SEVENSEED_SCHEMA_PREFIX", "sstest")
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("SEVENSEED_PLATFORM_DB", str(tmp_path / "platform.sqlite3"))
    monkeypatch.setattr(jobs, "_ready", False)
    monkeypatch.setattr(notifications, "_ready", False)


def _job_lifecycle():
    past, future = "2000-01-01T00:00:00Z", "2999-01-01T00:00:00Z"
    a = jobs.enqueue("sevenforce", "wa.broadcast", {"n": 1}, run_at=past, owner_uid="u1", scope="ws1", label="A")
    b = jobs.enqueue("sevenforce", "wa.broadcast", {"n": 2}, run_at=future, owner_uid="u1", scope="ws1")
    claimed = jobs.claim(10)
    assert [j["id"] for j in claimed] == [a] and claimed[0]["payload"] == {"n": 1}
    assert claimed[0]["status"] == "running" and claimed[0]["attempts"] == 1
    assert jobs.claim(10) == []                      # a running job is not handed out twice
    assert jobs.fail(a, "boom") == "queued"          # retried later, with backoff
    assert jobs.get(a)["run_at"] > jobs.now()
    jobs.requeue(a, {"n": 1, "offset": 25})          # next batch, due now
    again = jobs.claim(10)
    assert [j["id"] for j in again] == [a] and again[0]["payload"]["offset"] == 25
    jobs.finish(a, {"sent": 3})
    assert jobs.get(a)["status"] == "done" and jobs.get(a)["result"] == {"sent": 3}
    assert not jobs.cancel(b, app="sevenforce", scope="other-ws")   # not yours
    assert jobs.cancel(b, app="sevenforce", scope="ws1")
    assert jobs.claim(10) == []
    assert {j["id"] for j in jobs.list_jobs(owner_uid="u1")} == {a, b}


def _notification_lifecycle(monkeypatch):
    for k in ("RESEND_API_KEY", "BREVO_API_KEY", "SMTP_HOST", "NOTIFY_FROM"):
        monkeypatch.delenv(k, raising=False)
    assert notifications.notify("", "visitor") is None
    n1 = notifications.notify("u1", "Customer waiting", "Meera asked about stock", app="sevenforce", level="action")
    notifications.notify("u1", "Broadcast done")
    notifications.notify("u2", "Someone else's")
    out = notifications.list_for("u1")
    assert out["unread"] == 2 and [n["title"] for n in out["notifications"]] == ["Broadcast done", "Customer waiting"]
    assert notifications.mark_read("u1", [n1]) == 1 and notifications.list_for("u1")["unread"] == 1
    assert notifications.mark_read("u2", None) == 1 and notifications.list_for("u1")["unread"] == 1
    assert not [j for j in jobs.list_jobs(kind="notify.email")]   # email off -> no email jobs
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com"); monkeypatch.setenv("SMTP_USER", "u"); monkeypatch.setenv("SMTP_PASSWORD", "p")
    notifications.notify("u1", "With email")
    notifications.set_email("u2", False)
    notifications.notify("u2", "No email please")
    assert [j["owner_uid"] for j in jobs.list_jobs(kind="notify.email")] == ["u1"]


def test_jobs_sqlite(monkeypatch, tmp_path):
    _fresh_platform(monkeypatch, tmp_path)
    _job_lifecycle()


def test_notifications_sqlite(monkeypatch, tmp_path):
    _fresh_platform(monkeypatch, tmp_path)
    _notification_lifecycle(monkeypatch)


@pytest.mark.skipif(not os.environ.get("SEVENSEED_TEST_DATABASE_URL"), reason="no test Postgres configured")
def test_jobs_and_notifications_postgres(monkeypatch, tmp_path):
    _fresh_platform(monkeypatch, tmp_path, pg=True)
    try:
        _job_lifecycle()
        _notification_lifecycle(monkeypatch)
    finally:
        import psycopg2
        p = psycopg2.connect(store.database_url())
        p.cursor().execute("DROP SCHEMA IF EXISTS sstest_platform CASCADE")
        p.commit()
        p.close()


def test_job_calls_must_be_signed(monkeypatch):
    monkeypatch.setenv("SEVENSEED_INTERNAL_SECRET", "s3")
    body = b'{"kind":"wa.broadcast"}'
    assert jobs.verify_body(body, jobs.sign_body(body))
    assert not jobs.verify_body(body + b" ", jobs.sign_body(body))
    assert not jobs.verify_body(body, None)


def _as_named(uid, email, name=""):
    return {identity.HEADER: identity.sign({"uid": uid, "email": email, "name": name})}


def test_team_invite_roles_assignment_notes_and_reports(wa_client):
    owner = _as_named("o1", "owner@shop.in", "Asha")
    wid = wa_client.post("/api/whatsapp/workspaces", json={"name": "Shop"}, headers=owner).json()["workspace"]["id"]
    assert wa_client.post("/api/whatsapp/team", json={"email": "Ravi@Shop.in"}, headers=owner).status_code == 200
    ravi = _as_named("r1", "ravi@shop.in", "Ravi")
    mine = wa_client.get("/api/whatsapp/workspaces/mine", headers=ravi).json()["workspaces"]
    assert [(w["id"], w["role"]) for w in mine] == [(wid, "agent")]          # invite claimed on sign-in
    assert wa_client.get("/api/whatsapp/workspace", headers=ravi).json()["role"] == "agent"
    for method, path, body in (("delete", "/api/whatsapp/workspace", None),
                               ("post", "/api/whatsapp/team", {"email": "x@y.zz"}),
                               ("put", "/api/whatsapp/workspace/connection", {"access_token": "x"})):
        r = getattr(wa_client, method)(path, headers=ravi, **({"json": body} if body else {}))
        assert r.status_code == 403, path
    wa_client.post("/api/whatsapp/contacts", json={"phone": "919811112222", "name": "Meera"}, headers=ravi)
    a = wa_client.post("/api/whatsapp/conversations/919811112222/assign", json={"uid": "r1"}, headers=owner).json()
    assert a["assigned_name"] == "Ravi"
    assert wa_client.post("/api/whatsapp/conversations/919811112222/assign", json={"uid": "stranger"},
                          headers=owner).status_code == 400
    wa_client.post("/api/whatsapp/conversations/919811112222/notes", json={"body": "2 left in stock"}, headers=ravi)
    thread = wa_client.get("/api/whatsapp/conversations/919811112222", headers=ravi).json()
    assert [(n["author_name"], n["body"]) for n in thread["notes"]] == [("Ravi", "2 left in stock")]
    rep = wa_client.get("/api/whatsapp/reports?days=7", headers=owner).json()
    assert rep["days"] == 7 and len(rep["daily"]) == 7
    steps = wa_client.get("/api/whatsapp/setup", headers=owner).json()
    assert any(s["key"] == "team" and s["done"] for s in steps["steps"])
    # Removing a member revokes access and unassigns their chats.
    assert wa_client.delete("/api/whatsapp/team/ravi@shop.in", headers=owner).status_code == 200
    assert wa_client.get("/api/whatsapp/workspace", headers=ravi).status_code == 401
    assert wa_client.get("/api/whatsapp/conversations/919811112222", headers=owner).json()["contact"]["assigned_uid"] == ""


def test_real_columns_keep_full_precision():
    # Postgres REAL is 4 bytes and would round unix timestamps by minutes.
    sql, _ = tr("CREATE TABLE t(id INTEGER PRIMARY KEY, at REAL DEFAULT (strftime('%s','now')))")
    assert "DOUBLE PRECISION" in sql and " REAL" not in sql
    assert "extract(epoch from now())" in sql
    sql, _ = tr("ALTER TABLE t ADD COLUMN seen REAL DEFAULT 0")
    assert "DOUBLE PRECISION" in sql
    sql, _ = tr("SELECT last_insert_rowid()")
    assert "lastval()" in sql
