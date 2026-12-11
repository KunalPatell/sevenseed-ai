# -*- coding: utf-8 -*-
"""Sevenforce Team Work: teams, join codes, roles, tasks with repeat, my day, stand-up, leave."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SEED_BACKEND = Path(__file__).resolve().parent.parent / "apps" / "sevenseed" / "backend"
if str(SEED_BACKEND) in sys.path:
    sys.path.remove(str(SEED_BACKEND))
sys.path.insert(0, str(SEED_BACKEND))

from main import app  # noqa: E402
import automusk_router  # noqa: E402

API = "/api/sevenforce/team"
TODAY = dt.date.today()


def who(sub):
    from auth.security import create_access_token
    return {"Authorization": "Bearer " + create_access_token({"sub": sub})}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(automusk_router, "DB_PATH", str(tmp_path / f"team_{tmp_path.name}.sqlite3"))
    from app import ratelimit
    ratelimit._hits.clear()
    ratelimit._global_hits.clear()
    return TestClient(app)


@pytest.fixture()
def team(client):
    a, b, c = who("u-asha"), who("u-bilal"), who("u-chen")
    t = client.post(API, json={"name": "Front office", "your_name": "Asha"}, headers=a).json()
    client.post(f"{API}/join", json={"code": t["join_code"], "your_name": "Bilal"}, headers=b)
    client.post(f"{API}/join", json={"code": t["join_code"].lower(), "your_name": "Chen"}, headers=c)
    return t["id"], a, b, c


def test_auth_and_membership(client, team):
    ws, a, b, c = team
    assert client.get(API).status_code == 401
    assert client.get(f"{API}/{ws}", headers=who("stranger")).status_code == 404
    t = client.get(f"{API}/{ws}", headers=b).json()
    assert t["my_role"] == "member" and "join_code" not in t and len(t["members"]) == 3
    assert client.post(f"{API}/join", json={"code": "TEAM-XXXXXX", "your_name": "X"}, headers=who("x")).status_code == 404
    assert client.patch(f"{API}/{ws}/members/u-chen", json={"role": "admin"}, headers=b).status_code == 403
    assert client.patch(f"{API}/{ws}/members/u-chen", json={"role": "admin"}, headers=a).status_code == 200
    assert client.delete(f"{API}/{ws}/members/u-asha", headers=a).status_code == 400
    old = client.get(f"{API}/{ws}", headers=a).json()["join_code"]
    new = client.post(f"{API}/{ws}/new-code", headers=who("u-chen")).json()["join_code"]
    assert new != old and client.post(f"{API}/join", json={"code": old, "your_name": "D"}, headers=who("d")).status_code == 404
    assert client.get(API, headers=b).json()["teams"][0]["members"] == 3


def test_tasks_repeat_and_my_day(client, team):
    ws, a, b, c = team
    y = (TODAY - dt.timedelta(days=1)).isoformat()
    assert client.post(f"{API}/{ws}/tasks", json={"title": "x", "assignee_uid": "stranger"}, headers=a).status_code == 400
    late = client.post(f"{API}/{ws}/tasks", json={"title": "Send invoices", "assignee_uid": "u-bilal", "due": y, "priority": "high"}, headers=a).json()
    daily = client.post(f"{API}/{ws}/tasks", json={"title": "Open the counter", "assignee_uid": "u-bilal", "repeat": "daily"}, headers=a).json()
    assert daily["due"] == TODAY.isoformat() and late["assignee_name"] == "Bilal"
    client.post(f"{API}/{ws}/tasks", json={"title": "Idea list"}, headers=b)

    d = client.get(f"{API}/{ws}/my-day", headers=b).json()
    assert [t["title"] for t in d["overdue"]] == ["Send invoices"] and [t["title"] for t in d["today"]] == ["Open the counter"]
    assert d["unassigned_open"] == 1 and d["checked_in"] is False

    r = client.patch(f"{API}/{ws}/tasks/{daily['id']}", json={"status": "done"}, headers=b).json()
    assert r["status"] == "done" and r["repeat"] == "none"
    assert r["next"]["due"] == (TODAY + dt.timedelta(days=1)).isoformat() and r["next"]["status"] == "todo"
    d = client.get(f"{API}/{ws}/my-day", headers=b).json()
    assert d["done_today"] == 1 and d["today"] == [] and len(d["next_7_days"]) == 1

    assert len(client.get(f"{API}/{ws}/tasks", params={"assignee": "me", "status": "open"}, headers=b).json()["tasks"]) == 2
    assert client.delete(f"{API}/{ws}/tasks/{late['id']}", headers=c).status_code == 403
    assert client.delete(f"{API}/{ws}/tasks/{late['id']}", headers=a).status_code == 200
    assert client.get(f"{API}/{ws}/tasks", headers=who("stranger")).status_code == 404


def test_standup_and_leave(client, team):
    ws, a, b, c = team
    assert client.post(f"{API}/{ws}/checkin", json={}, headers=b).status_code == 400
    client.post(f"{API}/{ws}/checkin", json={"done": "Invoices", "doing": "Stock count", "blocked": "Printer down"}, headers=b)
    client.post(f"{API}/{ws}/checkin", json={"doing": "Calls", "blocked": "Printer down still"}, headers=b)
    board = client.get(f"{API}/{ws}/checkins", headers=a).json()
    assert board["checked_in"] == 1 and board["members"] == 3
    assert [x for x in board["board"] if x["uid"] == "u-bilal"][0]["blocked"] == "Printer down still"
    assert client.get(f"{API}/{ws}/my-day", headers=a).json()["team_blocked"][0]["name"] == "Bilal"

    t = TODAY.isoformat()
    assert client.post(f"{API}/{ws}/leaves", json={"start": t, "end": "2000-01-01"}, headers=b).status_code == 400
    lid = client.post(f"{API}/{ws}/leaves", json={"start": t, "end": t, "kind": "sick", "reason": "Fever"}, headers=b).json()["id"]
    assert client.patch(f"{API}/{ws}/leaves/{lid}", json={"status": "approved"}, headers=c).status_code == 403
    assert client.patch(f"{API}/{ws}/leaves/{lid}", json={"status": "cancelled"}, headers=a).status_code == 403
    assert client.patch(f"{API}/{ws}/leaves/{lid}", json={"status": "approved"}, headers=a).json()["status"] == "approved"
    lv = client.get(f"{API}/{ws}/leaves", headers=c).json()["leaves"]
    assert lv[0]["name"] == "Bilal" and lv[0]["decided_by_name"] == "Asha"
    assert client.get(f"{API}/{ws}/my-day", headers=a).json()["on_leave_today"] == ["Bilal"]
