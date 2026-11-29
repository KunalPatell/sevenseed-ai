# -*- coding: utf-8 -*-
"""Account sync (sync_router.py): per-user, newest change wins, visitors refused."""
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
    from db import models  # noqa: F401  (registers the tables)
    hubdb.Base.metadata.create_all(bind=engine)
    from auth import auth_router
    import sync_router
    importlib.reload(sync_router)
    app = FastAPI()
    app.dependency_overrides[hubdb.get_db] = lambda: hubdb.SessionLocal()
    app.include_router(auth_router.router)
    app.include_router(sync_router.router)
    return TestClient(app)


def _signup(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": "longpass123"})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_sync_is_per_user_and_newest_wins(client):
    a = _signup(client, "a@example.com")
    b = _signup(client, "b@example.com")
    client.cookies.clear()
    assert client.get("/api/platform/sync/avpu").status_code == 401
    assert client.put("/api/platform/sync/avpu", headers=a, json={"items": {"avpu_x": {"v": "new", "t": 200}}}).json()["saved"] == 1
    assert client.put("/api/platform/sync/avpu", headers=a, json={"items": {"avpu_x": {"v": "old", "t": 100}}}).json()["saved"] == 0
    assert client.get("/api/platform/sync/avpu", headers=a).json()["items"]["avpu_x"] == {"v": "new", "t": 200}
    assert client.get("/api/platform/sync/avpu", headers=b).json()["items"] == {}
    assert client.put("/api/platform/sync/BAD NS", headers=a, json={"items": {}}).status_code in (400, 404)
