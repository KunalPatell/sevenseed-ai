# -*- coding: utf-8 -*-
"""AVP Trust help desk (venture_desk.make_desk): request, track, cancel, staff queue, owner list."""
from __future__ import annotations

import base64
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

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"2" * 40).decode()
API = "/api/trust/help"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(automusk_router, "DB_PATH", str(tmp_path / f"trust_{tmp_path.name}.sqlite3"))
    monkeypatch.setenv("ADMIN_KEY", "trust-key")
    from app import ratelimit
    ratelimit._hits.clear()
    ratelimit._global_hits.clear()
    return TestClient(app)


def body(**kw):
    b = {"name": "Meena", "phone": "9123456789", "city": "Vadodara", "category": "medical",
         "title": "Cataract operation for my mother", "details": "Doctor says surgery in 2 weeks", "amount": 18000,
         "extra": {"Family members": "5"}, "photos": [PNG], "consent": True}
    b.update(kw)
    return b


def test_meta_and_validation(client):
    m = client.get(f"{API}/meta").json()
    assert "medical" in {c["key"] for c in m["categories"]} and m["is_staff"] is False
    assert client.post(API, json=body(consent=False)).status_code == 400
    assert client.post(API, json=body(category="spaceship")).status_code == 400
    assert client.post(API, json=body(photos=["data:text/html;base64,PGI+"])).status_code == 400


def test_lifecycle(client):
    code = client.post(API, json=body()).json()["code"]
    assert code.startswith("TR-")
    assert client.get(f"{API}/track", params={"code": code, "phone_last4": "1111"}).status_code == 404
    t = client.get(f"{API}/track", params={"code": code, "phone_last4": "6789"}).json()
    assert t["status"] == "received" and t["category_label"].startswith("Medical") and "phone" not in t and "staff_note" not in t
    assert client.get(f"{API}/admin").status_code == 403
    staff = {"x-admin-key": "trust-key"}
    q = client.get(f"{API}/admin", headers=staff).json()
    rid = q["requests"][0]["id"]
    assert q["counts"]["received"] == 1
    assert client.get(f"{API}/admin/{rid}", headers=staff).json()["photos"] == [PNG]
    assert client.patch(f"{API}/admin/{rid}", headers=staff, json={"status": "nope"}).status_code == 400
    client.patch(f"{API}/admin/{rid}", headers=staff, json={"status": "verifying", "note": "Please WhatsApp the prescription", "staff_note": "called"})
    t = client.get(f"{API}/track", params={"code": code, "phone_last4": "6789"}).json()
    assert t["status"] == "verifying" and t["history"][-1]["note"] == "Please WhatsApp the prescription"
    assert client.post(f"{API}/cancel", json={"code": code, "phone_last4": "6789"}).json()["ok"]
    assert client.post(f"{API}/cancel", json={"code": code, "phone_last4": "6789"}).status_code == 409


def test_mine_is_per_account(client):
    from auth.security import create_access_token
    me = {"Authorization": "Bearer " + create_access_token({"sub": "trust-user-1"})}
    client.post(API, headers=me, json=body())
    assert len(client.get(f"{API}/mine", headers=me).json()["requests"]) == 1
    other = {"Authorization": "Bearer " + create_access_token({"sub": "trust-user-2"})}
    assert client.get(f"{API}/mine", headers=other).json()["requests"] == []
