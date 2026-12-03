# -*- coding: utf-8 -*-
"""
Unit tests for apps/avp-emart/backend/comparator.py
Tests: _seed determinism, store links, no invented prices offline,
       _score scoring algorithm, compare() full flow, forecast_trend(),
       deal_insights(), edge cases.
"""
from __future__ import annotations
import sys, os
import pytest

BACKEND = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "avp-emart", "backend")
sys.path.insert(0, BACKEND)

import comparator


# ─────────────────────────────────────────────────────────────────────────────
# SEED & SAMPLE DETERMINISM
# ─────────────────────────────────────────────────────────────────────────────
class TestSeedAndSample:
    def test_seed_is_deterministic(self):
        s1 = comparator._seed("iPhone 15")
        s2 = comparator._seed("iPhone 15")
        assert s1 == s2

    def test_seed_differs_for_different_queries(self):
        assert comparator._seed("iPhone") != comparator._seed("Samsung")

    def test_seed_case_insensitive(self):
        assert comparator._seed("iPhone") == comparator._seed("iphone")

    def test_store_links_cover_every_platform(self):
        links = comparator.store_links("usb cable")
        assert len(links) == len(comparator.PLATFORMS)
        assert all("usb%20cable" in l["url"] for l in links)

    def test_no_invented_sample_generator(self):
        assert not hasattr(comparator, "_sample")
        assert not hasattr(comparator, "_base_price")


LIVE = [
    {"name": "A", "site": "amazon.in", "platform": "Amazon", "price": 10000, "rating": 4.5, "reviews": 1000, "link": "#", "in_stock": True},
    {"name": "B", "site": "flipkart.com", "platform": "Flipkart", "price": 15000, "rating": 4.0, "reviews": 500, "link": "#", "in_stock": True},
    {"name": "C", "site": "snapdeal.com", "platform": "Snapdeal", "price": 8000, "rating": 3.8, "reviews": 200, "link": "#", "in_stock": True},
    {"name": "D", "site": "croma.com", "platform": "Croma", "price": 12000, "rating": 4.7, "reviews": 90, "link": "#", "in_stock": True},
]


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setattr(comparator, "_fetch_serpapi", lambda q, n: [dict(p) for p in LIVE])


# ─────────────────────────────────────────────────────────────────────────────
# SCORING ALGORITHM
# ─────────────────────────────────────────────────────────────────────────────
class TestScoring:
    def _make_products(self):
        return [
            {"name": "A", "price": 10000, "rating": 4.5, "reviews": 1000, "platform": "Amazon"},
            {"name": "B", "price": 15000, "rating": 4.0, "reviews": 500,  "platform": "Flipkart"},
            {"name": "C", "price": 8000,  "rating": 3.8, "reviews": 200,  "platform": "Snapdeal"},
        ]

    def test_score_adds_value_score(self):
        prods = self._make_products()
        scored = comparator._score(prods)
        for p in scored:
            assert "value_score" in p
            assert 0.0 <= p["value_score"] <= 100.0

    def test_score_adds_z_score(self):
        prods = self._make_products()
        scored = comparator._score(prods)
        for p in scored:
            assert "z_score" in p

    def test_score_adds_positioning(self):
        prods = self._make_products()
        scored = comparator._score(prods)
        for p in scored:
            assert p["positioning"] in ("Competitive", "Standard", "Premium")

    def test_score_first_item_is_best_value(self):
        prods = self._make_products()
        scored = comparator._score(prods)
        assert scored[0].get("best_value") is True

    def test_score_empty_list_returns_empty(self):
        assert comparator._score([]) == []

    def test_score_all_zero_prices_skipped(self):
        """_score filters out price=0 items from scoring (returns empty for all-zero input)."""
        prods = [{"name": "Free", "price": 0, "rating": 5.0, "reviews": 100, "platform": "Amazon"}]
        result = comparator._score(prods)
        # _score filters products where price>0 before scoring; price=0 products are excluded
        # from scoring but may still be returned in the list — verify value_score is absent or 0
        for p in result:
            # If price is 0, value_score should not be set (or scored as 0)
            assert p.get("value_score", 0) == 0 or p["price"] > 0


