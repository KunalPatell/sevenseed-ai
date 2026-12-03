# -*- coding: utf-8 -*-
"""Rakshak bring-your-own-key URL reputation (rakshak_reputation_router.py), providers mocked."""
import os
import sys

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "sevenseed", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
import rakshak_reputation_router as rr  # noqa: E402


class R:
    def __init__(self, code, data=None):
        self.status_code, self._d = code, data or {}

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("x", request=None, response=None)


def test_reputation_with_user_keys(monkeypatch):
    seen = {}

    def get(url, headers=None, timeout=None):
        seen["vt_key"] = headers["x-apikey"]
        if "bad" in url:
            return R(401)
        if url.endswith(rr.base64.urlsafe_b64encode(b"https://new.example").decode().rstrip("=")):
            return R(404)
        return R(200, {"data": {"attributes": {"last_analysis_stats": {"malicious": 3, "suspicious": 1, "harmless": 50, "undetected": 10},
                                               "last_analysis_date": 1764000000}}})

    def post(url, params=None, json=None, headers=None, data=None, timeout=None):
        if "safebrowsing" in url:
            seen["gsb_key"] = params["key"]
            return R(200, {"matches": [{"threatType": "SOCIAL_ENGINEERING"}]})
        seen["submitted"] = data["url"]
        return R(200, {})

    monkeypatch.setattr(rr.httpx, "get", get)
    monkeypatch.setattr(rr.httpx, "post", post)
    app = FastAPI(); app.include_router(rr.router); c = TestClient(app)

    assert c.post("/api/rakshak/url-reputation", json={"url": "example.com"}).status_code == 400   # no key
    assert c.post("/api/rakshak/url-reputation", headers={"X-VirusTotal-Key": "k"}, json={"url": "javascript:alert(1)"}).status_code == 400
    d = c.post("/api/rakshak/url-reputation", headers={"X-VirusTotal-Key": "vt1", "X-SafeBrowsing-Key": "g1"},
               json={"url": "scam.example/login"}).json()
    assert d["url"] == "https://scam.example/login" and d["virustotal"]["malicious"] == 3
    assert d["safe_browsing"]["listed"] and "dangerous" in d["summary"]
    assert seen["vt_key"] == "vt1" and seen["gsb_key"] == "g1"
    unk = c.post("/api/rakshak/url-reputation", headers={"X-VirusTotal-Key": "vt1"}, json={"url": "https://new.example"}).json()
    assert unk["virustotal"]["status"] == "unknown" and "submitted" not in seen      # nothing shared without asking
    sub = c.post("/api/rakshak/url-reputation", headers={"X-VirusTotal-Key": "vt1"}, json={"url": "https://new.example", "submit": True}).json()
    assert sub["virustotal"]["status"] == "submitted" and seen["submitted"] == "https://new.example"
