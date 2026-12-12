# -*- coding: utf-8 -*-
"""Partner networks: Breakdown technicians (apply, verify, assign, update job) and Pharmacy advisors (public list)."""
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

STAFF = {"X-Admin-Key": "pt-key"}
PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"3" * 40).decode()


def who(sub):
    from auth.security import create_access_token
    return {"Authorization": "Bearer " + create_access_token({"sub": sub})}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(automusk_router, "DB_PATH", str(tmp_path / f"pt_{tmp_path.name}.sqlite3"))
    monkeypatch.setenv("ADMIN_KEY", "pt-key")
    from app import ratelimit
    ratelimit._hits.clear()
    ratelimit._global_hits.clear()
    return TestClient(app)


def tech(**kw):
    b = {"name": "Ravi Kumar", "phone": "9811122233", "city": "Vadodara", "kind": "plumber", "experience_years": 8, "consent": True}
    b.update(kw)
    return b


def test_technician_flow(client):
    B = "/api/breakdown/partners"
    assert client.post(f"{B}/apply", json=tech(consent=False)).status_code == 400
    assert client.post(f"{B}/apply", json=tech(kind="astronaut")).status_code == 400
    ap = client.post(f"{B}/apply", json=tech(), headers=who("tech-1")).json()
    assert ap["code"].startswith("BP-") and client.post(f"{B}/apply", json=tech()).json()["already"] is True
    assert client.get(f"{B}/status", params={"code": ap["code"], "phone_last4": "2233"}).json()["status"] == "pending"
    assert client.get(f"{B}/admin").status_code == 403
    assert client.get(f"{B}/public").status_code in (404, 405)
    pid = client.get(f"{B}/admin", headers=STAFF).json()["partners"][0]["id"]

    rq = client.post("/api/breakdown/repairs", json={"name": "Asha", "phone": "9000011111", "city": "Vadodara", "issue_title": "Tap leaking",
                                                     "address": "12 MG Road", "photos": [PNG], "consent": True}).json()
    rid = client.get("/api/breakdown/repairs", headers=STAFF).json()["requests"][0]["id"]
    assert client.put(f"/api/breakdown/repairs/{rid}/assign", json={"partner_id": pid}, headers=STAFF).status_code == 400
    assert client.get("/api/breakdown/partners/my-jobs", headers=who("tech-1")).status_code == 403
    client.patch(f"{B}/admin/{pid}", json={"status": "verified"}, headers=STAFF)
    a = client.put(f"/api/breakdown/repairs/{rid}/assign", json={"partner_id": pid}, headers=STAFF).json()
    assert a["technician"]["name"] == "Ravi Kumar"

    t = client.get("/api/breakdown/repairs/track", params={"code": rq["code"], "phone_last4": "1111"}).json()
    assert t["technician"] == {"name": "Ravi Kumar", "trade": "Plumber"} and t["status"] == "contacted"

    jobs = client.get("/api/breakdown/partners/my-jobs", headers=who("tech-1")).json()["jobs"]
    assert jobs[0]["address"] == "12 MG Road" and jobs[0]["phone"] == "9000011111"
    assert client.get("/api/breakdown/partners/my-jobs", headers=who("someone")).status_code == 403
    assert client.patch(f"/api/breakdown/partners/my-jobs/{rid}", json={"status": "cancelled"}, headers=who("tech-1")).status_code == 400
    j = client.patch(f"/api/breakdown/partners/my-jobs/{rid}", json={"status": "quoted", "quote_inr": 850, "note": "Washer change"}, headers=who("tech-1")).json()
    assert j["status"] == "quoted" and j["quote_inr"] == 850
    client.patch(f"/api/breakdown/partners/my-jobs/{rid}", json={"status": "completed"}, headers=who("tech-1"))
    assert client.patch(f"/api/breakdown/partners/my-jobs/{rid}", json={"status": "in_progress"}, headers=who("tech-1")).status_code == 409
    t = client.get("/api/breakdown/repairs/track", params={"code": rq["code"], "phone_last4": "1111"}).json()
    assert t["status"] == "completed" and "Technician: Washer change" in [h["note"] for h in t["history"]]


def test_advisors_public_only_when_verified_and_opted_in(client):
    A = "/api/pharmacy/advisors"
    client.post(f"{A}/apply", json=tech(kind="doctor", name="Dr Mehta", registration_no="GMC-1234", list_publicly=True,
                                        availability="Sat 10-12, phone", phone="9822200011"))
    client.post(f"{A}/apply", json=tech(kind="pharmacist", name="Neha", list_publicly=False, phone="9822200022"))
    assert client.get(f"{A}/public").json()["count"] == 0
    for p in client.get(f"{A}/admin", headers=STAFF).json()["partners"]:
        assert p["registration_no"] in ("GMC-1234", "")
        client.patch(f"{A}/admin/{p['id']}", json={"status": "verified"}, headers=STAFF)
    pub = client.get(f"{A}/public", params={"city": "vadodara"}).json()["partners"]
    assert [p["name"] for p in pub] == ["Dr Mehta"] and "registration_no" not in pub[0] and pub[0]["phone"] == "9822200011"


def test_trust_volunteers_signup_reaches_team_and_is_never_public(client):
    base = "/api/trust/volunteers"
    kinds = client.get(base + "/meta").json()
    assert "health_camps" in str(kinds)
    b = {"name": "Meena Shah", "phone": "9822233344", "city": "Ahmedabad", "kind": "teaching", "consent": True,
         "availability": "Sundays"}
    assert client.post(base + "/apply", json={**b, "consent": False}).status_code == 400
    r = client.post(base + "/apply", json=b)
    assert r.status_code == 200, r.text
    code = r.json()["code"]
    assert code.startswith("TV-")
    assert client.post(base + "/apply", json=b).json().get("already")
    assert client.get(base + "/public").status_code == 404
    assert client.get(base + "/admin").status_code in (401, 403)
    rows = client.get(base + "/admin", headers=STAFF).json()
    vol = [p for p in rows.get("partners", rows.get("items", [])) if p["code"] == code][0]
    assert client.patch(f"{base}/admin/{vol['id']}", headers=STAFF, json={"status": "verified"}).status_code == 200
    st = client.get(base + "/status", params={"code": code, "phone_last4": "3344"}).json()
    assert st["status"] == "verified"
    page = (SEED_BACKEND / "static" / "trust" / "volunteer-portal.html").read_text(encoding="utf-8")
    assert "/api/trust/volunteers" in page and "Viramgam" not in page
