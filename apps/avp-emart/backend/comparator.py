# -*- coding: utf-8 -*-
"""
AVP Emart — price comparison engine.

Ports the price-com scoring model (price 40% / rating 40% / reviews 20%) and
compares a product across Amazon, Flipkart, Reliance Digital and Snapdeal.

  • LIVE mode: set SERPAPI_KEY to pull real listings via SerpAPI.
  • OFFLINE mode (default): deterministic, realistic sample listings per query,
    so the app is fully functional with no keys.
"""

from __future__ import annotations
import os
import hashlib
import urllib.parse
from typing import List, Dict, Any

PLATFORMS = {
    "amazon.in": "Amazon",
    "flipkart.com": "Flipkart",
    "croma.com": "Croma",
    "tatacliq.com": "Tata CLiQ",
    "reliancedigital.in": "Reliance Digital",
    "snapdeal.com": "Snapdeal",
}
_BUY = {
    "amazon.in": "https://www.amazon.in/s?k=",
    "flipkart.com": "https://www.flipkart.com/search?q=",
    "croma.com": "https://www.croma.com/searchB?q=",
    "tatacliq.com": "https://www.tatacliq.com/search/?searchCategory=all&text=",
    "reliancedigital.in": "https://www.reliancedigital.in/search?q=",
    "snapdeal.com": "https://www.snapdeal.com/search?keyword=",
}

def _seed(q: str) -> int:
    return int(hashlib.md5(q.lower().strip().encode()).hexdigest(), 16) % (2 ** 32)


# Coarse category tag for the frontend's fallback product-tile icon when no
# real thumbnail is available (offline sample mode, or a SerpAPI item with no
# image). Independent of the price buckets above — this groups by what the
# product visually *is*, not what it costs.
_CATEGORIES = [
    (["phone", "mobile", "smartphone", "iphone", "galaxy", "oneplus", "pixel",
      "redmi", "poco", "vivo", "oppo", "realme", "moto g", "nokia"], "phone"),
    (["laptop", "macbook", "notebook", "chromebook", "thinkpad", "ideapad",
      "vivobook", "zenbook", "inspiron", "pavilion", "spectre"], "laptop"),
    (["tablet", "ipad"], "tablet"),
    (["tv", "television", "oled", "led tv", "qled", "smart tv"], "tv"),
    (["watch", "smartwatch", "fitness band"], "watch"),
    (["earbud", "headphone", "speaker", "earphone", "airpods", "buds", "soundbar"], "audio"),
    (["camera"], "camera"),
    (["console", "gaming", "playstation", "xbox", "ps5", "ps4", "nintendo"], "gaming"),
    (["refrigerator", "washing", "microwave", "air conditioner", " ac ", "vacuum", "mixer", "fridge"], "appliance"),
]


def _category(query: str) -> str:
    ql = f" {query.lower()} "
    for kws, cat in _CATEGORIES:
        if any(k in ql for k in kws):
            return cat
    return "gadget"


def store_links(query: str) -> List[Dict[str, str]]:
    """Real search links on each store. Used when no live price source is configured."""
    q = urllib.parse.quote((query or "").strip())
    return [{"store": PLATFORMS[site], "url": _BUY[site] + q} for site in PLATFORMS]


def _fetch_serpapi_site(query: str, n: int, key: str, site: str, label: str) -> List[Dict[str, Any]]:
    import requests
    out = []
    try:
        r = requests.get("https://serpapi.com/search", params={
            "engine": "google", "q": f"{query} site:{site}",
            "num": n, "api_key": key,
        }, timeout=5)
        data = r.json()
        for item in (data.get("shopping_results") or data.get("organic_results") or [])[:n]:
            price = _num(str(item.get("price", "")))
            rich = (item.get("rich_snippet", {}) or {}).get("top", {}).get("detected_extensions", {})
            out.append({
                "name": item.get("title", query)[:80], "site": site, "platform": label,
                "price": price or 0,
                "rating": float(item.get("rating", rich.get("rating", 0)) or 0),
                "reviews": int(item.get("reviews", rich.get("reviews", 0)) or 0),
                "link": item.get("link", _BUY[site] + urllib.parse.quote(query)),
                "in_stock": True,
                "image": item.get("thumbnail", ""), "category": _category(query),
            })
    except Exception as e:
        print(f"[comparator] SerpAPI error ({site}): {e}")
    return out


