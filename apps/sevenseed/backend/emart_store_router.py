# -*- coding: utf-8 -*-
"""AVP Emart store: a real catalogue, cart checkout, orders, tracking, reviews and a seller desk.

Nothing here is invented: the catalogue is empty until the store team adds
products on /avp-emart/seller.html, and reviews come only from signed-in
shoppers (marked "verified purchase" when they have a delivered order with
that product).

Payments: cash on delivery always; UPI when EMART_UPI_ID is set (the shopper
pays with any UPI app, then enters the transaction reference; the team marks
it paid after checking). Shipping: EMART_SHIPPING_INR (default 49), free from
EMART_FREE_SHIPPING_OVER (default 499). Operators: SEVENSEED_ADMIN_EMAILS or
EMART_STAFF_EMAILS, or X-Admin-Key.

Coupons: the team creates them on the seller desk (percent or flat, minimum order, cap,
dates, use limit); a shopper applies one in the cart and the price is re-checked on the server.
Returns: within EMART_RETURN_DAYS (default 7) of delivery a shopper asks for a return with a
reason; the team approves or rejects it and, once the item is back, marks it refunded (restocks).
"""
from __future__ import annotations

import base64
import json
import os
import re
from typing import Optional
from urllib.parse import quote, urlencode

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

import venture_common as vc
from app.ratelimit import check_rate_limit
from sevenseed_common import store

router = APIRouter(prefix="/api/emart/store", tags=["emart-store"])
STAFF_ENV = "EMART_STAFF_EMAILS"
ORDER_FLOW = ("placed", "confirmed", "packed", "shipped", "out_for_delivery", "delivered")
ORDER_STATUSES = ORDER_FLOW + ("cancelled", "returned")
LABEL = {"placed": "Order placed", "confirmed": "Confirmed", "packed": "Packed", "shipped": "Shipped",
         "out_for_delivery": "Out for delivery", "delivered": "Delivered", "cancelled": "Cancelled", "returned": "Returned"}
PAY_STATUS = ("pending", "claimed", "paid", "refunded")
MAX_IMAGES = 5
_ready: set = set()


def _path() -> str:
    import automusk_router
    return automusk_router.DB_PATH


