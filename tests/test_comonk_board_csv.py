# -*- coding: utf-8 -*-
"""Comonk application board: job link, role, resume used, next action, CSV export and re-import without duplicates."""
from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

COMONK = Path(__file__).resolve().parent.parent / "apps" / "comonk-ai"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(COMONK))
    shared = Path(__file__).resolve().parent.parent / "apps" / "shared"
    if shared.exists():
        monkeypatch.syspath_prepend(str(shared))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    cb = importlib.import_module("comonk_backend")
    monkeypatch.setattr(cb, "_DB", str(tmp_path / "comonk.db"))
    cb._init_db()
    cb._migrate()
    with cb._db() as c:
        c.execute("INSERT INTO users (email, name, password_hash) VALUES (?, ?, ?)", ("a@example.com", "A", "x"))
        uid = c.execute("SELECT id FROM users WHERE email='a@example.com'").fetchone()[0]
        c.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)", ("tok-a", uid, time.time() + 3600))
        c.commit()
    return TestClient(cb.app), {"Authorization": "Bearer tok-a"}


def test_board_fields_export_import(env):
    c, h = env
    assert c.get("/api/applications/export.csv").status_code == 401
    r = c.post("/api/applications", headers=h, json={"company_id": -1, "custom_company_name": "Shree Tools", "status": "applied",
                                                     "role_title": "Accounts assistant", "job_url": "example.org/jobs/12",
                                                     "resume_label": "Resume v2 (accounts)", "next_action": "Call HR"})
    assert r.status_code == 200, r.text
    aid = r.json()["application_id"]
    assert c.post("/api/applications", headers=h, json={"company_id": -1, "custom_company_name": "X", "status": "nope"}).status_code == 400
    item = c.get("/api/applications/board", headers=h).json()["board"]["applied"][0]
    assert item["job_url"] == "https://example.org/jobs/12" and item["resume_label"] == "Resume v2 (accounts)"
    assert c.patch(f"/api/applications/{aid}", headers=h, json={"next_action": "Send portfolio", "job_url": "javascript:alert(1)"}).status_code == 200
    item = c.get("/api/applications/board", headers=h).json()["board"]["applied"][0]
    assert item["next_action"] == "Send portfolio" and not item["job_url"].startswith("javascript")
    exp = c.get("/api/applications/export.csv", headers=h)
    assert exp.status_code == 200 and "Shree Tools" in exp.text and "Accounts assistant" in exp.text
    # re-import the export: updates, no duplicate; plus a new row and a bad row
    text = exp.text.replace("applied", "interview") + "Patel Motors,Driver,saved,,,,2026-12-20,,\nNo Status Co,,bogus,,,,,,\n"
    dry = c.post("/api/applications/import", headers=h, json={"csv": text, "dry_run": True}).json()
    assert dry["added"] == 1 and dry["updated"] == 1 and len(dry["errors"]) == 1
    r = c.post("/api/applications/import", headers=h, json={"csv": text}).json()
    assert r["added"] == 1 and r["updated"] == 1 and r["errors"][0]["row"] == 4
    board = c.get("/api/applications/board", headers=h).json()["board"]
    assert [x["custom_company_name"] for x in board["interview"]] == ["Shree Tools"]
    saved = board["saved"][0]
    assert saved["custom_company_name"] == "Patel Motors" and saved["role_title"] == "Driver" and saved["next_followup_at"] > 0
    assert c.post("/api/applications/import", headers=h, json={"csv": text}).json()["added"] == 0
    assert c.post("/api/applications/import", headers=h, json={"csv": "name,x\n1,2\n"}).status_code == 400