# ─────────────────────────────────────────────────────────────────────────────
# COMPARE FUNCTION
# ─────────────────────────────────────────────────────────────────────────────
class TestCompare:
    def test_compare_offline_shows_no_prices(self, monkeypatch):
        monkeypatch.delenv("SERPAPI_KEY", raising=False)
        result = comparator.compare("laptop", 4)
        assert result["products"] == []
        assert result["best"] is None
        assert result["mode"] == "no live data"
        assert len(result["store_links"]) == len(comparator.PLATFORMS)

    def test_compare_live_listings(self, live):
        result = comparator.compare("laptop", 4)
        assert len(result["products"]) == 4
        assert result["best"] is not None

    def test_compare_empty_query_returns_empty(self):
        result = comparator.compare("")
        assert result["products"] == []

    def test_compare_whitespace_query_returns_empty(self):
        result = comparator.compare("   ")
        assert result["products"] == []

    def test_compare_returns_cheapest(self, live):
        result = comparator.compare("watch", 4)
        assert result["cheapest"]["price"] == min(p["price"] for p in result["products"])

    def test_compare_returns_top_rated(self, live):
        result = comparator.compare("speaker", 4)
        assert result["top_rated"]["rating"] == max(p["rating"] for p in result["products"])


# ─────────────────────────────────────────────────────────────────────────────
# NUM PARSER
# ─────────────────────────────────────────────────────────────────────────────
class TestNumParser:
    def test_parse_rupee_price(self):
        assert comparator._num("₹79,999") == 79999

    def test_parse_plain_number(self):
        assert comparator._num("12000") == 12000

    def test_parse_comma_separated(self):
        assert comparator._num("1,45,000") == 145000

    def test_parse_empty_string(self):
        assert comparator._num("") == 0

    def test_parse_no_digits(self):
        assert comparator._num("Free") == 0


# ─────────────────────────────────────────────────────────────────────────────
# FORECAST TREND
# ─────────────────────────────────────────────────────────────────────────────
class TestForecastTrend:
    def test_forecast_needs_real_history(self):
        result = comparator.forecast_trend("laptop", 80000)
        assert result["success"] is False

    def test_forecast_from_history(self):
        result = comparator.forecast_trend("laptop", 76000, [82000, 81000, 79500, 78000])
        assert result["success"] is True
        assert result["trend"] == "falling"
        assert 0.0 <= result["confidence_score"] <= 100.0
        assert len(result["history"]) == 5

    def test_forecast_zero_price_returns_error(self):
        assert comparator.forecast_trend("laptop", 0)["success"] is False

    def test_forecast_negative_price_returns_error(self):
        assert comparator.forecast_trend("laptop", -100)["success"] is False


# ─────────────────────────────────────────────────────────────────────────────
# DEAL INSIGHTS
# ─────────────────────────────────────────────────────────────────────────────
class TestDealInsights:
    def test_deal_insights_valid(self, live):
        result = comparator.deal_insights("headphones", 6)
        assert result["success"] is True
        for k in ("insights", "savings", "deal_quality", "per_site_best"):
            assert k in result
        assert result["savings"]["amount"] >= 0

    def test_deal_insights_offline_has_no_listings(self, monkeypatch):
        monkeypatch.delenv("SERPAPI_KEY", raising=False)
        result = comparator.deal_insights("phone", 6)
        assert result["success"] is False
        assert "mode" in result

    def test_deal_insights_empty_query(self):
        assert comparator.deal_insights("")["success"] is False


# ─────────────────────────────────────────────────────────────────────────────
# PLATFORMS
# ─────────────────────────────────────────────────────────────────────────────
class TestPlatforms:
    def test_platforms_dict_not_empty(self):
        assert len(comparator.PLATFORMS) > 0

    def test_all_platform_labels_are_strings(self):
        for k, v in comparator.PLATFORMS.items():
            assert isinstance(k, str)
            assert isinstance(v, str)

    def test_mode_offline_default(self, monkeypatch):
        monkeypatch.delenv("SERPAPI_KEY", raising=False)
        assert comparator.mode() == "no live data"
