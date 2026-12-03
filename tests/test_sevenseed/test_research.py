# -*- coding: utf-8 -*-
"""Research assistant (research_router.py): sources, cited answers, BYOK search, no-AI fallback."""
import os
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "sevenseed", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
import llm_gateway  # noqa: E402
import research_router as rr  # noqa: E402

SRC = [{"title": "Calvin cycle", "url": "https://en.wikipedia.org/wiki/Calvin_cycle", "text": "The Calvin cycle fixes CO2 using RuBisCO."},
       {"title": "Photosynthesis", "url": "https://en.wikipedia.org/wiki/Photosynthesis", "text": "Plants convert light to chemical energy."}]


def _client():
    app = FastAPI(); app.include_router(rr.router); return TestClient(app)


def test_cited_answer_from_wikipedia(monkeypatch):
    monkeypatch.setattr(rr, "_wikipedia", lambda q, n, lang: [dict(s) for s in SRC])
    got = {}

    def fake(request, messages, temperature=0.5, max_tokens=None):
        got["prompt"] = messages[1]["content"]
        return {"text": "Carbon is fixed by RuBisCO [1]. Also [9].", "provider": "groq"}
    monkeypatch.setattr(llm_gateway, "try_complete", fake)
    d = _client().post("/api/research", json={"query": "How is carbon fixed?"}).json()
    assert d["engine"] == "Wikipedia" and [s["n"] for s in d["sources"]] == [1, 2]
    assert d["cited"] == [1] and "[1] Calvin cycle" in got["prompt"]          # out-of-range [9] ignored
    assert _client().post("/api/research", json={"query": "a"}).status_code == 400


def test_no_ai_returns_sources_and_byok_search(monkeypatch):
    monkeypatch.setattr(llm_gateway, "try_complete", lambda *a, **k: None)
    seen = {}

    def brave(q, n, key):
        seen["key"] = key
        return [{"title": "Page", "url": "https://example.org/a", "text": "short"}]
    monkeypatch.setattr(rr, "_brave", brave)
    monkeypatch.setattr(rr, "_read_page", lambda url: "a much longer page text about the topic")
    d = _client().post("/api/research", headers={"X-Brave-Key": "bk"}, json={"query": "topic question"}).json()
    assert seen["key"] == "bk" and d["engine"].startswith("Brave") and d["answer"] == ""
    assert "longer page" in d["sources"][0]["snippet"] and "No AI key" in d["message"]


def test_private_addresses_are_not_read():
    assert rr._public("http://127.0.0.1:8000/") is False
    assert rr._public("file:///etc/passwd") is False
    assert rr._read_page("http://localhost/") == ""
