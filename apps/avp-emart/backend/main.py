# -*- coding: utf-8 -*-
"""
AVP Emart — AI Smart Shopping Platform FastAPI backend.
Serves the Next.js static site and price comparator APIs with SQLite storage.
"""
from __future__ import annotations
import os, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from fastapi import Depends, FastAPI, HTTPException, Header, Request
# Above its first use: Depends(require_user) is evaluated at route declaration.
from authdep import require_user

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import config, db
from app.ratelimit import check_rate_limit
import comparator
import agents

try:
    from dotenv import load_dotenv; load_dotenv()
except Exception:
    pass

app = FastAPI(title="AVP Emart — AI Smart Shopping", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS or ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.api_keys import groq_key_var, gemini_key_var, openai_key_var

@app.middleware("http")
async def api_key_override_middleware(request, call_next):
    groq_key_var.set(request.headers.get("x-groq-api-key", ""))
    gemini_key_var.set(request.headers.get("x-gemini-api-key", ""))
    openai_key_var.set(request.headers.get("x-openai-api-key", ""))
    return await call_next(request)

# Initialize SQLite database
db.init()


# ── Request models ────────────────────────────────────────────────────────────
class CompareReq(BaseModel):
    query: str
    n: int | None = 6

class AssistantReq(BaseModel):
    message: str

class AssistantDemoReq(BaseModel):
    message: str

class ReviewReq(BaseModel):
    product: str | None = ""
    reviews_text: str | None = ""
    rating: float | None = 0

class TrendReq(BaseModel):
    query: str
    weeks: int | None = 12

class SpecCompareReq(BaseModel):
    product_a: str
    product_b: str

class WishlistReq(BaseModel):
    title: str
    price: float
    platform: str
    url: str

class AlertReq(BaseModel):
    title: str
    target_price: float
    current_price: float
    platform: str


# ── API ───────────────────────────────────────────────────────────────────────
# Typical standard-delivery times by store (metro India), used only when a live
# listing doesn't state its own delivery estimate.
_TYPICAL_DELIVERY_DAYS = {"Amazon": 2, "Flipkart": 3, "Croma": 3, "Tata CLiQ": 4, "Reliance Digital": 3, "Snapdeal": 5}

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "provider": agents.active_provider(),
        "mode": comparator.mode(),
        "platforms": list(comparator.PLATFORMS.values()),
        "llm_enabled": agents.active_provider() != "offline"
    }

@app.post("/api/compare")
def compare(req: CompareReq):
    data = comparator.compare(req.query, req.n or 6)
    products = data.get("products", [])
    # Google Shopping's "typical price" signal — this query's own past best
    # prices, averaged, so we can flag when today's price is a real drop.
    # Computed before save_search() below, so it never includes this search.
    typical = db.price_typical(req.query, exclude_latest=False)
    mapped = []
    for p in products:
        price = p.get("price", 0)
        vs_typical_pct = None
        if typical and typical["average"] > 0:
            vs_typical_pct = round((typical["average"] - price) / typical["average"] * 100, 1)
        mapped.append({
            "title": p.get("name", ""),
            "price": price,
            "platform": p.get("platform", ""),
            "url": p.get("link", ""),
            "rating": p.get("rating", 0.0),
            "reviews_count": p.get("reviews", 0),
            "in_stock": p.get("in_stock", True),
            # Stable standard-delivery estimate per store (was random.randint(1, 5)
            # on every request, so the same listing changed delivery time on refresh).
            "delivery_days": p.get("delivery_days") or _TYPICAL_DELIVERY_DAYS.get(p.get("platform", ""), 3),
            "best_value_score": p.get("value_score", 0),
            "positioning": p.get("positioning", "Standard"),
            "z_score": p.get("z_score", 0.0),
            "image": p.get("image", ""),
            "category": p.get("category", "gadget"),
            "vs_typical_pct": vs_typical_pct,
        })
    if mapped:
        sorted_results = sorted(mapped, key=lambda x: x.get("price", 9999999))
        best = sorted_results[0]
        db.save_search(req.query, best.get("price", 0), best.get("platform", "Unknown"), mapped)
    return mapped

@app.post("/api/assistant")
def assistant(req: AssistantReq):
    return agents.assistant(req.message)

@app.post("/api/assistant/demo")
def assistant_demo(req: AssistantDemoReq, request: Request):
    # Public, unauthenticated teaser widget on the landing page — stricter limits,
    # cheaper/faster model, no BYOK headers honored (see agents._demo_llm), and
    # deliberately stateless: never touches wishlist/alerts/search history.
    check_rate_limit(request, bucket="assistant_demo", limit=5, window_s=3600, global_limit=200)
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Please enter a product or question.")
    if len(req.message) > 200:
        raise HTTPException(status_code=400, detail="Input too long.")
    return agents.assistant_demo(req.message)

