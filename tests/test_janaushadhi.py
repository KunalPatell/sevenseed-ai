# -*- coding: utf-8 -*-
"""Jan Aushadhi search over the official PIB list of 2110 PMBJP generics (no prices are ever shown)."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

SEED_BACKEND = Path(__file__).resolve().parent.parent / "apps" / "sevenseed" / "backend"
if str(SEED_BACKEND) in sys.path:
    sys.path.remove(str(SEED_BACKEND))
sys.path.insert(0, str(SEED_BACKEND))

from main import app  # noqa: E402
import janaushadhi_router as ja  # noqa: E402


def test_list_is_the_full_official_annexure():
    assert len(ja._items()) == 2110
    assert all(r["c"].isdigit() and r["n"] for r in ja._items())


def test_search_ranks_plain_tablet_with_matching_strength_first():
    assert ja.search("Paracetamol 650")[0]["drug_code"] == "511"
    assert ja.search("Dolo 650")[0]["drug_code"] == "511"          # brand alias
    assert "Tablets" in ja.search("pan 40")[0]["name"]             # not the injection
    assert ja.search("xyzzy") == []


def test_api_has_source_and_no_prices():
    c = TestClient(app)
    assert c.get("/api/health/janaushadhi", params={"q": "ab"}).status_code == 400
    d = c.get("/api/health/janaushadhi", params={"q": "metformin 500"}).json()
    assert d["total_in_list"] == 2110 and d["source"]["url"].startswith("https://static.pib.gov.in/")
    assert d["results"] and not any("price" in k or "mrp" in k for r in d["results"] for k in r)
