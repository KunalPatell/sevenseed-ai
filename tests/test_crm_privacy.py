# -*- coding: utf-8 -*-
"""The CRM keeps each account's contacts private and needs sign-in."""
import os
import sys
import uuid

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "sevenseed", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from main import app


def _signed_in():
    c = TestClient(app)
    r = c.post("/api/auth/register", json={"email": f"crmp-{uuid.uuid4().hex[:8]}@example.com",
                                           "password": "Str0ng-pass-123", "full_name": "T"})
    assert r.status_code == 200, r.text
    return c


def test_anonymous_calls_are_refused():
    anon = TestClient(app)
    for path in ["/api/crm/dashboard", "/api/crm/contacts", "/api/crm/export/contacts"]:
        assert anon.get(path).status_code == 401, path
    assert anon.post("/api/crm/contacts", json={"first_name": "A", "email": "a@x.in"}).status_code == 401


def test_two_accounts_can_hold_the_same_email_and_never_see_each_other():
    a, b = _signed_in(), _signed_in()
    email = f"shared-{uuid.uuid4().hex[:6]}@example.com"
    ra = a.post("/api/crm/contacts", json={"first_name": "Asha", "email": email})
    rb = b.post("/api/crm/contacts", json={"first_name": "Bina", "email": email})
    assert ra.status_code == 200 and rb.status_code == 200, (ra.text, rb.text)
    assert ra.json()["id"] != rb.json()["id"]
    a_list = [x["first_name"] for x in a.get("/api/crm/contacts?q=" + email).json()]
    b_list = [x["first_name"] for x in b.get("/api/crm/contacts?q=" + email).json()]
    assert a_list == ["Asha"] and b_list == ["Bina"]
    assert b.get("/api/crm/contacts/" + ra.json()["id"]).status_code == 404
    assert b.delete("/api/crm/contacts/" + ra.json()["id"]).json()["deleted"] is False
