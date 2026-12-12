# -*- coding: utf-8 -*-
"""Sevenforce saved automations: test runs, schedules, signed webhooks, approvals and resume (brain_triggers.py)."""
import hashlib
import hmac
import json
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "apps" / "sevenforce" / "backend", ROOT / "apps" / "shared"):
    if str(p) not in sys.path:
        sys.path.append(str(p))


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "DATABASE_URL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SEVENSEED_PLATFORM_DB", str(tmp_path / "platform.sqlite3"))
    import brain_workspace as bw
    import brain_triggers as bt
    from sevenseed_common import jobs
    monkeypatch.setattr(jobs, "_ready", False, raising=False)
    monkeypatch.setattr(bw, "DB_PATH", str(tmp_path / "brain.sqlite3"))
    bw._init()
    app = FastAPI()
    app.include_router(bw.router)
    app.include_router(bt.router)
    c = TestClient(app)
    ws = c.post("/api/brain/workspace", json={"company": "Acme Tiles", "icp": "builders"}).json()
    h = {"X-SF-Workspace": ws["credential"]}
    auto = c.post("/api/brain/automations", headers=h, json={
        "name": "Weekly builder outreach", "goal": "Write outreach for new builder leads",
        "steps": [{"employee": "maya", "instruction": "Write a brief"}, {"employee": "wave", "instruction": "Draft an email"}],
        "requires_approval": True}).json()
    return c, h, auto["automation_id"], bw, bt, jobs


def _sign(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_list_test_run_and_approval_inbox(env):
    c, h, aid, *_ = env
    lst = c.get("/api/brain/automations", headers=h).json()["automations"]
    assert lst[0]["id"] == aid and lst[0]["goal"].startswith("Write outreach") and len(lst[0]["steps"]) == 2
    other = {"X-SF-Workspace": c.post("/api/brain/workspace", json={"company": "Other"}).json()["credential"]}
    assert c.get("/api/brain/automations", headers=other).json()["automations"] == []
    assert c.post(f"/api/brain/automations/{aid}/run", headers=other, json={}).status_code == 404

    t = c.post(f"/api/brain/automations/{aid}/run", headers=h, json={"test": True}).json()
    assert t["status"] == "test" and len(t["steps"]) == 2
    assert c.post(f"/api/brain/runs/{t['run_id']}/decide", headers=h, json={"approve": True}).status_code == 409

    r = c.post(f"/api/brain/automations/{aid}/run", headers=h, json={}).json()
    assert r["status"] == "awaiting_approval"
    inbox = c.get("/api/brain/runs?status=awaiting_approval", headers=h).json()["runs"]
    assert [x["id"] for x in inbox] == [r["run_id"]]
    assert c.post(f"/api/brain/runs/{r['run_id']}/decide", headers=other, json={"approve": True}).status_code == 409
    assert c.post(f"/api/brain/runs/{r['run_id']}/decide", headers=h, json={"approve": False}).json()["status"] == "rejected"
    # a decision is final
    assert c.post(f"/api/brain/runs/{r['run_id']}/decide", headers=h, json={"approve": True}).status_code == 409
    d = c.get(f"/api/brain/runs/{r['run_id']}", headers=h).json()
    assert d["status"] == "rejected" and d["steps_done"] == 2 and d["plan"][1]["employee"] == "wave"


def test_signed_webhook_is_idempotent(env):
    c, h, aid, *_ = env
    body = json.dumps({"goal": "New lead: a builder in Pune"}).encode()
    assert c.post(f"/api/brain/hooks/{aid}", content=body, headers={"X-Sevenforce-Signature": "sha256=00"}).status_code == 404
    on = c.post(f"/api/brain/automations/{aid}/webhook", headers=h).json()
    secret = on["secret"]
    assert c.post(f"/api/brain/hooks/{aid}", content=body, headers={"X-Sevenforce-Signature": "sha256=00"}).status_code == 401
    hdr = {"X-Sevenforce-Signature": _sign(secret, body), "X-Event-Id": "evt_1"}
    first = c.post(f"/api/brain/hooks/{aid}", content=body, headers=hdr).json()
    assert first["status"] == "accepted" and first["run_status"] == "awaiting_approval"
    again = c.post(f"/api/brain/hooks/{aid}", content=body, headers=hdr).json()
    assert again == {"status": "duplicate", "run_id": first["run_id"], "run_status": "awaiting_approval"}
    run = c.get(f"/api/brain/runs/{first['run_id']}", headers=h).json()
    assert run["trigger"] == "webhook" and "builder in Pune" in run["goal"]
    # rotating the secret stops the old one
    c.post(f"/api/brain/automations/{aid}/webhook", headers=h)
    hdr2 = {"X-Sevenforce-Signature": _sign(secret, body), "X-Event-Id": "evt_2"}
    assert c.post(f"/api/brain/hooks/{aid}", content=body, headers=hdr2).status_code == 401


def test_schedule_books_durable_job_and_runs(env):
    c, h, aid, bw, bt, jobs = env
    assert c.put(f"/api/brain/automations/{aid}/schedule", headers=h, json={"every_hours": 1}).status_code == 400
    # a time two hours ago (IST), so the next run is ~22h away whatever the clock says
    import datetime as _dt
    at = (_dt.datetime.utcnow() + _dt.timedelta(minutes=330 - 120)).strftime("%H:%M")
    s = c.put(f"/api/brain/automations/{aid}/schedule", headers=h,
              json={"every_hours": 24, "at_time": at, "tz_offset_min": 330}).json()
    assert s["at_time"] == at and s["next_run_at"]
    queued = jobs.list_jobs(app="sevenforce")
    assert len(queued) == 1 and queued[0]["kind"] == "brain.automation.run"
    job = queued[0]
    out = bt.scheduled_run_job(job)
    assert out["result"]["status"] == "awaiting_approval" and out["requeue"]["delay"] > 3600
    runs = c.get(f"/api/brain/runs?automation_id={aid}", headers=h).json()["runs"]
    assert runs[0]["trigger"] == "schedule"
    # a retried job for the same slot does not make a second run
    bt.scheduled_run_job(job)
    assert len(c.get(f"/api/brain/runs?automation_id={aid}", headers=h).json()["runs"]) == 1
    # turning the schedule off cancels the job, and a stale job does nothing
    c.put(f"/api/brain/automations/{aid}/schedule", headers=h, json={"every_hours": 0})
    assert bt.scheduled_run_job(job)["result"] == {"skipped": "schedule removed"}


def test_failed_run_resumes_from_checkpoint(env, monkeypatch):
    c, h, aid, bw, *_ = env
    calls = {"n": 0}
    real = bw._offline_employee_brief

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("provider timeout")
        return real(*a, **k)
    monkeypatch.setattr(bw, "_offline_employee_brief", flaky)
    r = c.post(f"/api/brain/automations/{aid}/run", headers=h, json={})
    assert r.status_code == 502
    failed = c.get("/api/brain/runs?status=failed", headers=h).json()["runs"][0]
    assert failed["steps_done"] == 1 and "Step 2" in failed["error"]
    res = c.post(f"/api/brain/runs/{failed['id']}/resume", headers=h).json()
    assert res["status"] == "awaiting_approval" and len(res["steps"]) == 2 and calls["n"] == 3
