# -*- coding: utf-8 -*-
"""AVPU practice assessments graded on the server, with checkable records (avpu_cert_router.py)."""
import json
import os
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
    from sevenseed_common import jobs
    monkeypatch.setattr(jobs, "_ready", False, raising=False)
    import avpu_cert_router
    importlib.reload(avpu_cert_router)
    app = FastAPI()
    app.dependency_overrides[hubdb.get_db] = lambda: hubdb.SessionLocal()
    app.include_router(auth_router.router)
    app.include_router(avpu_cert_router.router)
    c = TestClient(app)
    c.mod = avpu_cert_router
    return c


def _signup(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": "longpass123"})
    assert r.status_code == 200
    c.cookies.clear()
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def _answers(c, exam, right=True):
    """Pick the shown index of the correct (or a wrong) option, using the server's key."""
    bank = c.mod._BANKS[exam["track"]]
    out = []
    for q, shown in zip(bank, exam["questions"]):
        good = shown["opts"].index(q["opts"][q["correct"]])
        out.append(good if right else (good + 1) % len(shown["opts"]))
    return out


def test_exam_hides_answer_key_and_grades_on_server(client):
    r = client.get("/api/certificates/exam/web")
    assert r.status_code == 200
    exam = r.json()
    assert len(exam["questions"]) == 5
    assert "correct" not in json.dumps(exam["questions"]) and "expl" not in json.dumps(exam)
    # anonymous pass: graded, but no record is issued
    res = client.post("/api/certificates/submit", json={"token": exam["token"], "answers": _answers(client, exam)}).json()
    assert res["passed"] and res["score"] == 100 and res["record"] is None and "Sign in" in res["note"]
    # the same attempt cannot be resubmitted (no brute-forcing the key)
    again = client.post("/api/certificates/submit", json={"token": exam["token"], "answers": _answers(client, exam)})
    assert again.status_code == 409
    # a forged token is refused
    bad = client.post("/api/certificates/submit", json={"token": exam["token"][:-3] + "abc", "answers": [0] * 5})
    assert bad.status_code == 400
    assert client.get("/api/certificates/exam/nope").status_code == 404


def test_signed_in_pass_issues_checkable_record_and_withdraw(client):
    a = _signup(client, "learner@example.com")
    b = _signup(client, "other@example.com")
    exam = client.get("/api/certificates/exam/ai", headers=a).json()
    fail = client.post("/api/certificates/submit", headers=a,
                       json={"token": exam["token"], "answers": _answers(client, exam, right=False), "name": "Asha"}).json()
    assert not fail["passed"] and fail["record"] is None and fail["review"][0]["why"]
    exam = client.get("/api/certificates/exam/ai", headers=a).json()
    # an attempt started by one account cannot be submitted by another
    stolen = client.post("/api/certificates/submit", headers=b, json={"token": exam["token"], "answers": _answers(client, exam)})
    assert stolen.status_code == 400
    exam = client.get("/api/certificates/exam/ai", headers=a).json()
    res = client.post("/api/certificates/submit", headers=a,
                      json={"token": exam["token"], "answers": _answers(client, exam), "name": "  Asha   Patel "}).json()
    rec = res["record"]
    assert rec["id"].startswith("AVPU-AIE-") and rec["name"] == "Asha Patel"
    v = client.get(f"/api/certificates/verify/{rec['id'].lower()}").json()
    assert v["status"] == "valid" and v["score"] == 100 and v["title"].startswith("AI Systems")
    assert client.get("/api/certificates/verify/AVPU-AIE-0000000000").json()["status"] == "not_found"
    # a record edited in the database no longer matches its signature
    with client.mod._db() as con:
        con.execute("UPDATE avpu_certificates SET score=55 WHERE id=?", (rec["id"],))
    assert client.get(f"/api/certificates/verify/{rec['id']}").json()["status"] == "altered"
    with client.mod._db() as con:
        con.execute("UPDATE avpu_certificates SET score=100 WHERE id=?", (rec["id"],))
    assert [r["id"] for r in client.get("/api/certificates/mine", headers=a).json()["records"]] == [rec["id"]]
    assert client.get("/api/certificates/mine", headers=b).json()["records"] == []
    assert client.post("/api/certificates/withdraw", headers=b, json={"id": rec["id"]}).status_code == 404
    assert client.post("/api/certificates/withdraw", headers=a, json={"id": rec["id"]}).status_code == 200
    assert client.get(f"/api/certificates/verify/{rec['id']}").json()["status"] == "withdrawn"
