# -*- coding: utf-8 -*-
"""AVP Emart store: seller catalogue, cart pricing, checkout with stock, tracking, payments, reviews."""
from __future__ import annotations

import base64
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
SEED_BACKEND = REPO_ROOT / "apps" / "sevenseed" / "backend"
if str(SEED_BACKEND) in sys.path:
    sys.path.remove(str(SEED_BACKEND))
sys.path.insert(0, str(SEED_BACKEND))

from main import app  # noqa: E402
import automusk_router  # noqa: E402
import emart_store_router as es  # noqa: E402

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"1" * 64).decode()
STAFF = {"x-admin-key": "k-admin"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(automusk_router, "DB_PATH", str(tmp_path / "emart.sqlite3"))
    es._ready.clear()
    monkeypatch.setenv("ADMIN_KEY", "k-admin")
    monkeypatch.setenv("EMART_SHIPPING_INR", "40")
    monkeypatch.setenv("EMART_FREE_SHIPPING_OVER", "500")
    monkeypatch.delenv("EMART_UPI_ID", raising=False)
    from app import ratelimit
    ratelimit._hits.clear()
    ratelimit._global_hits.clear()
    return TestClient(app)


def _add(client, **kw):
    body = {"title": "Steel water bottle 1L", "brand": "Home", "category": "Kitchen", "price": 299, "mrp": 499,
            "stock": 3, "tags": "bottle steel", "highlights": ["Leak proof"], "specs": {"Capacity": "1 L"}, "images": [PNG]}
    body.update(kw)
    r = client.post("/api/emart/store/products", headers=STAFF, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _order(**kw):
    body = {"items": [], "name": "Ravi", "phone": "9876501234", "address": "12 MG Road, Near park", "city": "Surat",
            "pincode": "395001", "payment_method": "cod"}
    body.update(kw)
    return body


def test_catalogue_empty_until_seller_adds_and_only_staff_can_add(client):
    assert client.get("/api/emart/store/products").json() == {"products": [], "total": 0}
    assert client.post("/api/emart/store/products", json={"title": "Pen", "price": 1}).status_code == 403
    assert client.post("/api/emart/store/products", headers=STAFF, json={"title": "Pen", "price": 50, "mrp": 20}).status_code == 400
    p = _add(client)
    assert p["discount_pct"] == 40 and p["images"][0].startswith("/api/emart/store/img/")
    assert client.get(p["images"][0]).content.startswith(b"\x89PNG")
    lst = client.get("/api/emart/store/products", params={"q": "steel bottle"}).json()
    assert lst["total"] == 1 and lst["products"][0]["in_stock"]
    assert client.get("/api/emart/store/products", params={"q": "laptop"}).json()["total"] == 0
    assert client.get("/api/emart/store/categories").json()["categories"] == [{"name": "Kitchen", "count": 1}]
    full = client.get(f"/api/emart/store/products/{p['slug']}").json()
    assert full["specs"] == {"Capacity": "1 L"} and full["reviews"]["count"] == 0


def test_quote_order_stock_track_cancel_restock(client):
    p = _add(client)
    q = client.post("/api/emart/store/quote", json={"items": [{"id": p["id"], "qty": 1}]}).json()
    assert q["subtotal"] == 299 and q["shipping"] == 40 and q["total"] == 339
    q2 = client.post("/api/emart/store/quote", json={"items": [{"id": p["id"], "qty": 5}]}).json()
    assert q2["problems"][0]["available"] == 3 and q2["lines"][0]["qty"] == 3 and q2["shipping"] == 0

    assert client.post("/api/emart/store/orders", json=_order(items=[{"id": p["id"], "qty": 5}])).status_code == 409
    assert client.post("/api/emart/store/orders", json=_order(items=[{"id": p["id"], "qty": 1}], pincode="12")).status_code in (400, 422)
    assert client.post("/api/emart/store/orders", json=_order(items=[{"id": p["id"], "qty": 1}], payment_method="upi")).status_code == 400
    assert client.post("/api/emart/store/orders", json=_order(items=[{"id": p["id"], "qty": 1}], expected_total=100)).status_code == 409
    o = client.post("/api/emart/store/orders", json=_order(items=[{"id": p["id"], "qty": 2}], expected_total=598)).json()
    assert o["code"].startswith("AE-") and o["total"] == 598
    assert client.get(f"/api/emart/store/products/{p['id']}").json()["stock"] == 1

    assert client.get("/api/emart/store/orders/track", params={"code": o["code"], "phone_last4": "0000"}).status_code == 404
    t = client.get("/api/emart/store/orders/track", params={"code": o["code"], "phone_last4": "1234"}).json()
    assert t["status"] == "placed" and t["phone"].endswith("1234") and "staff_note" not in t

    assert client.post("/api/emart/store/orders/cancel", json={"code": o["code"], "phone_last4": "1234"}).json()["ok"]
    assert client.get(f"/api/emart/store/products/{p['id']}").json()["stock"] == 3
    assert client.post("/api/emart/store/orders/cancel", json={"code": o["code"], "phone_last4": "1234"}).status_code == 409


def test_seller_moves_order_and_upi_payment_claim(client, monkeypatch):
    monkeypatch.setenv("EMART_UPI_ID", "store@upi")
    p = _add(client, stock=10)
    o = client.post("/api/emart/store/orders", json=_order(items=[{"id": p["id"], "qty": 1}], payment_method="upi")).json()
    assert o["upi_link"].startswith("upi://pay?pa=store%40upi") and "am=339.00" in o["upi_link"]
    assert client.post("/api/emart/store/orders/payment", json={"code": o["code"], "phone_last4": "1234", "reference": "412345678901"}).json()["ok"]
    assert client.get("/api/emart/store/admin/orders").status_code == 403
    adm = client.get("/api/emart/store/admin/orders", headers=STAFF).json()
    order = adm["orders"][0]
    assert order["payment_status"] == "claimed" and order["payment_ref"] == "412345678901" and adm["sales"]["total"] == 339
    oid = order["id"]
    assert client.patch(f"/api/emart/store/admin/orders/{oid}", headers=STAFF, json={"status": "bogus"}).status_code == 400
    client.patch(f"/api/emart/store/admin/orders/{oid}", headers=STAFF, json={"payment_status": "paid"})
    client.patch(f"/api/emart/store/admin/orders/{oid}", headers=STAFF, json={"status": "shipped", "courier": "India Post", "tracking_no": "EK123IN"})
    t = client.get("/api/emart/store/orders/track", params={"code": o["code"], "phone_last4": "1234"}).json()
    assert t["status"] == "shipped" and t["tracking_no"] == "EK123IN" and t["payment_status"] == "paid"
    assert [h["note"] for h in t["history"]][-2:] == ["Payment received", "Shipped"]
    assert client.post("/api/emart/store/orders/cancel", json={"code": o["code"], "phone_last4": "1234"}).status_code == 409


def test_reviews_need_sign_in_and_verified_after_delivery(client):
    from auth.security import create_access_token
    me = {"Authorization": "Bearer " + create_access_token({"sub": "shopper-1"})}
    p = _add(client, stock=5)
    assert client.post(f"/api/emart/store/products/{p['id']}/reviews", json={"rating": 5}).status_code == 401
    o = client.post("/api/emart/store/orders", headers=me, json=_order(items=[{"id": p["id"], "qty": 1}])).json()
    assert len(client.get("/api/emart/store/orders/mine", headers=me).json()["orders"]) == 1
    oid = client.get("/api/emart/store/admin/orders", headers=STAFF).json()["orders"][0]["id"]
    client.patch(f"/api/emart/store/admin/orders/{oid}", headers=STAFF, json={"status": "delivered"})
    r = client.post(f"/api/emart/store/products/{p['id']}/reviews", headers=me, json={"rating": 4, "text": "Good", "name": "Ravi"}).json()
    assert r["verified"] is True
    assert client.post(f"/api/emart/store/products/{p['id']}/reviews", headers=me, json={"rating": 1}).status_code == 409
    full = client.get(f"/api/emart/store/products/{p['id']}").json()
    assert full["reviews"] == {"count": 1, "average": 4.0} and full["review_list"][0]["verified"] == 1
    assert o["code"]


def test_delete_hides_products_that_were_ordered(client):
    p = _add(client)
    q = _add(client, title="Unsold mug")
    client.post("/api/emart/store/orders", json=_order(items=[{"id": p["id"], "qty": 1}]))
    assert client.delete(f"/api/emart/store/products/{p['id']}", headers=STAFF).json()["hidden"] is True
    assert client.delete(f"/api/emart/store/products/{q['id']}", headers=STAFF).json() == {"ok": True}
    assert client.get("/api/emart/store/products").json()["total"] == 0


def test_coupons_apply_limit_and_release(client):
    p = _add(client, stock=5)
    S = "/api/emart/store"
    assert client.post(f"{S}/admin/coupons", json={"code": "WELCOME10", "kind": "percent", "value": 10}).status_code == 403
    assert client.post(f"{S}/admin/coupons", headers=STAFF, json={"code": "BIG", "kind": "percent", "value": 95}).status_code == 400
    client.post(f"{S}/admin/coupons", headers=STAFF, json={"code": "welcome10", "kind": "percent", "value": 10, "min_order": 500, "uses_limit": 1})
    q = client.post(f"{S}/quote", json={"items": [{"id": p["id"], "qty": 1}], "coupon": "WELCOME10"}).json()
    assert q["discount"] == 0 and "more" in q["coupon_error"]
    q = client.post(f"{S}/quote", json={"items": [{"id": p["id"], "qty": 2}], "coupon": " welcome10 "}).json()
    assert q["discount"] == 59.8 and q["total"] == round(598 - 59.8, 2) and q["coupon"] == "WELCOME10"
    assert client.post(f"{S}/quote", json={"items": [{"id": p["id"], "qty": 2}], "coupon": "NOPE"}).json()["coupon_error"]
    o = client.post(f"{S}/orders", json=_order(items=[{"id": p["id"], "qty": 2}], coupon="WELCOME10", expected_total=q["total"])).json()
    t = client.get(f"{S}/orders/track", params={"code": o["code"], "phone_last4": "1234"}).json()
    assert t["coupon"] == "WELCOME10" and t["discount"] == 59.8
    r = client.post(f"{S}/orders", json=_order(items=[{"id": p["id"], "qty": 2}], coupon="WELCOME10"))
    assert r.status_code == 409 and "fully used" in r.json()["detail"]["message"]
    client.post(f"{S}/orders/cancel", json={"code": o["code"], "phone_last4": "1234"})
    assert client.get(f"{S}/admin/coupons", headers=STAFF).json()["coupons"][0]["used"] == 0
    client.patch(f"{S}/admin/coupons/WELCOME10", headers=STAFF, json={"active": False})
    assert "not valid" in client.post(f"{S}/quote", json={"items": [{"id": p["id"], "qty": 2}], "coupon": "WELCOME10"}).json()["coupon_error"]


def test_returns_after_delivery(client):
    p = _add(client, stock=5)
    S = "/api/emart/store"
    o = client.post(f"{S}/orders", json=_order(items=[{"id": p["id"], "qty": 1}])).json()
    ret = {"code": o["code"], "phone_last4": "1234", "reason": "damaged", "details": "Dent on the lid"}
    assert client.post(f"{S}/orders/return", json=ret).status_code == 409
    oid = client.get(f"{S}/admin/orders", headers=STAFF).json()["orders"][0]["id"]
    client.patch(f"{S}/admin/orders/{oid}", headers=STAFF, json={"status": "delivered"})
    t = client.get(f"{S}/orders/track", params={"code": o["code"], "phone_last4": "1234"}).json()
    assert t["return_until"] and t["return"] is None
    assert client.post(f"{S}/orders/return", json={**ret, "reason": "bored"}).status_code == 422
    assert client.post(f"{S}/orders/return", json=ret).json()["status"] == "requested"
    assert client.post(f"{S}/orders/return", json=ret).status_code == 409
    rs = client.get(f"{S}/admin/returns", headers=STAFF).json()["returns"]
    assert rs[0]["reason"] == "damaged" and rs[0]["name"] == "Ravi"
    assert client.patch(f"{S}/admin/returns/{o['code']}", headers=STAFF, json={"status": "requested"}).status_code == 400
    client.patch(f"{S}/admin/returns/{o['code']}", headers=STAFF, json={"status": "approved"})
    stock_before = client.get(f"{S}/admin/products/{p['id']}", headers=STAFF).json()["stock"]
    client.patch(f"{S}/admin/returns/{o['code']}", headers=STAFF, json={"status": "refunded"})
    t = client.get(f"{S}/orders/track", params={"code": o["code"], "phone_last4": "1234"}).json()
    assert t["status"] == "returned" and t["return"]["status"] == "refunded"
    assert client.get(f"{S}/admin/products/{p['id']}", headers=STAFF).json()["stock"] == stock_before + 1
    assert client.patch(f"{S}/admin/returns/{o['code']}", headers=STAFF, json={"status": "approved"}).status_code == 409


def test_csv_import_checks_then_adds_and_updates(client):
    url = "/api/emart/store/admin/products/import"
    csv_text = ("﻿title,brand,category,price,mrp,stock,tags,highlights,specs,description,active\n"
                "Cotton towel,Home,Bath,₹199,299,10,towel,Soft | Quick dry,Size: 70x140 cm | Material: Cotton,Nice towel,yes\n"
                ",,,,,,,,,,\n"
                "Steel mug,,Kitchen,149,,5,,,,,no\n")
    assert client.post(url, json={"csv": csv_text, "dry_run": False}).status_code in (401, 403)
    r = client.post(url, headers=STAFF, json={"csv": csv_text}).json()
    assert r["ok"] and r["dry_run"] and r["would_add"] == 2 and r["would_update"] == 0
    assert client.get("/api/emart/store/products?include_hidden=true", headers=STAFF).json()["products"] == []
    bad = "title,price,mrp\nGood one,100,\nCheap,200,100\nNo price,abc,\n"
    r = client.post(url, headers=STAFF, json={"csv": bad, "dry_run": False}).json()
    assert not r["ok"] and r["error_count"] == 2 and [e["row"] for e in r["errors"]] == [3, 4]
    assert client.post(url, headers=STAFF, json={"csv": "name,cost\nx,1\n"}).status_code == 400
    r = client.post(url, headers=STAFF, json={"csv": csv_text, "dry_run": False}).json()
    assert r["added"] == 2
    prods = client.get("/api/emart/store/products?include_hidden=true", headers=STAFF).json()["products"]
    towel = [p for p in prods if p["title"] == "Cotton towel"][0]
    full = client.get(f"/api/emart/store/admin/products/{towel['id']}", headers=STAFF).json()
    assert full["price"] == 199 and full["specs"] == {"Size": "70x140 cm", "Material": "Cotton"} and full["highlights"] == ["Soft", "Quick dry"]
    mug = [p for p in prods if p["title"] == "Steel mug"][0]
    assert not mug["active"]
    exp = client.get("/api/emart/store/admin/export/products.csv", headers=STAFF)
    assert exp.status_code == 200 and "Cotton towel" in exp.text and towel["id"] in exp.text
    assert client.get("/api/emart/store/admin/export/products.csv").status_code in (401, 403)
    upd = exp.text.replace("Cotton towel", "Cotton bath towel")
    r = client.post(url, headers=STAFF, json={"csv": upd, "dry_run": False}).json()
    assert r["updated"] == 2 and r["added"] == 0
    assert client.get(f"/api/emart/store/admin/products/{towel['id']}", headers=STAFF).json()["title"] == "Cotton bath towel"
    r = client.post(url, headers=STAFF, json={"csv": "id,title,price\nnope,Mug two,10\n", "dry_run": False}).json()
    assert r["error_count"] == 1 and "No product" in r["errors"][0]["error"]
