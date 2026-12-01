# -*- coding: utf-8 -*-
"""Sevenseed Assistant (assistant_router.py) and in-hub venture scans (venture_scans.py)."""
import datetime as dt
import json
import os
import sqlite3
import sys

import pytest

BACKEND = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "sevenseed", "backend")
SHARED = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "shared")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'hub.sqlite3'}")
    monkeypatch.setenv("SEVENSEED_PLATFORM_DB", str(tmp_path / "platform.sqlite3"))
    for p in (BACKEND, SHARED):
        if p not in sys.path:
            sys.path.insert(0, p)
    import importlib
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from db import db as hubdb
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    engine = create_engine(f"sqlite:///{tmp_path / 'hub.sqlite3'}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(hubdb, "SessionLocal", sessionmaker(bind=engine))
    from db import models  # noqa: F401
    hubdb.Base.metadata.create_all(bind=engine)
    from auth import auth_router
    from sevenseed_common import jobs, notifications
    for m in (jobs, notifications):
        monkeypatch.setattr(m, "_ready", False, raising=False)
    import assistant_router
    importlib.reload(assistant_router)
    app = FastAPI()
    app.dependency_overrides[hubdb.get_db] = lambda: hubdb.SessionLocal()
    app.include_router(auth_router.router)
    app.include_router(assistant_router.router)
    c = TestClient(app)
    c.ar = assistant_router
    return c


def _signup(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": "longpass123"})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_assistant_sets_reminders_and_refuses_bad_ones(client, monkeypatch):
    a = _signup(client, "a@example.com")
    b = _signup(client, "b@example.com")
    client.cookies.clear()
    soon = (dt.datetime.utcnow() + dt.timedelta(minutes=330 + 90)).strftime("%Y-%m-%dT%H:%M")
    past = (dt.datetime.utcnow() + dt.timedelta(minutes=330 - 90)).strftime("%Y-%m-%dT%H:%M")
    monkeypatch.setattr(client.ar, "_plan", lambda req, msg, now: {"reply": "ok", "provider": "test", "actions": [
        {"tool": "remind", "text": "call the bank", "at": soon},
        {"tool": "remind", "text": "too late", "at": past},
        {"tool": "delete_everything"},
    ]})
    assert client.post("/api/assistant/run", json={"message": "x"}).status_code == 401
    d = client.post("/api/assistant/run", headers=a, json={"message": "x", "tz_offset_min": 330}).json()
    assert [r["ok"] for r in d["results"]] == [True, False]  # unknown tools are ignored
    rid = d["results"][0]["id"]
    today = client.get("/api/assistant/today?tz_offset_min=330", headers=a).json()
    assert [x["text"] for x in today["items"] if x["kind"] == "reminder"] == ["call the bank"]
    assert client.get("/api/assistant/today", headers=b).json()["items"] == []
    # someone else can't cancel it; the owner can
    assert client.post("/api/assistant/reminders/cancel", headers=b, json={"id": rid}).status_code == 404
    assert client.post("/api/assistant/reminders/cancel", headers=a, json={"id": rid}).json() == {"cancelled": True}
    assert client.get("/api/assistant/today", headers=a).json()["items"] == []


def test_remind_job_notifies_owner(client):
    from sevenseed_common import notifications
    client.ar.remind_job({"owner_uid": "u1", "payload": {"text": "stretch", "local": "Tue 10:00"}})
    n = notifications.list_for("u1")
    assert n["unread"] == 1 and "stretch" in n["notifications"][0]["title"]


def test_meds_scan_runs_in_hub(client, tmp_path, monkeypatch):
    import venture_scans
    from sevenseed_common import notifications
    db = tmp_path / "pharmacy.sqlite3"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE med_schedules (id INTEGER PRIMARY KEY, ss_uid TEXT, medicine TEXT, dose TEXT, times TEXT, "
                "tz_offset_min INTEGER, start_date TEXT, end_date TEXT, notes TEXT, active INTEGER, last_sent TEXT, created TEXT)")
    now = dt.datetime.utcnow() + dt.timedelta(minutes=330)
    due = (now - dt.timedelta(minutes=5)).strftime("%H:%M")
    con.execute("INSERT INTO med_schedules VALUES (1,'u9','Metformin','500 mg',?,330,'','','',1,?,'')",
                (json.dumps([due]), (now - dt.timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M")))
    con.commit(); con.close()
    monkeypatch.setattr(venture_scans, "PHARMACY_DB", str(db))
    out = venture_scans.meds_scan({})
    assert out["result"]["reminders"] == 1 and out["requeue"]["delay"] == venture_scans.MEDS_EVERY
    assert venture_scans.meds_scan({})["result"]["reminders"] == 0  # never twice
    assert "Metformin" in notifications.list_for("u9")["notifications"][0]["title"]