@app.post("/api/reviews")
def reviews(req: ReviewReq):
    res = agents.review_intel(req.product or "", req.reviews_text or "", req.rating or 0)
    verdict = res.get("verdict", "")
    pros = "\n".join(f"- {p}" for p in res.get("pros", []))
    cons = "\n".join(f"- {c}" for c in res.get("cons", []))
    summary = f"### 📊 Review Analysis for {req.product or 'Product'}\n\n**Verdict:** {verdict}\n\n**👍 Pros:**\n{pros}\n\n**👎 Cons:**\n{cons}"
    return {"summary": summary}

@app.post("/api/spec-compare")
def spec_compare(req: SpecCompareReq):
    return agents.spec_compare(req.product_a, req.product_b)

@app.get("/api/recommend")
def recommend(category: str = ""):
    return agents.recommend(category)

@app.post("/api/trend")
def trend(req: TrendReq):
    hist = [h.get("best_price") for h in db.list_price_history(req.query, 60)]
    res = agents.trend(req.query, req.weeks or 12, hist)
    pts = res.get("points", [])
    if not pts:
        return {"trend": None, "message": "No price history recorded for this search yet. Prices are recorded each time a live comparison runs."}
    return {
        "trend": {"falling": "downward", "rising": "upward"}.get(res.get("direction"), "flat"),
        "message": res.get("summary", ""),
        "low": min(pts),
        "high": max(pts),
        "points": pts,
    }

class DetailedSpecReq(BaseModel):
    product_a: str
    product_b: str
    product_c: str | None = None

@app.post("/api/spec-compare/detailed")
def api_spec_compare_detailed(req: DetailedSpecReq):
    # No spec database is connected; specs must come from the maker's page.
    return {"success": False, "compared": [x for x in (req.product_a, req.product_b, req.product_c) if x],
            "specs": [], "message": "Paste specs from the official product pages into Spec Compare: /avp-emart/spec-compare.html"}

@app.get("/api/coupons-cashback")
def api_coupons_cashback(product: str = "Electronics", price: float = 10000):
    return comparator.get_coupons_and_cashback(product, price)

@app.get("/api/deal-insights")
def api_deal_insights(query: str = "laptop"):
    return comparator.deal_insights(query)


# ── Wishlist & Alerts History API ─────────────────────────────────────────────
@app.get("/api/wishlist")
def get_wishlist(limit: int = 50, _user: dict = Depends(require_user)):
    return {"wishlist": db.list_wishlist(limit)}

@app.post("/api/wishlist")
def add_wishlist(req: WishlistReq, _user: dict = Depends(require_user)):
    item_id = db.add_to_wishlist(req.title, req.price, req.platform, req.url)
    return {"success": True, "id": item_id}

@app.delete("/api/wishlist/{item_id}")
def delete_wishlist(item_id: int, _user: dict = Depends(require_user)):
    success = db.delete_wishlist_item(item_id)
    if not success:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"success": True}

@app.get("/api/alerts")
def get_alerts(limit: int = 50, _user: dict = Depends(require_user)):
    return {"alerts": db.list_price_alerts(limit)}

@app.post("/api/alerts")
def add_alert(req: AlertReq, _user: dict = Depends(require_user)):
    alert_id = db.add_price_alert(req.title, req.target_price, req.current_price, req.platform)
    return {"success": True, "id": alert_id}

@app.delete("/api/alerts/{alert_id}")
def delete_alert(alert_id: int, _user: dict = Depends(require_user)):
    success = db.delete_price_alert(alert_id)
    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"success": True}

@app.get("/api/searches")
def get_searches(limit: int = 50, _user: dict = Depends(require_user)):
    return {"searches": db.list_searches(limit)}

@app.get("/api/price-history")
def price_history(query: str = "", limit: int = 20):
    # Real observed history, not the seeded/forecast one from /api/trend — every
    # past best price this app itself recorded for the same search term.
    return {"query": query, "points": db.list_price_history(query, limit)}

@app.get("/api/trending")
def trending(limit: int = 6):
    return {"trending": db.list_trending_queries(limit)}


# ── Static frontend mounting ──────────────────────────────────────────────────
# Enterprise features: auth, AI tools, analytics, export, alerts
from features import router as _feat_router
app.include_router(_feat_router)

if config.STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(config.STATIC_DIR), html=True), name="frontend")
else:
    @app.get("/")
    def _nf():
        return JSONResponse({
            "status": "API running",
            "frontend": "Next.js frontend not built yet. Build with 'npm run build' inside frontend/",
            "docs": "/docs"
        })

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    print(f"[AVP Emart] provider={agents.active_provider()} | mode={comparator.mode()} | db={config.DB_PATH}")
    uvicorn.run(app, host="0.0.0.0", port=port)
