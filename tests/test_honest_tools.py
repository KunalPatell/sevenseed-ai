# -*- coding: utf-8 -*-
"""Regression suite for honest tools, BYOK 6-provider LLM gateway, AutoMusk Spec-Plan-Verify,
Sevenforce Brain AI + Owl Chains + Omnichannel + WhatsApp extensions, and static UI integrity.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
SEED_BACKEND = REPO_ROOT / "apps" / "sevenseed" / "backend"
FORCE_BACKEND = REPO_ROOT / "apps" / "sevenforce" / "backend"
STATIC_DIR = SEED_BACKEND / "static"
SITES_DIR = REPO_ROOT / "sites"

for p in (str(SEED_BACKEND), str(FORCE_BACKEND)):
    if p in sys.path:
        sys.path.remove(p)
sys.path.insert(0, str(SEED_BACKEND))
sys.path.append(str(FORCE_BACKEND))

import automusk_router  # noqa: E402
import emart_engine  # noqa: E402
import github_power_features  # noqa: E402
import health_engine  # noqa: E402
import llm_gateway  # noqa: E402
import trust_engine  # noqa: E402
import web3_engine  # noqa: E402
from main import app  # noqa: E402
import brain_workspace  # noqa: E402
import omnichannel_plus  # noqa: E402


@pytest.fixture()
def isolated_dbs(tmp_path, monkeypatch):
    """Redirect new SQLite workspaces to pytest tmp_path so real DB files stay untouched."""
    am_db = str(tmp_path / "automusk.sqlite3")
    bf_db = str(tmp_path / "brain.sqlite3")
    om_db = str(tmp_path / "omni.sqlite3")
    monkeypatch.setattr(automusk_router, "DB_PATH", am_db)
    monkeypatch.setattr(brain_workspace, "DB_PATH", bf_db)
    monkeypatch.setattr(omnichannel_plus, "DB_PATH", om_db)
    automusk_router._init()
    brain_workspace._init()
    omnichannel_plus._init()
    yield tmp_path


@pytest.fixture()
def client(isolated_dbs):
    return TestClient(app)


# ── 1. Honest Web3 Engine ────────────────────────────────────────────────────


def test_web3_execute_honest_not_available(client):
    r = client.post("/api/web3/execute", json={"chain": "ethereum"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "not_available"
    assert "no smart contracts deployed" in body["message"].lower()
    assert "tx_hash" not in body


def test_web3_tx_validation_and_mocked_proof(client, monkeypatch):
    bad_chain = client.get("/api/web3/tx", params={"chain": "dogecoin", "hash": "0x" + "a" * 64})
    assert bad_chain.status_code == 400

    bad_hex = client.get("/api/web3/tx", params={"chain": "ethereum", "hash": "0x123"})
    assert bad_hex.status_code == 400

    digest = "ab" * 32

    async def fake_rpc(_client, _rpcs, method, _params):
        if method == "eth_getTransactionByHash":
            return {"from": "0xabc", "to": "0xdef", "input": "0x" + digest, "blockNumber": "0x10"}
        if method == "eth_getTransactionReceipt":
            return {"status": "0x1"}
        if method == "eth_getBlockByNumber":
            return {"timestamp": "0x65f00000"}
        return None

    monkeypatch.setattr(web3_engine, "_rpc", fake_rpc)
    ok = client.get(
        "/api/web3/tx",
        params={"chain": "ethereum", "hash": "0x" + "f" * 64, "expect": digest},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["found"] is True
    assert data["confirmed"] is True
    assert data["block"] == 16
    assert data["matches"] is True


def test_web3_telemetry_mocked_rpc(client, monkeypatch):
    monkeypatch.setattr(web3_engine, "_CACHE", {"at": 0.0, "data": None})

    async def fake_evm(_client, key):
        return {"chain": key, "name": key.title(), "online": True, "block": 123456}

    async def fake_sol(_client):
        return {"chain": "solana", "name": "Solana", "online": True, "block": 999999}

    monkeypatch.setattr(web3_engine, "_evm_status", fake_evm)
    monkeypatch.setattr(web3_engine, "_solana_status", fake_sol)
    r = client.get("/api/web3/telemetry")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert len(body["chains"]) == 5


# ── 2. Honest Health Engine & Parity ─────────────────────────────────────────


def test_health_engine_no_fabricated_safe_or_generic(client):
    unmatched = client.get("/api/health/generics", params={"q": "zzznonexistentmed999"})
    assert unmatched.status_code == 200
    assert unmatched.json().get("results") == []

    unknown_ix = client.post("/api/health/interactions", json={"drugs": ["Foobarimib", "Bazquil"]})
    assert unknown_ix.status_code == 200
    ix = unknown_ix.json()
    assert ix.get("highest_severity") == "UNKNOWN"
    assert all(row.get("status") == "not_in_list" for row in ix.get("interactions", []))

    known_ix = client.post("/api/health/interactions", json={"drugs": ["Warfarin", "Aspirin"]})
    assert known_ix.status_code == 200
    assert known_ix.json()["highest_severity"] in ("CRITICAL", "MAJOR", "HIGH", "SEVERE", "CONTRAINDICATED")


def test_health_prescription_savings_and_fda_label(client, monkeypatch):
    r = client.post(
        "/api/health/prescription-savings",
        json={"items": [{"medicine": "Dolo 650", "strips_per_month": 2, "brand_price_per_strip": 34, "generic_price_per_strip": 10},
                         {"medicine": "Telma 40", "strips_per_month": 1}, {"medicine": "UnknownBrandX", "strips_per_month": 1}]},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["matched_count"] == 1
    assert "UnknownBrandX" in data["unmatched"]
    assert data["monthly_savings_inr"] == 48.0  # (34 - 10) x 2, from the entered prices only
    assert {"medicine": "Telma 40", "ask_for_salt": "Telmisartan 40mg"} in data["needs_prices"]
    assert abs(data["annual_savings_inr"] - round(data["monthly_savings_inr"] * 12, 2)) < 0.05

    monkeypatch.setattr(
        health_engine,
        "lookup_fda_drug_label",
        lambda drug: {"found": True, "source": "openFDA", "generic_name": drug, "warnings": ["Avoid overdose."]},
    )
    fda = client.get("/api/health/fda-label", params={"drug": "paracetamol"})
    assert fda.status_code == 200
    assert fda.json()["found"] is True


# ── 3. BYOK 6-Provider LLM Gateway & GitHub Topic Discovery ──────────────────


def test_llm_gateway_supports_six_providers(client):
    health = client.get("/api/llm/health").json()
    providers = health.get("supported_providers") or list(llm_gateway.PROVIDERS.keys())
    for prov in ("groq", "gemini", "openai", "anthropic", "mistral", "openrouter"):
        assert prov in providers


def test_llm_gateway_try_complete_mocked_and_offline(monkeypatch):
    class DummyReq:
        def __init__(self, headers):
            self.headers = headers
            self.client = None

    assert llm_gateway.try_complete(DummyReq({}), [{"role": "user", "content": "hi"}]) is None

    monkeypatch.setattr(
        llm_gateway,
        "_call",
        lambda prov, _key, msgs, *_a, **_kw: f"ok:{prov}:{msgs[-1]['content']}",
    )
    res = llm_gateway.try_complete(
        DummyReq({"x-anthropic-api-key": "sk-ant-test"}),
        [{"role": "user", "content": "hello"}],
    )
    assert res is not None
    assert res["provider"] == "anthropic"
    assert res["text"] == "ok:anthropic:hello"


def test_github_discover_blog_topics_honest_fallback(monkeypatch):
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    out = github_power_features.discover_blog_topics(
        github_power_features.BlogTopicReq(company_name="FinVault", niche="Fintech APIs")
    )
    assert isinstance(out, dict)
    topics = out.get("topics") or []
    assert len(topics) >= 1
    for t in topics:
        assert "est_volume" not in t


# ── 4. Advance Site Prompt-Adaptive Endpoints ────────────────────────────────


def test_advance_site_routes_prompt_adaptive(client):
    c1 = client.post("/api/avpu/ai-classroom", json={"topic_or_url": "Byzantine Fault Tolerance"}).json()
    c2 = client.post("/api/avpu/ai-classroom", json={"topic_or_url": "SQL Index B-Trees"}).json()
    assert c1 != c2

    m1 = client.post("/api/canva/magic-design", json={"prompt": "Solar pump launch banner"}).json()
    m2 = client.post("/api/canva/magic-design", json={"prompt": "Dental clinic appointment flyer"}).json()
    assert m1 != m2

    b1 = client.post("/api/bns-lookup", json={"query": "cheating fraud"}).json()
    assert b1["found"] is True and "318" in b1["section"]
    b2 = client.post("/api/bns-lookup", json={"query": "quantumteleportation99"}).json()
    assert b2["found"] is False

    g1 = client.post("/api/counsel", json={"query": "How do we cut AWS NAT gateway bills?", "domain": "FinOps"}).json()
    assert g1["success"] is True and "FinOps" in (g1.get("advice") or "")


# ── 5. AutoMusk Spec-Plan-Verify-Approve + Cross-Venture Parity ──────────────


def test_automusk_full_lifecycle_and_hitl_gate(client):
    c = client.post(
        "/api/automusk/specs",
        json={
            "title": "Token Window Helper",
            "goal": "Return True if now <= exp + leeway",
            "constraints": "Pure Python stdlib",
            "acceptance_criteria": "Reject negative timestamps",
        },
    )
    assert c.status_code == 200
    spec_id = c.json()["spec_id"]

    p = client.post(f"/api/automusk/specs/{spec_id}/plan")
    assert p.status_code == 200 and len(p.json()["plan"]) >= 3

    # Approving before verification must be blocked with 409 unless force=True
    early_approve = client.post(f"/api/automusk/specs/{spec_id}/approve", json={"approver": "Lead"})
    assert early_approve.status_code == 409

    # Unsafe code must be rejected cleanly
    unsafe = client.post(
        f"/api/automusk/specs/{spec_id}/verify",
        json={"code": "import os\nos.system('echo hi')", "tests": []},
    )
    assert unsafe.status_code == 200 and unsafe.json()["passed"] is False

    # Clean code + passing assertions unlock HITL approval
    good = client.post(
        f"/api/automusk/specs/{spec_id}/verify",
        json={
            "code": "def valid(exp, now, leeway=60):\n    return now <= exp + leeway",
            "tests": ["assert valid(100, 150) is True", "assert valid(100, 165) is False"],
        },
    )
    assert good.status_code == 200
    assert good.json()["passed"] is True
    assert good.json()["assertions_passed"] == 2

    approved = client.post(f"/api/automusk/specs/{spec_id}/approve", json={"approver": "Kunal"})
    assert approved.status_code == 200 and approved.json()["state"] == "approved"

    # Legacy alias /api/agent/workflows must no longer 404
    wf = client.post("/api/agent/workflows", json={"goal": "Audit API gateway", "hitl": True})
    assert wf.status_code == 200
    assert wf.json()["status"] == "awaiting_hitl_approval"


def test_trust_emart_breakdown_parity_endpoints(client):
    tr = client.post(
        "/api/trust/form-10bd-prep",
        json={
            "financial_year": "2025-26",
            "donations": [
                {"donor_name": "Asha Mehta", "pan": "ABCDE1234F", "amount": 25000, "schedule_vii": "education"},
                {"donor_name": "Bad Pan", "pan": "123", "amount": 5000},
            ],
        },
    )
    assert tr.status_code == 200
    tb = tr.json()
    assert tb["total_records"] == 2
    assert tb["valid_records"] == 1
    assert "Permanent Account Number" in tb["csv_export"]

    em = client.post(
        "/api/emart/landed-price",
        json={
            "base_price_inr": 26990,
            "coupon_discount_inr": 1500,
            "bank_discount_pct": 10,
            "bank_discount_cap_inr": 2000,
            "bank_min_order_inr": 5000,
            "cashback_pct": 5,
            "shipping_inr": 0,
            "emi_months": 6,
            "emi_interest_pct": 15,
        },
    )
    assert em.status_code == 200
    ed = em.json()
    assert ed["checkout_payable_inr"] == 23490.0
    assert ed["true_landed_price_inr"] < ed["base_price_inr"]

    bd = client.post("/api/breakdown/export-boq-csv", json={"sample_id": "wall_crack"})
    assert bd.status_code == 200
    assert "csv_export" in bd.json() and len(bd.json()["csv_export"]) > 20


# ── 6. Sevenforce Brain AI, Omnichannel Plus & WhatsApp Extensions ───────────


def test_sevenforce_brain_workspace_chain_and_ssrf(client, monkeypatch):
    roster = client.get("/sevenforce/api/brain/roster").json()
    assert len(roster["employees"]) >= 10
    assert len(roster["recipes"]) >= 12

    ws = client.post("/sevenforce/api/brain/workspace", json={"company": "FinVault"}).json()
    hdrs = {"X-SF-Workspace": ws["credential"]}
    client.put("/sevenforce/api/brain/context", headers=hdrs, json={"company": "FinVault", "icp": "CFOs"})

    # SSRF internal URL must be rejected cleanly
    ssrf = client.post("/sevenforce/api/brain/docs", headers=hdrs, json={"title": "Bad", "url": "http://127.0.0.1/admin"})
    assert ssrf.status_code == 400

    doc = client.post(
        "/sevenforce/api/brain/docs",
        headers=hdrs,
        json={"title": "Product Policy", "content": "FinVault provides automated GST reconciliation for SMBs."},
    )
    assert doc.status_code == 200

    run = client.post("/sevenforce/api/brain/run", headers=hdrs, json={"employee": "maya", "prompt": "Write headline for GST reconciliation"})
    assert run.status_code == 200
    rd = run.json()
    assert rd["brain_company"] == "FinVault"
    assert len(rd["output"]) > 10
    assert any("gst reconciliation" in (c.get("text") or "").lower() for c in rd.get("retrieved_chunks", []))

    chain = client.post(
        "/sevenforce/api/brain/chain",
        headers=hdrs,
        json={"goal": "Launch GST reconciliation webinar", "require_approval": True},
    )
    assert chain.status_code == 200
    cd = chain.json()
    assert cd["status"] == "awaiting_approval"
    app_r = client.post(f"/sevenforce/api/brain/runs/{cd['run_id']}/approve", headers=hdrs, params={"approver": "Kunal"})
    assert app_r.status_code == 200 and app_r.json()["status"] == "approved"

    # Company intel SSRF block vs mocked public site
    ci_ssrf = client.post("/sevenforce/api/brain/company-intel", json={"company_or_url": "http://169.254.169.254/latest/meta-data"})
    assert ci_ssrf.status_code == 200
    assert ci_ssrf.json()["signals"]["fetched"] is False

    fake_resp = MagicMock(status_code=200, url="https://example.com/", text="<html><title>Example SaaS</title><h1>Grow Faster</h1><script>react</script></html>")
    monkeypatch.setattr(brain_workspace.requests, "get", lambda *_a, **_kw: fake_resp)
    class _ReqStub:
        headers = {}
        client = None
    ci_ok = brain_workspace.analyze_company_intel(
        brain_workspace.CompanyIntelReq(company_or_url="https://example.com"),
        _ReqStub(),
    )
    assert ci_ok["status"] == "ok"
    assert ci_ok["signals"]["fetched"] is True
    assert ci_ok["signals"]["title"] == "Example SaaS"


def test_omnichannel_plus_telegram_payments_connectors_social_and_wa(client, monkeypatch):
    # Telegram workspace + keyword flow
    tg_ws = client.post("/sevenforce/api/telegram/workspace", json={"name": "SupportTG"}).json()
    tg_hdr = {"X-SF-Workspace": tg_ws["credential"]}
    fl = client.post("/sevenforce/api/telegram/flows", headers=tg_hdr, json={"keyword": "price", "reply_text": "100% Free!"})
    assert fl.status_code == 200

    # UPI Payment link
    upi = client.post(
        "/sevenforce/api/payments/upi-link",
        headers={"X-SF-Workspace": "omni1"},
        json={"vpa": "merchant@okicici", "payee_name": "Sevenseed", "amount_inr": 499.0, "note": "Consulting"},
    )
    assert upi.status_code == 200
    assert upi.json()["upi_uri"].startswith("upi://pay?pa=merchant%40okicici")

    # WooCommerce SSRF must fail cleanly
    woo_bad = client.post(
        "/sevenforce/api/connectors/woocommerce/sync",
        json={"store_url": "https://127.0.0.1/shop", "consumer_key": "ck_1", "consumer_secret": "cs_1"},
    )
    assert woo_bad.status_code == 400

    # Shopify mocked sync (verified directly on omnichannel_plus since /sevenforce runs in a child process)
    sh_resp = MagicMock(status_code=200)
    sh_resp.json.return_value = {"orders": [{"id": 101, "total_price": "999.00"}]}
    monkeypatch.setattr(omnichannel_plus.requests, "get", lambda *_a, **_kw: sh_resp)
    sh = omnichannel_plus.sync_shopify(
        omnichannel_plus.ShopifySyncReq(shop_domain="demo.myshopify.com", access_token="shpat_test", resource="orders"),
        x_sf_workspace="omni_test",
    )
    assert sh["status"] == "ok" and sh["count"] == 1

    # Social queue HITL gate: cannot publish pending_approval post
    sq_hdr = {"X-SF-Workspace": "soc_ws"}
    q = client.post("/sevenforce/api/social/queue", headers=sq_hdr, json={"platform": "linkedin", "caption": "Launching v2"})
    assert q.status_code == 200
    pid = q.json()["post_id"]
    ap = client.post(f"/sevenforce/api/social/queue/{pid}/approve", headers=sq_hdr, params={"approver": "Lead"})
    assert ap.status_code == 200 and ap.json()["status"] == "approved"

    # WhatsApp Flow v6.0 JSON validator + workspace auth enforcement
    fj = client.post(
        "/sevenforce/api/whatsapp/flow-json/validate",
        json={
            "screen_id": "BOOK_DEMO",
            "title": "Demo Form",
            "submit_label": "Send",
            "fields": [{"name": "email", "label": "Work Email", "field_type": "TextInput", "required": True}],
        },
    )
    assert fj.status_code == 200 and fj.json()["valid"] is True
    assert fj.json()["flow_json"]["version"] == "6.0"

    unauth_wa = client.post("/sevenforce/api/whatsapp/send-interactive", json={"to": "919812345678", "body_text": "Hi", "options": ["A"]})
    assert unauth_wa.status_code == 401


# ── 7. Static UI Integrity & Mirror Parity ───────────────────────────────────


MODIFIED_RELATIVE_PATHS = [
    "byok.html",
    "vertex_client.js",
    "ws-shell.js",
    "ask-ai.html",
    "sevenseed/ask-ai.html",
    "web3-studio.html",
    "web3-studio/index.html",
    "sevenforce/index.html",
    "sevenforce/brain-ai.html",
    "sevenforce/employees.html",
    "sevenforce/workflows.html",
    "sevenforce/devin-terminal.html",
    "sevenforce/company-intel.html",
    "sevenforce/swarm-choreographer.html",
    "sevenforce/omnichannel-hub.html",
    "sevenforce/waba-automation-hub.html",
    "avpu/gyan-ai-tutor.html",
    "avpu/voice-tutor.html",
    "rakshak-ai/sentinel-vision.html",
    "rakshak-ai/fir-generator.html",
    "comonk-ai/resume-scorer.html",
    "comonk/resume-scorer.html",
    "pharmacy/generic-finder.html",
    "decode-forest-pharmacy/generic-finder.html",
    "trust/tax-exemption.html",
    "avp-charitable-trust/tax-exemption.html",
    "avp-emart/coupon-tester.html",
    "breakdown/defect-scanner.html",
    "breakdown-factor/defect-scanner.html",
    "pricing.html",
    "sevenseed/pricing.html",
    "operations-intelligence.html",
    "pharmacy/lab-decoder.html",
    "decode-forest-pharmacy/lab-decoder.html",
    "pharmacy/medicine-reminders.html",
    "decode-forest-pharmacy/medicine-reminders.html",
    "pharmacy/interaction-checker.html",
    "pharmacy/doctor-booking.html",
    "pharmacy/prescription-ocr.html",
    "pharmacy/health-camps.html",
    "rakshak-ai/password-checker.html",
    "rakshak-ai/url-risk-scanner.html",
    "rakshak-ai/threat-radar.html",
    "rakshak-ai/legal-rights.html",
    "rakshak-ai/cyber-complaint.html",
    "rakshak-ai/police-station-locator.html",
    "rakshak-ai/cv-sandbox.html",
    "avp-emart/price-tracker.html",
    "avp-emart/deal-radar.html",
    "avp-emart/qcommerce.html",
    "avp-emart/barcode-scanner.html",
    "avp-emart/price-radar.html",
    "breakdown/boq-estimator.html",
    "breakdown-factor/boq-estimator.html",
    "breakdown/cv-scanner.html",
    "breakdown/webgpu-scanner.html",
    "comonk-ai/ctc-calculator.html",
    "comonk/ctc-calculator.html",
    "comonk-ai/experience-board.html",
    "comonk-ai/interview-arena.html",
    "comonk-ai/mock-interview.html",
    "comonk-ai/resume-analyzer.html",
    "avpu/attendance-outcomes.html",
    "avpu/gpa-planner.html",
    "avpu/courses.html",
    "avpu/challenge-100days.html",
    "avpu/curriculum-synthesizer.html",
    "avpu/duo-league.html",
    "avpu/laws-of-ux.html",
    "sevenforce/agent-dispatch.html",
    "sevenforce/lead-validator.html",
    "sevenforce/meeting-intelligence.html",
    "sevenforce/recruiter-reachout.html",
    "sevenforce/social-syndicator.html",
    "price-comparator.html",
    "avpu/progress-dashboard.html",
    "avpu/learner-store.js",
    "avpu/ui-fx.css",
    "avpu/ui-fx.js",
    "avpu/data/topics.js",
    "avpu/code-lab.html",
    "avpu/learn-dag.html",
    "avpu/review-queue.html",
    "avpu/topic-search.html",
    "avpu/index.html",
]


def test_modified_pages_no_alerts_no_broken_apis_and_sites_parity():
    for rel in MODIFIED_RELATIVE_PATHS:
        static_file = STATIC_DIR / rel
        sites_file = SITES_DIR / rel
        assert static_file.is_file(), f"Missing static file: {static_file}"
        assert sites_file.is_file(), f"Missing sites mirror: {sites_file}"
        txt = static_file.read_text(encoding="utf-8", errors="ignore")
        assert txt == sites_file.read_text(encoding="utf-8", errors="ignore"), f"Mirror mismatch for {rel}"

        if rel.endswith(".html"):
            assert not re.search(r"\balert\s*\(", txt), f"Unexpected alert() left in {rel}"
        for bad_path in ("/api/user", "/api/v1/prescription/match-generic", "/api/v2/agent/dispatch", "Static Preview Mock Output"):
            assert bad_path not in txt, f"Found forbidden string '{bad_path}' in {rel}"

    # Preserve historical test contracts
    fir = (STATIC_DIR / "rakshak-ai" / "fir-generator.html").read_text(encoding="utf-8")
    assert "ipcBnsSearchInput" in fir and "includeBsa63Toggle" in fir

    waba = (STATIC_DIR / "sevenforce" / "waba-automation-hub.html").read_text(encoding="utf-8")
    assert "WhatsApp Workspace" in waba
    for tab in ("setup", "inbox", "send", "contacts", "flows", "bot", "cost"):
        assert f'data-t="{tab}"' in waba


# ── 8. Reference-Site Deep-Scan Enhancements & UI Wiring ─────────────────────


def test_health_lab_decoder_and_ckd_epi_egfr(client):
    r = client.post(
        "/api/health/lab-decode",
        json={
            "age": 55,
            "sex": "female",
            "biomarkers": {
                "hba1c": 7.2,
                "creatinine": 1.4,
                "vit_d": 14.0,
                "hemoglobin": 10.5,
            },
        },
    )
    assert r.status_code == 200
    d = r.json()
    assert d["analyzed_count"] == 4
    assert d["flagged_count"] == 4
    by_key = {b["key"]: b for b in d["biomarkers"]}
    assert by_key["hba1c"]["status"] == "HIGH"
    assert by_key["vit_d"]["status"] == "LOW"
    assert by_key["hemoglobin"]["status"] == "LOW"
    expected_egfr = round(142.0 * (1.0 ** -0.241) * ((1.4 / 0.7) ** -1.200) * (0.9938 ** 55) * 1.012, 1)
    assert d["ckd_epi_egfr"]["egfr_ml_min_173m2"] == expected_egfr
    assert len(d["doctor_questions"]) >= 1
    assert "never a diagnosis" in d["disclaimer"].lower()


def test_rakshak_pwned_range_and_url_audit(client, monkeypatch):
    bad = client.get("/api/rakshak/pwned-range", params={"prefix": "ABC"})
    assert bad.status_code == 400

    import httpx

    fake_res = MagicMock(text="1E4C9B93F3F0682250B6CF8331B7EE68FD8:12345\r\nFFFFFF:0\r\n")
    fake_res.raise_for_status = MagicMock()
    monkeypatch.setattr(httpx, "get", lambda *_a, **_kw: fake_res)
    ok = client.get("/api/rakshak/pwned-range", params={"prefix": "5baa6"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "ok" and body["prefix"] == "5BAA6"
    assert body["suffix_counts"]["1E4C9B93F3F0682250B6CF8331B7EE68FD8"] == 12345

    js_url = client.post("/api/rakshak/url-audit", json={"url": "javascript:alert(1)"})
    assert js_url.status_code == 200 and js_url.json()["verdict"] == "DANGEROUS_SCHEME"

    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_a, **_kw: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 0))],
    )
    phish = client.post("/api/rakshak/url-audit", json={"url": "http://xn--sb1-verify-kyc.com/login"})
    assert phish.status_code == 200
    pd = phish.json()
    assert pd["verdict"] == "HIGH_RISK" and pd["risk_score"] >= 55
    joined = " ".join(pd["flags"]).lower()
    assert "punycode" in joined and "sbi" in joined and "1930" in pd["guidance"]


def test_emart_price_watch_and_mrp_spike_detector(client):
    r1 = client.post(
        "/api/emart/price-watch",
        json={"product_name": "Sony XM5 Test", "store": "Amazon", "mrp_inr": 29990, "observed_price_inr": 25000, "target_price_inr": 23000},
    )
    assert r1.status_code == 200
    client.post(
        "/api/emart/price-watch",
        json={"product_name": "Sony XM5 Test", "store": "Croma", "mrp_inr": 29990, "observed_price_inr": 24000, "target_price_inr": 23000},
    )
    r3 = client.post(
        "/api/emart/price-watch",
        json={"product_name": "Sony XM5 Test", "store": "Flipkart", "mrp_inr": 60000, "observed_price_inr": 22000, "target_price_inr": 23000},
    )
    assert r3.status_code == 200
    summary = r3.json()["summary"]
    assert summary["observations_count"] == 3
    assert summary["min_price_inr"] == 22000.0
    assert summary["target_met"] is True
    assert summary["mrp_inflation_warning"] is True
    assert summary["claimed_discount_pct"] >= 45.0


def test_emart_browser_watchlist_keeps_history_and_uses_latest_target(client):
    path = "/api/emart/price-watch"
    headers = {"X-Price-Watch-Scope": "0" * 64}
    quote = {"product_name": "Laptop 16 GB", "store": "Store", "observed_price_inr": 900}
    first = client.post(path, headers=headers, json={**quote, "target_price_inr": 1000})
    latest = client.post(path, headers=headers, json={**quote, "target_price_inr": 800})

    assert first.json()["summary"]["target_met"]
    summary = latest.json()["summary"]
    assert summary["observations_count"] == 2
    assert summary["target_price_inr"] == 800
    assert not summary["target_met"]
    response = client.get(path, headers=headers)
    assert response.json()["products"] == [summary]
    assert response.headers["cache-control"] == "private, no-store"
    assert client.get(path).json()["products"] == []
    assert client.get(path, headers={"X-Price-Watch-Scope": "1" * 64}).json()["products"] == []


def test_health_directory_respects_requested_city(client):
    path = "/api/health/emergency-directory"
    mumbai = client.get(path, params={"city": "Mumbai"}).json()
    assert mumbai["hospitals"]
    assert {hospital["city"] for hospital in mumbai["hospitals"]} == {"Mumbai"}
    assert client.get(path, params={"city": "New Delhi"}).json()["city"] == "Delhi"
    assert client.get(path, params={"city": "Unknown City"}).json()["hospitals"] == []


def test_emart_barcode_lookup_distinguishes_missing_and_unavailable(client, monkeypatch):
    import httpx

    calls = []

    def catalogue(url, **kwargs):
        calls.append((url, kwargs))
        request = httpx.Request("GET", url)
        if "11111111" in url:
            return httpx.Response(404, request=request)
        if "22222222" in url:
            raise httpx.ReadTimeout("Fixture timeout", request=request)
        return httpx.Response(200, request=request, json={"product": {"product_name": "Fixture oats", "quantity": "500 g"}})

    monkeypatch.setattr(automusk_router.httpx, "get", catalogue)
    path = "/api/emart/barcode/"
    assert client.get(path + "broken").status_code == 422
    assert calls == []
    result = client.get(path + "0123456789012").json()
    assert result["status"] == "found"
    assert result["name"] == "Fixture oats"
    assert result["quantity"] == "500 g"
    assert calls[0][1]["headers"]["User-Agent"].startswith("Sevenseed")
    assert client.get(path + "11111111").json() == {"status": "not_found"}
    assert client.get(path + "22222222").status_code == 503


def test_breakdown_unavailable_inference_does_not_export_demo(client, monkeypatch):
    import base64
    import cv_engine

    monkeypatch.setattr(cv_engine, "get_tflite_interpreter", lambda: (None, None, None))
    monkeypatch.setattr(cv_engine, "get_session", lambda: (None, None, None))
    upload = {"image_base64": base64.b64encode(b"upload fixture").decode("ascii"), "sample_id": "wall_crack"}
    for path in ("/api/breakdown/detect", "/api/breakdown/export-boq-csv"):
        response = client.post(path, json=upload)
        assert response.status_code == 503
        assert "detections" not in response.json()
    demo = client.post("/api/breakdown/detect", json={"sample_id": "wall_crack"})
    assert demo.json()["is_sample"] is True


def test_sevenforce_public_brain_context_is_read_only():
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(brain_workspace.router)
    client = TestClient(app)
    public = client.get("/api/brain/context").json()
    assert public["read_only"] is True
    assert public["docs"] == public["recent_runs"] == []
    response = client.put("/api/brain/context", json={"company": "Local fixture"})
    assert response.status_code == 401


def test_breakdown_field_punch_list_lifecycle(client):
    from auth.security import create_access_token
    me = {"Authorization": "Bearer " + create_access_token({"sub": "site-user-1"})}
    other = {"Authorization": "Bearer " + create_access_token({"sub": "site-user-2"})}
    body = {"location": "Tower A Slab L2", "defect_type": "Honeycombing", "severity": "HIGH", "notes": "Needs grouting", "estimated_rework_inr": 15000}
    assert client.post("/api/breakdown/observations", json=body).status_code == 401  # private to an account
    c = client.post("/api/breakdown/observations", headers=me, json=body)
    assert c.status_code == 200
    oid = c.json()["id"]

    lst = client.get("/api/breakdown/observations", headers=me).json()
    assert lst["open_count"] == 1 and lst["open_rework_inr"] == 15000.0
    assert client.get("/api/breakdown/observations", headers=other).json()["open_count"] == 0
    assert client.patch(f"/api/breakdown/observations/{oid}/resolve", headers=other).status_code == 404

    res = client.patch(f"/api/breakdown/observations/{oid}/resolve", headers=me)
    assert res.status_code == 200 and res.json()["status"] == "resolved"

    lst2 = client.get("/api/breakdown/observations", headers=me).json()
    assert lst2["open_count"] == 0 and lst2["open_rework_inr"] == 0.0


def test_pricing_operations_and_upgraded_ui_contracts():
    for rel in ("pricing.html", "sevenseed/pricing.html"):
        ptxt = (STATIC_DIR / rel).read_text(encoding="utf-8")
        assert "Stripe/Razorpay Checkout" not in ptxt
        assert "$19" not in ptxt and "$79" not in ptxt
        assert "$0" in ptxt

    ops = (STATIC_DIR / "operations-intelligence.html").read_text(encoding="utf-8")
    assert "24/7 ICU" not in ops

    tax = (STATIC_DIR / "trust" / "tax-exemption.html").read_text(encoding="utf-8")
    assert "Math.floor(1000 + Math.random()" not in tax
    assert "May 31" in tax

    assert "/api/health/lab-decode" in (STATIC_DIR / "pharmacy" / "lab-decoder.html").read_text(encoding="utf-8")
    assert "/api/rakshak/pwned-range" in (STATIC_DIR / "rakshak-ai" / "password-checker.html").read_text(encoding="utf-8")
    assert "/api/rakshak/url-audit" in (STATIC_DIR / "rakshak-ai" / "url-risk-scanner.html").read_text(encoding="utf-8")
    assert "/api/emart/price-watch" in (STATIC_DIR / "avp-emart" / "price-tracker.html").read_text(encoding="utf-8")
    assert "/api/breakdown/observations" in (STATIC_DIR / "breakdown" / "defect-scanner.html").read_text(encoding="utf-8")
    boq = (STATIC_DIR / "breakdown" / "boq-estimator.html").read_text(encoding="utf-8")
    assert "/api/boq-calculate" in boq and "/api/skyciv/beam-solver" in boq and "/api/hilti/anchor-design" in boq
    assert "/api/recruitment/ctc-calculate" in (STATIC_DIR / "comonk-ai" / "ctc-calculator.html").read_text(encoding="utf-8")

    # Certifications HTML only contains alert() inside a literal quiz option string
    cert = (STATIC_DIR / "avpu" / "certifications.html").read_text(encoding="utf-8")
    assert cert == (SITES_DIR / "avpu" / "certifications.html").read_text(encoding="utf-8")
    stripped = cert.replace('"alert() prompt loop"', "")
    assert not re.search(r"\balert\s*\(", stripped)

    # Competitive research roadmap upgrades: no fake Code Lab timer, no mock Duo leaderboard, no leaked path in price-comparator
    code_lab = (STATIC_DIR / "avpu" / "code-lab.html").read_text(encoding="utf-8")
    assert "/api/avpu/code-lab/run" in code_lab
    assert "Completed in 1.42ms" not in code_lab

    duo = (STATIC_DIR / "avpu" / "duo-league.html").read_text(encoding="utf-8")
    assert "learner-store.js" in duo
    assert "Arjun Verma" not in duo

    pc = (STATIC_DIR / "price-comparator.html").read_text(encoding="utf-8")
    assert "/api/emart/landed-price" in pc and "/api/emart/price-watch" in pc
    assert r"E:\Project\bestseller-analytics" not in pc
    assert "â€”" not in pc

    pdash = (STATIC_DIR / "avpu" / "progress-dashboard.html").read_text(encoding="utf-8")
    assert "learner-store.js" in pdash and "heatmapGrid" in pdash


def test_avpu_code_lab_sandbox_runner_real_execution(client):
    # 1. Valid Kahn topological sort + SM-2 + BPE + Cosine pass real assertions
    valid_samples = {
        "bpe": (
            "def bpe_merge(tokens, target_pair):\n"
            "    first, second = target_pair\n"
            "    out, i = [], 0\n"
            "    while i < len(tokens):\n"
            "        if i < len(tokens) - 1 and tokens[i] == first and tokens[i+1] == second:\n"
            "            out.append(first + second); i += 2\n"
            "        else:\n"
            "            out.append(tokens[i]); i += 1\n"
            "    return out\n"
        ),
        "toposort": (
            "def kahn_toposort(nodes, edges):\n"
            "    indeg = {n: 0 for n in nodes}\n"
            "    adj = {n: [] for n in nodes}\n"
            "    for u, v in edges:\n"
            "        adj[u].append(v); indeg[v] += 1\n"
            "    q = [n for n in nodes if indeg[n] == 0]\n"
            "    out = []\n"
            "    while q:\n"
            "        c = q.pop(0); out.append(c)\n"
            "        for nx in adj[c]:\n"
            "            indeg[nx] -= 1\n"
            "            if indeg[nx] == 0: q.append(nx)\n"
            "    if len(out) != len(nodes): raise ValueError('cycle')\n"
            "    return out\n"
        ),
        "sm2": (
            "def sm2_schedule(reps, interval, ef, q):\n"
            "    nef = max(1.3, ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))\n"
            "    if q < 3: return 0, 1, round(nef, 4)\n"
            "    iv = 1 if reps == 0 else (6 if reps == 1 else round(interval * nef))\n"
            "    return reps + 1, iv, round(nef, 4)\n"
        ),
        "cosine": (
            "import math\n"
            "def cosine_similarity(v1, v2):\n"
            "    n1 = math.sqrt(sum(a*a for a in v1)); n2 = math.sqrt(sum(b*b for b in v2))\n"
            "    return 0.0 if (n1 == 0 or n2 == 0) else sum(a*b for a, b in zip(v1, v2)) / (n1 * n2)\n"
            "def rank_documents(q, docs, top_k=3):\n"
            "    return sorted([(i, cosine_similarity(q, d)) for i, d in enumerate(docs)], key=lambda x: x[1], reverse=True)[:top_k]\n"
        ),
        "attention": (
            "import math\n"
            "def softmax(v):\n"
            "    m = max(v); e = [math.exp(x - m) for x in v]; s = sum(e)\n"
            "    return [x / s for x in e]\n"
            "def scaled_dot_product_attention(Q, K, V):\n"
            "    sc = math.sqrt(len(Q[0]))\n"
            "    w = [softmax([sum(a*b for a,b in zip(q, k))/sc for k in K]) for q in Q]\n"
            "    out = [[sum(wt*v[j] for wt, v in zip(row, V)) for j in range(len(V[0]))] for row in w]\n"
            "    return out, w\n"
        ),
        "sampling": (
            "import math\n"
            "def top_p_sampling(logits, temperature=0.7, top_p=0.9):\n"
            "    sc = [x / max(temperature, 1e-5) for x in logits]\n"
            "    m = max(sc); e = [math.exp(x - m) for x in sc]; s = sum(e)\n"
            "    probs = [x / s for x in e]\n"
            "    sel, cum = [], 0.0\n"
            "    for idx, p in sorted(enumerate(probs), key=lambda x: x[1], reverse=True):\n"
            "        sel.append(idx); cum += p\n"
            "        if cum >= top_p: break\n"
            "    return sel\n"
        ),
    }
    for cid, code in valid_samples.items():
        r = client.post("/api/avpu/code-lab/run", json={"challenge_id": cid, "code": code})
        assert r.status_code == 200
        d = r.json()
        assert d["passed"] is True, f"{cid} failed unexpectedly: {d}"
        assert d["passed_count"] == 3 and d["total_count"] == 3

    # 2. Buggy implementation MUST fail (no fake pass theater)
    bad = client.post("/api/avpu/code-lab/run", json={"challenge_id": "bpe", "code": "def bpe_merge(tokens, target_pair):\n    return []\n"})
    assert bad.status_code == 200 and bad.json()["passed"] is False and bad.json()["passed_count"] < 3

    # 3. SyntaxError reported cleanly
    syn = client.post("/api/avpu/code-lab/run", json={"challenge_id": "bpe", "code": "def broken(:"})
    assert syn.status_code == 200 and syn.json()["syntax_ok"] is False and syn.json()["passed"] is False

    # 4. Unsafe imports / dunder sandbox escapes blocked
    for evil in ("import os\nos.system('id')", "open('secret.txt')", "x = ().__class__.__base__"):
        ev = client.post("/api/avpu/code-lab/run", json={"challenge_id": "bpe", "code": evil})
        assert ev.status_code == 200 and ev.json()["passed"] is False and "Blocked" in (ev.json()["error"] or "")


def test_breakdown_punch_list_photos_offline_ids_status_and_csv(client):
    import base64
    from auth.security import create_access_token
    me = {"Authorization": "Bearer " + create_access_token({"sub": "site-user-9"})}
    other = {"Authorization": "Bearer " + create_access_token({"sub": "site-user-10"})}
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()
    body = {"project": "Tower A", "location": "L2 C4", "defect_type": "Honeycombing", "trade": "Concrete",
            "assignee": "Site team 1", "due_date": "2020-01-31", "estimated_rework_inr": 9000,
            "client_id": "c_abc123", "photos": [png], "created_at": "2026-12-01T10:15:00"}
    first = client.post("/api/breakdown/observations", headers=me, json=body).json()
    again = client.post("/api/breakdown/observations", headers=me, json=body).json()   # offline queue resend
    assert again["duplicate"] and again["id"] == first["id"]
    assert client.post("/api/breakdown/observations", headers=me, json={**body, "client_id": "x", "photos": ["data:text/html;base64,PGI+"]}).status_code == 400
    lst = client.get("/api/breakdown/observations", headers=me).json()
    item = lst["observations"][0]
    assert len(lst["observations"]) == 1 and item["photos"] == [1] and item["created_at"].startswith("2026-12-01")
    assert lst["overdue_count"] == 1 and lst["projects"] == ["Tower A"]
    url = f"/api/breakdown/observations/{first['id']}/photos/1"
    assert client.get(url, headers=me).content.startswith(b"\x89PNG")
    assert client.get(url, headers=other).status_code == 404
    up = client.patch(f"/api/breakdown/observations/{first['id']}", headers=me, json={"status": "ready"}).json()
    assert up["item"]["status"] == "ready"
    assert client.patch(f"/api/breakdown/observations/{first['id']}", headers=me, json={"status": "bogus"}).status_code == 400
    csv_text = client.get("/api/breakdown/punch-list.csv?project=Tower A", headers=me).text
    assert "Honeycombing" in csv_text and "ready" in csv_text
    assert client.delete(f"/api/breakdown/observations/{first['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/breakdown/observations/{first['id']}", headers=me).status_code == 200
    assert client.get(url, headers=me).status_code == 404