def _fetch_serpapi(query: str, n: int) -> List[Dict[str, Any]]:
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if not key:
        return []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    out: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=len(PLATFORMS)) as pool:
        futures = [pool.submit(_fetch_serpapi_site, query, n, key, site, label)
                   for site, label in PLATFORMS.items()]
        for f in as_completed(futures, timeout=8):
            try:
                out.extend(f.result())
            except Exception as e:
                print(f"[comparator] SerpAPI worker error: {e}")
    return [p for p in out if p["price"] > 0]


def _num(s: str) -> int:
    import re
    m = re.findall(r"[\d,]+", s.replace("₹", ""))
    return int(m[0].replace(",", "")) if m else 0


import math

def _score(products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    priced = [p for p in products if p["price"] > 0]
    if not priced:
        return products
    max_price = max(p["price"] for p in priced)
    max_rev = max(p["reviews"] for p in priced) or 1
    
    # Calculate pricing positioning stats
    prices = [p["price"] for p in priced]
    if len(prices) > 1:
        mean_price = sum(prices) / len(prices)
        variance = sum((x - mean_price) ** 2 for x in prices) / len(prices)
        std_dev = math.sqrt(variance) or 1.0
    else:
        mean_price = prices[0] if prices else 0
        std_dev = 1.0

    for p in priced:
        price_score = (max_price - p["price"]) / max_price if max_price else 0
        rating_score = p["rating"] / 5.0
        review_score = p["reviews"] / max_rev
        final = 0.4 * price_score + 0.4 * rating_score + 0.2 * review_score
        p["value_score"] = round(final * 100, 1)
        p["price_score"] = round(price_score * 100, 1)
        
        # Calculate Z-score
        z = (p["price"] - mean_price) / std_dev
        p["z_score"] = round(z, 2)
        if z < -0.4:
            p["positioning"] = "Competitive"
        elif z > 0.4:
            p["positioning"] = "Premium"
        else:
            p["positioning"] = "Standard"

    priced.sort(key=lambda x: x["value_score"], reverse=True)
    if priced:
        priced[0]["best_value"] = True
    return priced


def forecast_trend(query: str, current_price: float, history: List[float] | None = None) -> Dict[str, Any]:
    """
    Fit a straight-line trend to real price observations (oldest first) and project
    4 steps ahead. Without at least 4 observed prices there is nothing honest to
    forecast, so it says so instead of inventing a history.
    """
    if not current_price or current_price <= 0:
        return {"success": False, "error": "No current price to forecast from."}
    obs = [float(x) for x in (history or []) if x and float(x) > 0]
    if len(obs) < 4:
        return {"success": False, "query": query,
                "error": "Not enough price history yet. Record the price at least 4 times to see a trend."}
    ys = obs + [float(current_price)]
    xs = list(range(1, len(ys) + 1))
    n_pts = len(xs)
    mean_x, mean_y = sum(xs) / n_pts, sum(ys) / n_pts
    ss_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    ss_xx = sum((x - mean_x) ** 2 for x in xs) or 1.0
    slope = ss_xy / ss_xx
    intercept = mean_y - slope * mean_x
    ss_tot = sum((y - mean_y) ** 2 for y in ys) or 1.0
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r_squared = max(0.0, 1 - ss_res / ss_tot)
    predicted_price = max(1.0, slope * (xs[-1] + 4) + intercept)
    change_percent = round((predicted_price - current_price) / current_price * 100, 1)
    trend = "falling" if change_percent <= -2 else "rising" if change_percent >= 2 else "stable"
    advice = {"falling": "Your recorded prices are trending down. Waiting may pay off, but nothing is guaranteed.",
              "rising": "Your recorded prices are trending up.",
              "stable": "Your recorded prices are roughly flat."}[trend]
    return {
        "success": True, "query": query, "current_price": round(float(current_price), 2),
        "predicted_price_4w": round(predicted_price, 2), "change_percent": change_percent,
        "trend": trend, "advice": advice, "confidence_score": round(r_squared * 100, 1),
        "history": [{"step": x, "price": round(y, 2)} for x, y in zip(xs, ys)],
    }


def compare(query: str, n: int = 6) -> Dict[str, Any]:
    query = (query or "").strip()
    if not query:
        return {"query": query, "products": [], "best": None, "mode": mode()}
    products = _fetch_serpapi(query, n)
    if not products:
        return {"query": query, "products": [], "best": None, "cheapest": None, "top_rated": None,
                "count": 0, "mode": mode(), "store_links": store_links(query),
                "message": "No live price source is connected, so no prices are shown. Search the stores directly."}
    products = _score(products)
    best = products[0] if products else None
    cheapest = min(products, key=lambda p: p["price"]) if products else None
    top_rated = max(products, key=lambda p: p["rating"]) if products else None
    return {
        "query": query, "products": products, "best": best,
        "cheapest": cheapest, "top_rated": top_rated,
        "count": len(products), "mode": mode(),
    }


def mode() -> str:
    return "live (SerpAPI)" if os.environ.get("SERPAPI_KEY", "").strip() else "no live data"


def deal_insights(query: str, n: int = 8) -> Dict[str, Any]:
    """
    Consolidated deal analytics — ported from price-com's Streamlit insight cards,
    savings calculator, per-site-best table, and deal-quality gauge (app.py:
    show_insights/show_savings/show_per_site_best/deal_quality_gauge), rebuilt as
    plain JSON instead of Plotly figures so any frontend can render it.
    """
    result = compare(query, n)
    products = [p for p in result.get("products", []) if p.get("price", 0) > 0]
    if not products:
        return {"success": False, "error": f"No priced listings found for '{query}'.", "mode": mode()}

    cheapest = min(products, key=lambda p: p["price"])
    best_rated = max(products, key=lambda p: p["rating"])
    most_reviewed = max(products, key=lambda p: p["reviews"])
    best_score = max(products, key=lambda p: p["value_score"])

    max_p = max(p["price"] for p in products)
    min_p = min(p["price"] for p in products)
    savings_amount = max_p - min_p
    savings_percent = round((savings_amount / max_p) * 100, 1) if max_p else 0.0

    per_site: Dict[str, Dict[str, Any]] = {}
    for p in products:
        site = p["platform"]
        if site not in per_site or p["value_score"] > per_site[site]["value_score"]:
            per_site[site] = p

    avg_score = sum(p["value_score"] for p in products) / len(products)
    if avg_score >= 70:
        gauge_label, gauge_color = "Excellent Deals!", "green"
    elif avg_score >= 50:
        gauge_label, gauge_color = "Good Deals", "blue"
    elif avg_score >= 35:
        gauge_label, gauge_color = "Fair Deals", "amber"
    else:
        gauge_label, gauge_color = "Poor Deals", "red"

    return {
        "success": True, "query": query, "mode": mode(), "count": len(products),
        "insights": {
            "cheapest": {"name": cheapest["name"], "price": cheapest["price"], "site": cheapest["platform"]},
            "best_rated": {"name": best_rated["name"], "rating": best_rated["rating"], "site": best_rated["platform"]},
            "most_reviewed": {"name": most_reviewed["name"], "reviews": most_reviewed["reviews"], "site": most_reviewed["platform"]},
            "best_value": {"name": best_score["name"], "value_score": best_score["value_score"], "site": best_score["platform"]},
        },
        "savings": {"amount": round(savings_amount, 2), "percent": savings_percent,
                    "cheapest_site": cheapest["platform"], "most_expensive_price": round(max_p, 2)},
        "per_site_best": {site: {"name": p["name"], "price": p["price"], "value_score": p["value_score"]}
                           for site, p in per_site.items()},
        "deal_quality": {"score": round(avg_score, 1), "label": gauge_label, "color": gauge_color},
    }


# ── Offers ───────────────────────────────────────────────────────────────────
def get_coupons_and_cashback(product_name: str, price: float) -> Dict[str, Any]:
    """No coupon or bank-offer feed is connected, so none are listed."""
    return {
        "product": product_name, "original_price": float(price or 0),
        "bank_offers": [], "coupons": [], "best_bank_offer": None, "best_coupon": None,
        "total_savings": 0, "net_effective_price": float(price or 0),
        "message": "No offer feed is connected. Enter the offers shown on the store page in the Offer Stacker: /avp-emart/coupon-tester.html",
    }