def _c():
    path = _path()
    con = store.connect("emart", path)
    if path not in _ready:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS store_products(
                id TEXT PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, brand TEXT DEFAULT '',
                category TEXT DEFAULT '', description TEXT DEFAULT '', highlights TEXT DEFAULT '[]',
                specs TEXT DEFAULT '{}', price REAL NOT NULL, mrp REAL DEFAULT 0, stock INTEGER DEFAULT 0,
                n_images INTEGER DEFAULT 0, tags TEXT DEFAULT '', active INTEGER DEFAULT 1,
                sold INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS store_images(
                product_id TEXT NOT NULL, n INTEGER NOT NULL, mime TEXT, data TEXT, PRIMARY KEY(product_id, n))""")
            con.execute("""CREATE TABLE IF NOT EXISTS store_orders(
                id TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL, owner_uid TEXT DEFAULT '', name TEXT, phone TEXT,
                email TEXT DEFAULT '', address TEXT, city TEXT, state TEXT DEFAULT '', pincode TEXT,
                items TEXT NOT NULL, subtotal REAL, shipping REAL, total REAL, payment_method TEXT,
                payment_ref TEXT DEFAULT '', payment_status TEXT DEFAULT 'pending', status TEXT DEFAULT 'placed',
                courier TEXT DEFAULT '', tracking_no TEXT DEFAULT '', note TEXT DEFAULT '', staff_note TEXT DEFAULT '',
                history TEXT DEFAULT '[]', created_at TEXT, updated_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS store_reviews(
                id INTEGER PRIMARY KEY AUTOINCREMENT, product_id TEXT NOT NULL, owner_uid TEXT NOT NULL,
                name TEXT, rating INTEGER NOT NULL, text TEXT DEFAULT '', verified INTEGER DEFAULT 0, created_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS store_coupons(
                code TEXT PRIMARY KEY, kind TEXT NOT NULL, value REAL NOT NULL, min_order REAL DEFAULT 0,
                max_discount REAL DEFAULT 0, starts TEXT DEFAULT '', ends TEXT DEFAULT '', uses_limit INTEGER DEFAULT 0,
                used INTEGER DEFAULT 0, active INTEGER DEFAULT 1, note TEXT DEFAULT '', created_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS store_order_coupons(
                order_id TEXT PRIMARY KEY, code TEXT NOT NULL, discount REAL NOT NULL)""")
            con.execute("""CREATE TABLE IF NOT EXISTS store_returns(
                order_id TEXT PRIMARY KEY, code TEXT NOT NULL, reason TEXT, details TEXT DEFAULT '',
                status TEXT DEFAULT 'requested', staff_note TEXT DEFAULT '', created_at TEXT, updated_at TEXT)""")
        _ready.add(path)
        con = store.connect("emart", path)
    return con


def _settings() -> dict:
    ship = float(os.environ.get("EMART_SHIPPING_INR", "49") or 0)
    free = float(os.environ.get("EMART_FREE_SHIPPING_OVER", "499") or 0)
    upi = os.environ.get("EMART_UPI_ID", "").strip()
    return {"shipping_inr": ship, "free_shipping_over": free, "upi": bool(upi),
            "payment_methods": ["cod"] + (["upi"] if upi else []),
            "store_name": os.environ.get("EMART_STORE_NAME", "AVP Emart"), "return_days": _return_days()}


def _return_days() -> int:
    try:
        return max(0, int(os.environ.get("EMART_RETURN_DAYS", "7") or 0))
    except ValueError:
        return 7


@router.get("/settings")
def settings(request: Request):
    return {**_settings(), "is_staff": vc.is_staff(request, STAFF_ENV)}


# ── catalogue ─────────────────────────────────────────────────────────────────
def _product(con, r, *, full: bool = False) -> dict:
    d = dict(r)
    d["highlights"] = json.loads(d.get("highlights") or "[]")
    d["specs"] = json.loads(d.get("specs") or "{}")
    d["images"] = [f"/api/emart/store/img/{d['id']}/{i}?v={d['updated_at']}" for i in range(d["n_images"])]
    d["discount_pct"] = int(round(100 * (1 - d["price"] / d["mrp"]))) if d["mrp"] and d["mrp"] > d["price"] else 0
    d["in_stock"] = d["stock"] > 0
    agg = con.execute("SELECT COUNT(*) AS n, AVG(rating) AS a FROM store_reviews WHERE product_id=?", (d["id"],)).fetchone()
    d["reviews"] = {"count": agg["n"] or 0, "average": round(float(agg["a"]), 1) if agg["a"] else None}
    if not full:
        d.pop("specs", None)
        d["description"] = d["description"][:220]
    return d


@router.get("/products")
def products(request: Request, q: str = "", category: str = "", sort: str = "new", min_price: float = 0, max_price: float = 0,
             in_stock: bool = False, limit: int = 60, offset: int = 0, include_hidden: bool = False):
    where, args = [], []
    if not (include_hidden and vc.is_staff(request, STAFF_ENV)):
        where.append("active=1")
    for word in [w for w in re.split(r"\s+", q.strip().lower()) if w][:6]:
        where.append("(LOWER(title) LIKE ? OR LOWER(brand) LIKE ? OR LOWER(tags) LIKE ? OR LOWER(category) LIKE ?)")
        args += [f"%{word}%"] * 4
    if category:
        where.append("category=?")
        args.append(category)
    if min_price:
        where.append("price>=?")
        args.append(min_price)
    if max_price:
        where.append("price<=?")
        args.append(max_price)
    if in_stock:
        where.append("stock>0")
    order = {"new": "created_at DESC", "price_asc": "price ASC", "price_desc": "price DESC",
             "popular": "sold DESC, created_at DESC", "discount": "(CASE WHEN mrp>0 THEN 1-price/mrp ELSE 0 END) DESC"}.get(sort, "created_at DESC")
    sql = "SELECT * FROM store_products" + (" WHERE " + " AND ".join(where) if where else "")
    with _c() as con:
        total = con.execute(sql.replace("SELECT *", "SELECT COUNT(*) AS n", 1), args).fetchone()["n"]
        rows = con.execute(f"{sql} ORDER BY {order} LIMIT ? OFFSET ?", (*args, max(1, min(limit, 120)), max(0, offset))).fetchall()
        return {"products": [_product(con, r) for r in rows], "total": total}


@router.get("/categories")
def categories():
    with _c() as con:
        rows = con.execute("SELECT category, COUNT(*) AS n FROM store_products WHERE active=1 AND category<>'' "
                           "GROUP BY category ORDER BY n DESC").fetchall()
    return {"categories": [{"name": r["category"], "count": r["n"]} for r in rows]}


@router.get("/products/{slug}")
def product(slug: str):
    with _c() as con:
        r = con.execute("SELECT * FROM store_products WHERE (slug=? OR id=?) AND active=1", (slug, slug)).fetchone()
        if not r:
            raise HTTPException(404, "Product not found")
        d = _product(con, r, full=True)
        d["review_list"] = [dict(x) for x in con.execute(
            "SELECT name, rating, text, verified, created_at FROM store_reviews WHERE product_id=? ORDER BY id DESC LIMIT 50",
            (r["id"],)).fetchall()]
        d["related"] = [_product(con, x) for x in con.execute(
            "SELECT * FROM store_products WHERE active=1 AND category=? AND id<>? ORDER BY sold DESC LIMIT 4",
            (r["category"], r["id"])).fetchall()]
    return d


@router.get("/img/{pid}/{n}")
def image(pid: str, n: int):
    with _c() as con:
        r = con.execute("SELECT mime, data FROM store_images WHERE product_id=? AND n=?", (pid, n)).fetchone()
    if not r:
        raise HTTPException(404, "No image")
    return Response(base64.b64decode(r["data"]), media_type=r["mime"],
                    headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"})


# ── seller desk: products ─────────────────────────────────────────────────────
class ProductIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    brand: str = Field(default="", max_length=60)
    category: str = Field(default="", max_length=60)
    description: str = Field(default="", max_length=5000)
    highlights: list[str] = Field(default_factory=list)
    specs: dict[str, str] = Field(default_factory=dict)
    price: float = Field(gt=0, le=10_000_000)
    mrp: float = Field(default=0, ge=0, le=10_000_000)
    stock: int = Field(default=0, ge=0, le=1_000_000)
    tags: str = Field(default="", max_length=300)
    active: bool = True
    images: Optional[list[str]] = None  # data URLs; None keeps the current images


def _slug(title: str, pid: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "item"
    return f"{base}-{pid[:6]}"


def _save_images(con, pid: str, images: list[str]) -> int:
    imgs = vc.check_photos(images, MAX_IMAGES, 800_000)
    con.execute("DELETE FROM store_images WHERE product_id=?", (pid,))
    for i, p in enumerate(imgs):
        m = vc.DATA_URL.match(p)
        con.execute("INSERT INTO store_images(product_id,n,mime,data) VALUES(?,?,?,?)", (pid, i, m.group(1), m.group(2)))
    return len(imgs)


def _clean_product(p: ProductIn) -> tuple:
    if p.mrp and p.mrp < p.price:
        raise HTTPException(400, "MRP cannot be lower than the selling price.")
    hl = [vc.clean(h, 200) for h in p.highlights if vc.clean(h)][:10]
    specs = {vc.clean(k, 60): vc.clean(v, 200) for k, v in list(p.specs.items())[:40] if vc.clean(k)}
    return (vc.clean(p.title, 160), vc.clean(p.brand, 60), vc.clean(p.category, 60), p.description.strip()[:5000],
            json.dumps(hl), json.dumps(specs), round(p.price, 2), round(p.mrp, 2), p.stock, vc.clean(p.tags, 300).lower(),
            1 if p.active else 0)


@router.post("/products")
def create_product(p: ProductIn, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    import secrets
    pid = secrets.token_hex(8)
    vals = _clean_product(p)
    t = vc.now()
    with _c() as con:
        con.execute("INSERT INTO store_products(id,slug,title,brand,category,description,highlights,specs,price,mrp,stock,"
                    "tags,active,n_images,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,?)",
                    (pid, _slug(p.title, pid), *vals, t, t))
        if p.images:
            n = _save_images(con, pid, p.images)
            con.execute("UPDATE store_products SET n_images=? WHERE id=?", (n, pid))
        return _product(con, con.execute("SELECT * FROM store_products WHERE id=?", (pid,)).fetchone(), full=True)


@router.put("/products/{pid}")
def update_product(pid: str, p: ProductIn, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    vals = _clean_product(p)
    with _c() as con:
        if not con.execute("SELECT 1 FROM store_products WHERE id=?", (pid,)).fetchone():
            raise HTTPException(404, "Product not found")
        con.execute("UPDATE store_products SET title=?,brand=?,category=?,description=?,highlights=?,specs=?,price=?,mrp=?,"
                    "stock=?,tags=?,active=?,updated_at=? WHERE id=?", (*vals, vc.now(), pid))
        if p.images is not None:
            n = _save_images(con, pid, p.images)
            con.execute("UPDATE store_products SET n_images=? WHERE id=?", (n, pid))
        return _product(con, con.execute("SELECT * FROM store_products WHERE id=?", (pid,)).fetchone(), full=True)


@router.get("/admin/products/{pid}")
def admin_product(pid: str, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    with _c() as con:
        r = con.execute("SELECT * FROM store_products WHERE id=?", (pid,)).fetchone()
        if not r:
            raise HTTPException(404, "Product not found")
        d = _product(con, r, full=True)
        d["image_data"] = [f"data:{x['mime']};base64,{x['data']}" for x in con.execute(
            "SELECT mime, data FROM store_images WHERE product_id=? ORDER BY n", (pid,)).fetchall()]
        return d


@router.delete("/products/{pid}")
def delete_product(pid: str, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    with _c() as con:
        if con.execute("SELECT 1 FROM store_orders WHERE items LIKE ?", (f'%"{pid}"%',)).fetchone():
            con.execute("UPDATE store_products SET active=0, updated_at=? WHERE id=?", (vc.now(), pid))
            return {"ok": True, "hidden": True, "detail": "This product is in past orders, so it was hidden instead of deleted."}
        con.execute("DELETE FROM store_images WHERE product_id=?", (pid,))
        con.execute("DELETE FROM store_reviews WHERE product_id=?", (pid,))
        con.execute("DELETE FROM store_products WHERE id=?", (pid,))
    return {"ok": True}


# ── seller desk: bulk import / export (CSV) ───────────────────────────────────
CSV_COLS = ("id", "title", "brand", "category", "price", "mrp", "stock", "tags", "highlights", "specs", "description", "active")
MAX_CSV_ROWS = 500


class ImportReq(BaseModel):
    csv: str = Field(min_length=1, max_length=2_000_000)
    dry_run: bool = True


def _csv_bool(v: str) -> bool:
    return (v or "").strip().lower() not in ("0", "no", "n", "false", "hidden", "off")


def _csv_num(v: str, name: str) -> float:
    t = re.sub(r"[₹,\s]|rs\.?|inr", "", (v or "").strip(), flags=re.I)
    if t == "":
        return 0.0
    try:
        return float(t)
    except ValueError:
        raise ValueError(f"{name} is not a number: {v!r}")


def _csv_row(row: dict) -> ProductIn:
    g = lambda k: (row.get(k) or "").strip()
    specs = {}
    for part in g("specs").split("|"):
        if ":" in part:
            k, v = part.split(":", 1)
            if k.strip():
                specs[k.strip()] = v.strip()
    return ProductIn(title=g("title"), brand=g("brand"), category=g("category"), description=g("description"),
                     highlights=[h.strip() for h in g("highlights").split("|") if h.strip()], specs=specs,
                     price=_csv_num(g("price"), "price"), mrp=_csv_num(g("mrp"), "mrp"),
                     stock=int(_csv_num(g("stock"), "stock")), tags=g("tags"),
                     active=_csv_bool(g("active")) if g("active") else True, images=None)


@router.post("/admin/products/import")
def import_products(req: ImportReq, request: Request):
    """Add or update many products from CSV. Rows with an id update that product (photos are kept);
    rows without one are added. dry_run checks every row and changes nothing."""
    vc.require_staff(request, STAFF_ENV, what="this store")
    import csv
    import io
    import secrets
    from pydantic import ValidationError
    text = req.csv.lstrip("﻿")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(400, "The file is empty.")
    reader.fieldnames = [re.sub(r"[^a-z_]", "", (f or "").strip().lower().replace(" ", "_")) for f in reader.fieldnames]
    if "title" not in reader.fieldnames or "price" not in reader.fieldnames:
        raise HTTPException(400, "The first row must be the column names and include at least title and price. "
                                 "Download the template to see every column.")
    rows, errors = [], []
    for i, row in enumerate(reader, start=2):
        if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
            continue
        if len(rows) + len(errors) >= MAX_CSV_ROWS:
            raise HTTPException(400, f"At most {MAX_CSV_ROWS} products per file. Split it into smaller files.")
        try:
            p = _csv_row(row)
            vals = _clean_product(p)
            rows.append((i, (row.get("id") or "").strip(), p, vals))
        except ValidationError as e:
            errors.append({"row": i, "error": "; ".join(f"{(x.get('loc') or [''])[-1]}: {x.get('msg')}" for x in e.errors())})
        except (ValueError, HTTPException) as e:
            errors.append({"row": i, "error": getattr(e, "detail", None) or str(e)})
    added = updated = 0
    with _c() as con:
        for i, pid, p, vals in rows:
            if pid and not con.execute("SELECT 1 FROM store_products WHERE id=?", (pid,)).fetchone():
                errors.append({"row": i, "error": f"No product with id {pid}. Leave id empty to add a new product."})
        errors.sort(key=lambda e: e["row"])
        if req.dry_run or errors:
            return {"ok": not errors, "dry_run": True, "would_add": sum(1 for r in rows if not r[1]),
                    "would_update": sum(1 for r in rows if r[1]), "errors": errors[:100], "error_count": len(errors)}
        t = vc.now()
        for i, pid, p, vals in rows:
            if pid:
                con.execute("UPDATE store_products SET title=?,brand=?,category=?,description=?,highlights=?,specs=?,price=?,mrp=?,"
                            "stock=?,tags=?,active=?,updated_at=? WHERE id=?", (*vals, t, pid))
                updated += 1
            else:
                nid = secrets.token_hex(8)
                con.execute("INSERT INTO store_products(id,slug,title,brand,category,description,highlights,specs,price,mrp,stock,"
                            "tags,active,n_images,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,?)",
                            (nid, _slug(p.title, nid), *vals, t, t))
                added += 1
    return {"ok": True, "dry_run": False, "added": added, "updated": updated, "errors": [], "error_count": 0}


@router.get("/admin/export/products.csv")
def export_products(request: Request, template: bool = False):
    """Every product as CSV (edit it and import it back), or just the column names with template=true."""
    vc.require_staff(request, STAFF_ENV, what="this store")
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLS)
    if not template:
        with _c() as con:
            for r in con.execute("SELECT * FROM store_products ORDER BY created_at").fetchall():
                specs = json.loads(r["specs"] or "{}")
                w.writerow([r["id"], r["title"], r["brand"], r["category"], r["price"], r["mrp"] or "", r["stock"], r["tags"],
                            " | ".join(json.loads(r["highlights"] or "[]")), " | ".join(f"{k}: {v}" for k, v in specs.items()),
                            r["description"], "yes" if r["active"] else "no"])
    name = "emart-template.csv" if template else "emart-products.csv"
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


# ── cart & checkout ───────────────────────────────────────────────────────────
class Line(BaseModel):
    id: str
    qty: int = Field(ge=1, le=20)


class QuoteReq(BaseModel):
    items: list[Line] = Field(min_length=1, max_length=40)
    coupon: str = Field(default="", max_length=30)


def _coupon(con, code: str, subtotal: float) -> tuple[float, str, str]:
    """(discount, normalised code, error) for a coupon on this subtotal."""
    code = re.sub(r"\s+", "", code or "").upper()
    if not code:
        return 0.0, "", ""
    c = con.execute("SELECT * FROM store_coupons WHERE code=?", (code,)).fetchone()
    today = vc.now()[:10]
    if not c or not c["active"]:
        return 0.0, "", "That coupon code is not valid."
    if (c["starts"] and today < c["starts"]) or (c["ends"] and today > c["ends"]):
        return 0.0, "", "That coupon is not active today."
    if c["uses_limit"] and c["used"] >= c["uses_limit"]:
        return 0.0, "", "That coupon has been fully used."
    if subtotal < (c["min_order"] or 0):
        return 0.0, "", f"Add items worth Rs {c['min_order'] - subtotal:,.0f} more to use {code}."
    d = subtotal * c["value"] / 100 if c["kind"] == "percent" else c["value"]
    if c["max_discount"]:
        d = min(d, c["max_discount"])
    return round(min(d, subtotal), 2), code, ""


def _price(con, items: list[Line], coupon: str = "") -> dict:
    lines, problems, subtotal = [], [], 0.0
    merged: dict[str, int] = {}
    for it in items:
        merged[it.id] = min(20, merged.get(it.id, 0) + it.qty)
    for pid, qty in merged.items():
        r = con.execute("SELECT * FROM store_products WHERE id=?", (pid,)).fetchone()
        if not r or not r["active"]:
            problems.append({"id": pid, "problem": "no longer sold"})
            continue
        if r["stock"] < qty:
            problems.append({"id": pid, "title": r["title"], "problem": f"only {r['stock']} left" if r["stock"] else "out of stock",
                             "available": r["stock"]})
            if not r["stock"]:
                continue
            qty = r["stock"]
        amount = round(r["price"] * qty, 2)
        subtotal += amount
        lines.append({"id": pid, "title": r["title"], "price": r["price"], "mrp": r["mrp"], "qty": qty, "amount": amount,
                      "image": f"/api/emart/store/img/{pid}/0" if r["n_images"] else ""})
    st = _settings()
    shipping = 0.0 if not lines or (st["free_shipping_over"] and subtotal >= st["free_shipping_over"]) else st["shipping_inr"]
    discount, ccode, cerr = _coupon(con, coupon, subtotal) if lines else (0.0, "", "")
    return {"lines": lines, "problems": problems, "subtotal": round(subtotal, 2), "shipping": shipping,
            "discount": discount, "coupon": ccode, "coupon_error": cerr,
            "total": round(subtotal - discount + shipping, 2), "settings": st}


@router.post("/quote")
def quote_cart(req: QuoteReq):
    with _c() as con:
        return _price(con, req.items, req.coupon)


class OrderIn(QuoteReq):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=8, max_length=20)
    email: str = Field(default="", max_length=120)
    address: str = Field(min_length=8, max_length=400)
    city: str = Field(min_length=2, max_length=60)
    state: str = Field(default="", max_length=60)
    pincode: str = Field(min_length=6, max_length=6)
    payment_method: str = "cod"
    note: str = Field(default="", max_length=300)
    expected_total: Optional[float] = None


def _upi_link(code: str, total: float) -> str:
    upi = os.environ.get("EMART_UPI_ID", "").strip()
    if not upi:
        return ""
    return "upi://pay?" + urlencode({"pa": upi, "pn": _settings()["store_name"], "am": f"{total:.2f}", "cu": "INR",
                                     "tn": f"Order {code}"}, quote_via=quote)


@router.post("/orders")
def place_order(o: OrderIn, request: Request):
    check_rate_limit(request, bucket="emart_order", limit=10, window_s=3600, global_limit=1000)
    phone = vc.digits(o.phone)
    if not 10 <= len(phone) <= 13:
        raise HTTPException(400, "Enter a valid phone number.")
    if not re.fullmatch(r"[1-9]\d{5}", o.pincode):
        raise HTTPException(400, "Enter a valid 6-digit PIN code.")
    if o.email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", o.email):
        raise HTTPException(400, "Enter a valid email or leave it empty.")
    if o.payment_method not in _settings()["payment_methods"]:
        raise HTTPException(400, "That payment method is not available.")
    with _c() as con:
        q = _price(con, o.items, o.coupon)
        if o.coupon.strip() and q["coupon_error"]:
            raise HTTPException(409, {"message": q["coupon_error"], "quote": q})
        if q["problems"] or not q["lines"]:
            raise HTTPException(409, {"message": "Some items changed. Please review your cart.", "quote": q})
        if o.expected_total is not None and abs(o.expected_total - q["total"]) > 0.01:
            raise HTTPException(409, {"message": "Prices changed since you opened the cart. Please review.", "quote": q})
        for ln in q["lines"]:
            cur = con.execute("UPDATE store_products SET stock=stock-?, sold=sold+? WHERE id=? AND stock>=?",
                              (ln["qty"], ln["qty"], ln["id"], ln["qty"]))
            if getattr(cur, "rowcount", 1) == 0:
                raise HTTPException(409, {"message": f"{ln['title']} just sold out.", "quote": q})
        import secrets
        oid, code, t = secrets.token_hex(8), vc.code("AE"), vc.now()
        hist = [{"at": t, "status": "placed", "note": "Order placed" + (" — pay by UPI to confirm" if o.payment_method == "upi" else " (cash on delivery)")}]
        con.execute("INSERT INTO store_orders(id,code,owner_uid,name,phone,email,address,city,state,pincode,items,subtotal,"
                    "shipping,total,payment_method,note,history,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (oid, code, vc.uid(request), vc.clean(o.name, 80), phone, o.email.strip(), o.address.strip()[:400],
                     vc.clean(o.city, 60), vc.clean(o.state, 60), o.pincode, json.dumps(q["lines"]), q["subtotal"],
                     q["shipping"], q["total"], o.payment_method, vc.clean(o.note, 300), json.dumps(hist), t, t))
        if q["coupon"]:
            cur = con.execute("UPDATE store_coupons SET used=used+1 WHERE code=? AND (uses_limit=0 OR used<uses_limit)", (q["coupon"],))
            if getattr(cur, "rowcount", 1) == 0:
                raise HTTPException(409, {"message": "That coupon has just been fully used.", "quote": q})
            con.execute("INSERT INTO store_order_coupons(order_id, code, discount) VALUES(?,?,?)", (oid, q["coupon"], q["discount"]))
    items_txt = "\n".join(f"- {ln['qty']} x {ln['title']} = Rs {ln['amount']:,.2f}" for ln in q["lines"])
    vc.notify_staff(f"New order {code}: Rs {q['total']:,.2f} ({o.payment_method.upper()})",
                    f"{o.name} ({phone})\n{o.address}, {o.city} {o.pincode}\n\n{items_txt}\nShipping: Rs {q['shipping']:,.2f}\n"
                    + (f"Coupon {q['coupon']}: -Rs {q['discount']:,.2f}\n" if q["coupon"] else "") +
                    f"Total: Rs {q['total']:,.2f}\n\nOpen the seller desk: /avp-emart/seller.html", STAFF_ENV)
    vc.notify_owner(vc.uid(request), f"Order {code} placed", f"Total Rs {q['total']:,.2f}. We'll update you as it moves.",
                    app="emart", link=f"/avp-emart/shop.html#order={code}")
    return {"ok": True, "code": code, "total": q["total"], "payment_method": o.payment_method,
            "upi_link": _upi_link(code, q["total"]) if o.payment_method == "upi" else "",
            "upi_id": os.environ.get("EMART_UPI_ID", "").strip() if o.payment_method == "upi" else ""}


def _order_public(r, con=None) -> dict:
    d = dict(r)
    if con is not None:
        c = con.execute("SELECT code, discount FROM store_order_coupons WHERE order_id=?", (d["id"],)).fetchone()
        d["coupon"], d["discount"] = (c["code"], c["discount"]) if c else ("", 0)
        rt = con.execute("SELECT reason, status, updated_at FROM store_returns WHERE order_id=?", (d["id"],)).fetchone()
        d["return"] = dict(rt) if rt else None
        d["return_until"] = _return_until(d)
    d["items"] = json.loads(d["items"])
    d["history"] = json.loads(d["history"] or "[]")
    d["status_label"] = LABEL.get(d["status"], d["status"])
    d["flow"] = [{"key": k, "label": LABEL[k]} for k in ORDER_FLOW]
    for k in ("owner_uid", "staff_note"):
        d.pop(k, None)
    d["phone"] = "•••••" + d["phone"][-4:]
    return d


def _find(con, code: str, last4: str):
    l4 = vc.digits(last4)[-4:]
    r = con.execute("SELECT * FROM store_orders WHERE code=?", (code.strip().upper(),)).fetchone()
    if not r or len(l4) < 4 or not r["phone"].endswith(l4):
        raise HTTPException(404, "No order matches that code and phone number.")
    return r


@router.get("/orders/track")
def track(code: str, phone_last4: str, request: Request):
    check_rate_limit(request, bucket="emart_track", limit=40, window_s=600)
    with _c() as con:
        d = _order_public(_find(con, code, phone_last4), con)
    d["upi_link"] = _upi_link(d["code"], d["total"]) if d["payment_method"] == "upi" and d["payment_status"] == "pending" else ""
    return d


@router.get("/orders/mine")
def mine(request: Request):
    u = vc.uid(request)
    if not u:
        raise HTTPException(401, "Sign in to see your orders.")
    with _c() as con:
        return {"orders": [_order_public(r, con) for r in con.execute(
            "SELECT * FROM store_orders WHERE owner_uid=? ORDER BY created_at DESC LIMIT 100", (u,)).fetchall()]}


def _log(con, r, status: str, note: str, **extra) -> None:
    hist = json.loads(r["history"] or "[]")
    hist.append({"at": vc.now(), "status": status, "note": note[:300]})
    sets, vals = ["status=?", "history=?", "updated_at=?"], [status, json.dumps(hist[-60:]), vc.now()]
    for k, v in extra.items():
        sets.append(f"{k}=?")
        vals.append(v)
    con.execute(f"UPDATE store_orders SET {', '.join(sets)} WHERE id=?", (*vals, r["id"]))


def _release_coupon(con, r) -> None:
    c = con.execute("SELECT code FROM store_order_coupons WHERE order_id=?", (r["id"],)).fetchone()
    if c:
        con.execute("UPDATE store_coupons SET used=CASE WHEN used>0 THEN used-1 ELSE 0 END WHERE code=?", (c["code"],))


def _delivered_at(d) -> str:
    hist = d["history"] if isinstance(d["history"], list) else json.loads(d["history"] or "[]")
    at = [h["at"] for h in hist if h.get("status") == "delivered"]
    return at[-1] if at else ""


def _return_until(d) -> str:
    if d["status"] != "delivered" or not _return_days():
        return ""
    at = _delivered_at(d)
    if not at:
        return ""
    import datetime as _dt
    return (_dt.date.fromisoformat(at[:10]) + _dt.timedelta(days=_return_days())).isoformat()


def _restock(con, r) -> None:
    for ln in json.loads(r["items"]):
        con.execute("UPDATE store_products SET stock=stock+?, sold=CASE WHEN sold>=? THEN sold-? ELSE 0 END WHERE id=?",
                    (ln["qty"], ln["qty"], ln["qty"], ln["id"]))


class CodeReq(BaseModel):
    code: str
    phone_last4: str


class PayClaim(CodeReq):
    reference: str = Field(min_length=6, max_length=40)


@router.post("/orders/payment")
def claim_payment(req: PayClaim, request: Request):
    check_rate_limit(request, bucket="emart_track", limit=40, window_s=600)
    with _c() as con:
        r = _find(con, req.code, req.phone_last4)
        if r["payment_method"] != "upi" or r["payment_status"] not in ("pending", "claimed"):
            raise HTTPException(409, "This order does not need a UPI reference.")
        _log(con, r, r["status"], f"UPI reference sent: {vc.clean(req.reference, 40)}",
             payment_ref=vc.clean(req.reference, 40), payment_status="claimed")
    vc.notify_staff(f"UPI payment to check for order {r['code']}", f"Reference: {req.reference}\nAmount: Rs {r['total']:,.2f}", STAFF_ENV)
    return {"ok": True}


@router.post("/orders/cancel")
def cancel(req: CodeReq, request: Request):
    check_rate_limit(request, bucket="emart_track", limit=40, window_s=600)
    with _c() as con:
        r = _find(con, req.code, req.phone_last4)
        if r["status"] not in ("placed", "confirmed"):
            raise HTTPException(409, "This order can no longer be cancelled online. Contact the store.")
        _restock(con, r)
        _release_coupon(con, r)
        _log(con, r, "cancelled", "Cancelled by the customer")
    vc.notify_staff(f"Order {r['code']} cancelled by the customer", f"Total was Rs {r['total']:,.2f}.", STAFF_ENV)
    return {"ok": True}


# ── seller desk: orders ───────────────────────────────────────────────────────
@router.get("/admin/orders")
def admin_orders(request: Request, status: str = "", q: str = ""):
    vc.require_staff(request, STAFF_ENV, what="this store")
    where, args = [], []
    if status:
        where.append("status=?")
        args.append(status)
    if q:
        where.append("(code LIKE ? OR name LIKE ? OR phone LIKE ? OR city LIKE ?)")
        args += [f"%{q}%"] * 4
    sql = "SELECT * FROM store_orders" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY created_at DESC LIMIT 300"
    with _c() as con:
        rows = []
        for r in con.execute(sql, args).fetchall():
            d = dict(r)
            d["items"] = json.loads(d["items"])
            d["history"] = json.loads(d["history"] or "[]")
            d["status_label"] = LABEL.get(d["status"], d["status"])
            c = con.execute("SELECT code, discount FROM store_order_coupons WHERE order_id=?", (d["id"],)).fetchone()
            d["coupon"], d["discount"] = (c["code"], c["discount"]) if c else ("", 0)
            rows.append(d)
        counts = {s: 0 for s in ORDER_STATUSES}
        for r in con.execute("SELECT status, COUNT(*) AS n FROM store_orders GROUP BY status").fetchall():
            counts[r["status"]] = r["n"]
        sales = con.execute("SELECT COUNT(*) AS n, COALESCE(SUM(total),0) AS t FROM store_orders WHERE status NOT IN ('cancelled','returned')").fetchone()
        low = [dict(x) for x in con.execute("SELECT id, title, stock FROM store_products WHERE active=1 AND stock<=3 ORDER BY stock LIMIT 20").fetchall()]
    return {"orders": rows, "counts": counts, "statuses": [{"key": s, "label": LABEL[s]} for s in ORDER_STATUSES],
            "pay_statuses": list(PAY_STATUS), "sales": {"orders": sales["n"], "total": round(sales["t"], 2)}, "low_stock": low}


class OrderUpdate(BaseModel):
    status: Optional[str] = None
    payment_status: Optional[str] = None
    courier: Optional[str] = Field(default=None, max_length=60)
    tracking_no: Optional[str] = Field(default=None, max_length=60)
    note: str = Field(default="", max_length=300)
    staff_note: Optional[str] = Field(default=None, max_length=2000)


@router.patch("/admin/orders/{oid}")
def admin_update(oid: str, u: OrderUpdate, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    if u.status and u.status not in ORDER_STATUSES:
        raise HTTPException(400, "Unknown status")
    if u.payment_status and u.payment_status not in PAY_STATUS:
        raise HTTPException(400, "Unknown payment status")
    with _c() as con:
        r = con.execute("SELECT * FROM store_orders WHERE id=?", (oid,)).fetchone()
        if not r:
            raise HTTPException(404, "Order not found")
        extra = {k: v for k, v in (("payment_status", u.payment_status), ("courier", u.courier),
                                     ("tracking_no", u.tracking_no), ("staff_note", u.staff_note)) if v is not None}
        status = u.status or r["status"]
        if u.status in ("cancelled", "returned") and r["status"] not in ("cancelled", "returned"):
            _restock(con, r)
            if u.status == "cancelled":
                _release_coupon(con, r)
        note = u.note or (LABEL[status] if u.status and u.status != r["status"] else "")
        if u.payment_status == "paid" and r["payment_status"] != "paid" and not note:
            note = "Payment received"
        if note:
            _log(con, r, status, note, **extra)
        elif extra:
            con.execute(f"UPDATE store_orders SET {', '.join(k + '=?' for k in extra)}, updated_at=? WHERE id=?",
                        (*extra.values(), vc.now(), oid))
    if note:
        vc.notify_owner(r["owner_uid"], f"Order {r['code']}: {LABEL[status]}", note, app="emart",
                        link=f"/avp-emart/shop.html#order={r['code']}")
    return {"ok": True}


# ── coupons (seller desk) ─────────────────────────────────────────────────────
class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")
    kind: str = Field(pattern=r"^(percent|flat)$")
    value: float = Field(gt=0, le=1_000_000)
    min_order: float = Field(default=0, ge=0)
    max_discount: float = Field(default=0, ge=0)
    starts: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    ends: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    uses_limit: int = Field(default=0, ge=0)
    note: str = Field(default="", max_length=200)


class CouponPatch(BaseModel):
    active: Optional[bool] = None
    ends: Optional[str] = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    uses_limit: Optional[int] = Field(default=None, ge=0)


@router.get("/admin/coupons")
def list_coupons(request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    with _c() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM store_coupons ORDER BY created_at DESC").fetchall()]
    for r in rows:
        r["active"] = bool(r["active"])
    return {"coupons": rows}


@router.post("/admin/coupons")
def add_coupon(c: CouponIn, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    if c.kind == "percent" and c.value > 90:
        raise HTTPException(400, "A percent coupon can be at most 90%.")
    code = c.code.upper()
    with _c() as con:
        if con.execute("SELECT 1 FROM store_coupons WHERE code=?", (code,)).fetchone():
            raise HTTPException(409, "A coupon with that code already exists.")
        con.execute("INSERT INTO store_coupons(code,kind,value,min_order,max_discount,starts,ends,uses_limit,used,active,note,created_at)"
                    " VALUES(?,?,?,?,?,?,?,?,0,1,?,?)",
                    (code, c.kind, c.value, c.min_order, c.max_discount, c.starts, c.ends, c.uses_limit, vc.clean(c.note, 200), vc.now()))
    return {"ok": True, "code": code}


@router.patch("/admin/coupons/{code}")
def edit_coupon(code: str, p: CouponPatch, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    f = p.model_dump(exclude_none=True)
    if "active" in f:
        f["active"] = int(f["active"])
    with _c() as con:
        if not con.execute("SELECT 1 FROM store_coupons WHERE code=?", (code.upper(),)).fetchone():
            raise HTTPException(404, "No such coupon.")
        if f:
            con.execute(f"UPDATE store_coupons SET {', '.join(k + '=?' for k in f)} WHERE code=?", (*f.values(), code.upper()))
    return {"ok": True}


# ── returns ───────────────────────────────────────────────────────────────────
RETURN_STATUSES = ("requested", "approved", "rejected", "refunded")
RETURN_LABEL = {"requested": "Return requested", "approved": "Return approved — we will arrange pickup",
                "rejected": "Return not approved", "refunded": "Returned and refunded"}


class ReturnReq(CodeReq):
    reason: str = Field(pattern=r"^(damaged|wrong_item|not_as_described|size_fit|changed_mind|other)$")
    details: str = Field(default="", max_length=600)


@router.post("/orders/return")
def ask_return(req: ReturnReq, request: Request):
    check_rate_limit(request, bucket="emart_track", limit=40, window_s=600)
    with _c() as con:
        r = _find(con, req.code, req.phone_last4)
        until = _return_until(dict(r))
        if not until:
            raise HTTPException(409, "Returns can be requested only for delivered orders." if r["status"] != "delivered"
                                else "Returns are not available for this order.")
        if vc.now()[:10] > until:
            raise HTTPException(409, f"The return window closed on {until}. Contact the store.")
        if con.execute("SELECT 1 FROM store_returns WHERE order_id=?", (r["id"],)).fetchone():
            raise HTTPException(409, "A return was already requested for this order.")
        t = vc.now()
        con.execute("INSERT INTO store_returns(order_id,code,reason,details,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                    (r["id"], r["code"], req.reason, req.details.strip()[:600], "requested", t, t))
        _log(con, r, r["status"], f"Return requested: {req.reason.replace('_', ' ')}")
    vc.notify_staff(f"Return requested for order {r['code']}", f"Reason: {req.reason}\n{req.details}", STAFF_ENV)
    return {"ok": True, "status": "requested"}


class ReturnUpdate(BaseModel):
    status: str
    note: str = Field(default="", max_length=300)
    staff_note: Optional[str] = Field(default=None, max_length=2000)


@router.get("/admin/returns")
def list_returns(request: Request, status: str = ""):
    vc.require_staff(request, STAFF_ENV, what="this store")
    sql, args = "SELECT t.*, o.name, o.total, o.payment_method, o.id AS oid FROM store_returns t JOIN store_orders o ON o.id=t.order_id", []
    if status in RETURN_STATUSES:
        sql += " WHERE t.status=?"
        args.append(status)
    with _c() as con:
        rows = [dict(r) for r in con.execute(sql + " ORDER BY t.created_at DESC LIMIT 300", args).fetchall()]
    return {"returns": rows, "statuses": [{"key": k, "label": RETURN_LABEL[k]} for k in RETURN_STATUSES]}


@router.patch("/admin/returns/{code}")
def decide_return(code: str, u: ReturnUpdate, request: Request):
    vc.require_staff(request, STAFF_ENV, what="this store")
    if u.status not in RETURN_STATUSES[1:]:
        raise HTTPException(400, "Status must be approved, rejected or refunded.")
    with _c() as con:
        t = con.execute("SELECT * FROM store_returns WHERE code=?", (code.upper(),)).fetchone()
        if not t:
            raise HTTPException(404, "No return for that order.")
        if t["status"] in ("rejected", "refunded"):
            raise HTTPException(409, "This return is already closed.")
        r = con.execute("SELECT * FROM store_orders WHERE id=?", (t["order_id"],)).fetchone()
        con.execute("UPDATE store_returns SET status=?, staff_note=COALESCE(?, staff_note), updated_at=? WHERE order_id=?",
                    (u.status, u.staff_note, vc.now(), t["order_id"]))
        note = u.note or RETURN_LABEL[u.status]
        if u.status == "refunded":
            _restock(con, r)
            _log(con, r, "returned", note, payment_status="refunded" if r["payment_status"] == "paid" else r["payment_status"])
        else:
            _log(con, r, r["status"], note)
    vc.notify_owner(r["owner_uid"], f"Order {r['code']}: {RETURN_LABEL[u.status]}", note, app="emart",
                    link=f"/avp-emart/shop.html#order={r['code']}")
    return {"ok": True, "status": u.status}


# ── reviews ───────────────────────────────────────────────────────────────────
class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str = Field(default="", max_length=1500)
    name: str = Field(default="", max_length=60)


@router.post("/products/{pid}/reviews")
def add_review(pid: str, rv: ReviewIn, request: Request):
    u = vc.uid(request)
    if not u:
        raise HTTPException(401, "Sign in to write a review.")
    check_rate_limit(request, bucket="emart_review", limit=10, window_s=3600)
    with _c() as con:
        if not con.execute("SELECT 1 FROM store_products WHERE id=? AND active=1", (pid,)).fetchone():
            raise HTTPException(404, "Product not found")
        if con.execute("SELECT 1 FROM store_reviews WHERE product_id=? AND owner_uid=?", (pid, u)).fetchone():
            raise HTTPException(409, "You have already reviewed this product.")
        verified = 1 if con.execute("SELECT 1 FROM store_orders WHERE owner_uid=? AND status='delivered' AND items LIKE ?",
                                    (u, f'%"{pid}"%')).fetchone() else 0
        con.execute("INSERT INTO store_reviews(product_id,owner_uid,name,rating,text,verified,created_at) VALUES(?,?,?,?,?,?,?)",
                    (pid, u, vc.clean(rv.name, 60) or "Shopper", rv.rating, rv.text.strip()[:1500], verified, vc.now()))
    return {"ok": True, "verified": bool(verified)}
