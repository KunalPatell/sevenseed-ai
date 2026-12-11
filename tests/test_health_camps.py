# -*- coding: utf-8 -*-
"""Pharmacy health camps: staff add camps, people register, track, cancel; capacity and auth."""
from __future__ import annotations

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

API = "/api/pharmacy/camps"
STAFF = {"X-Admin-Key": "camp-key"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(automusk_router, "DB_PATH", str(tmp_path / f"camps_{tmp_path.name}.sqlite3"))
    monkeypatch.setenv("ADMIN_KEY", "camp-key")
    from app import ratelimit
    ratelimit._hits.clear()
    ratelimit._global_hits.clear()
    return TestClient(app)


def camp(**kw):
    c = {"title": "Free eye check-up", "kind": "eye", "city": "Vadodara", "venue": "Ward 4 community hall",
         "date": "2099-01-15", "time": "9am-1pm", "services": ["Vision test", "Cataract screening"], "capacity": 2}
    c.update(kw)
    return c


def test_starts_empty_and_staff_only(client):
    assert client.get(API).json()["count"] == 0
    assert client.post(f"{API}/admin", json=camp()).status_code == 403
    assert client.get(f"{API}/admin").status_code == 403
    assert client.post(f"{API}/admin", json=camp(kind="moon"), headers=STAFF).status_code == 400


def test_register_track_cancel_capacity(client):
    cid = client.post(f"{API}/admin", json=camp(), headers=STAFF).json()["id"]
    client.post(f"{API}/admin", json=camp(title="Old camp", date="2000-01-01"), headers=STAFF)
    lst = client.get(API, params={"city": "vadodara"}).json()
    assert lst["count"] == 1 and lst["camps"][0]["seats_left"] == 2 and "notes" not in lst["camps"][0]

    reg = {"name": "Ramesh", "phone": "+91 98765 43210", "age": 64, "consent": True}
    assert client.post(f"{API}/{cid}/register", json={**reg, "consent": False}).status_code == 400
    r1 = client.post(f"{API}/{cid}/register", json=reg).json()
    assert r1["code"].startswith("CP-") and r1["already"] is False
    assert client.post(f"{API}/{cid}/register", json=reg).json() == {**r1, "already": True,
                                                                     "camp": client.post(f"{API}/{cid}/register", json=reg).json()["camp"]}
    client.post(f"{API}/{cid}/register", json={**reg, "phone": "9000000001"})
    assert client.post(f"{API}/{cid}/register", json={**reg, "phone": "9000000002"}).status_code == 409

    t = client.get(f"{API}/registration", params={"code": r1["code"], "phone_last4": "3210"}).json()
    assert t["status"] == "registered" and t["camp"]["registered"] == 2
    assert client.get(f"{API}/registration", params={"code": r1["code"], "phone_last4": "0000"}).status_code == 404
    assert client.post(f"{API}/registration/cancel", json={"code": r1["code"], "phone_last4": "3210"}).json()["status"] == "cancelled"
    assert client.get(API).json()["camps"][0]["seats_left"] == 1

    regs = client.get(f"{API}/admin/{cid}/registrations", headers=STAFF).json()
    assert regs["count"] == 2 and regs["registrations"][0]["phone"] == "9876543210"
    code2 = [x for x in regs["registrations"] if x["status"] == "registered"][0]["code"]
    assert client.patch(f"{API}/admin/registrations/{code2}", json={"status": "attended"}, headers=STAFF).status_code == 200

    e = client.patch(f"{API}/admin/{cid}", json={"status": "cancelled"}, headers=STAFF).json()
    assert e["status"] == "cancelled"
    assert client.get(API).json()["count"] == 0
    assert client.post(f"{API}/{cid}/register", json={**reg, "phone": "9000000003"}).status_code == 404
