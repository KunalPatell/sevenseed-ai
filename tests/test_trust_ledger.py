# -*- coding: utf-8 -*-
"""AVP Trust: append-only chained spending ledger and dated programme reports."""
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
import trust_ledger_router as tl  # noqa: E402

STAFF = {"X-Admin-Key": "tl-key"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(automusk_router, "DB_PATH", str(tmp_path / "tl.sqlite3"))
    tl._ready.clear()
    monkeypatch.setenv("ADMIN_KEY", "tl-key")
    from app import ratelimit
    ratelimit._hits.clear()
    ratelimit._global_hits.clear()
    return TestClient(app)


def test_hash_matches_browser_verifier():
    # expected values computed with the page's canon() + SHA-256 in Node
    assert tl._hash("2026-11-02", "School fees", "Shri Vidya School", 12500.0, "RCPT/88", "0" * 64) == \
        "0dd2158632c6795067f17f1e55e18ca5767719583350fc135d09d918a77a7ab7"
    assert tl._hash("2026-11-03", "Medicines – ward", "Jan Aushadhi Kendra", 1234.5, "", "ab" * 32) == \
        "1f56679467034e867d56e538d3af64a3ca22df39780a3be3fc08d01e9d348197"


def test_ledger_empty_then_chained_and_staff_only(client):
    d = client.get("/api/trust/ledger").json()
    assert d["entries"] == [] and d["head"] == "0" * 64
    e = {"date": "2026-11-02", "project": "School fees", "payee": "Shri Vidya School", "amount_inr": 12500, "receipt_ref": "RCPT/88"}
    assert client.post("/api/trust/ledger", json=e).status_code in (401, 403)
    r1 = client.post("/api/trust/ledger", headers=STAFF, json=e).json()
    assert r1["seq"] == 1 and r1["prev"] == "0" * 64
    assert client.post("/api/trust/ledger", headers=STAFF, json={**e, "amount_inr": -500}).status_code == 400
    assert client.post("/api/trust/ledger", headers=STAFF, json={**e, "date": "02/11/2026"}).status_code == 400
    r2 = client.post("/api/trust/ledger", headers=STAFF, json={**e, "amount_inr": -500, "note": "Refund of entry 1 overpayment"}).json()
    assert r2["prev"] == r1["hash"]
    d = client.get("/api/trust/ledger").json()
    prev = "0" * 64
    for x in d["entries"]:
        assert x["prev"] == prev and x["hash"] == tl._hash(x["date"], x["project"], x["payee"], x["amount_inr"], x["receipt_ref"], prev)
        prev = x["hash"]
    assert d["head"] == prev and d["entries"][0]["amount_inr"] == 12500 and isinstance(d["entries"][0]["amount_inr"], int)


def test_reports_publish_withdraw_totals(client):
    assert client.get("/api/trust/reports").json()["reports"] == []
    b = {"period_from": "2026-07-01", "period_to": "2026-09-30", "program": "School fees support", "spent_inr": 210000,
         "people_helped": 42, "services": "42 term fees paid", "source": "Fee receipts file Q3", "reviewer": "Trustee A"}
    assert client.post("/api/trust/reports", json=b).status_code in (401, 403)
    assert client.post("/api/trust/reports", headers=STAFF, json={**b, "period_to": "2026-06-01"}).status_code == 400
    assert client.post("/api/trust/reports", headers=STAFF, json={**b, "period_to": "2999-01-01"}).status_code == 400
    assert client.post("/api/trust/reports", headers=STAFF, json={k: v for k, v in b.items() if k != "source"}).status_code == 422
    rid = client.post("/api/trust/reports", headers=STAFF, json=b).json()["id"]
    client.post("/api/trust/reports", headers=STAFF, json={**b, "program": "Medical help", "spent_inr": 50000, "people_helped": 8})
    t = client.get("/api/trust/reports").json()["totals"]
    assert t == {"reports": 2, "spent_inr": 260000, "people_helped": 50}
    assert client.patch(f"/api/trust/reports/{rid}", headers=STAFF, json={"status": "withdrawn"}).status_code == 400
    assert client.patch(f"/api/trust/reports/{rid}", headers=STAFF, json={"status": "withdrawn", "reason": "Receipts double counted"}).status_code == 200
    d = client.get("/api/trust/reports").json()
    assert d["totals"]["people_helped"] == 8 and len(d["reports"]) == 2
    assert [r for r in d["reports"] if r["id"] == rid][0]["withdraw_reason"] == "Receipts double counted"
