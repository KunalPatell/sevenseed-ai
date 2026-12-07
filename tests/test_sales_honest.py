"""Lead email checker and cold email writer must never invent results."""
import os, sys
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "apps", "sevenseed", "backend"))


@pytest.fixture()
def client(monkeypatch):
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "MISTRAL_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    import frontier_ventures as fv
    app = FastAPI()
    app.include_router(fv.router)
    return TestClient(app)


def test_invalid_and_disposable_addresses(client):
    assert client.post("/api/sales/validate-email", json={"email": "bad@@x"}).json()["verdict"] == "DO_NOT_SEND"
    d = client.post("/api/sales/validate-email", json={"email": "a@mailinator.com"}).json()
    assert d["status"] == "DISPOSABLE" and "deliverability_score" not in d


def test_valid_domain_reports_checks_not_invented_scores(client, monkeypatch):
    import dns.resolver

    class MX:
        def __init__(self, h, p): self.exchange, self.preference = h + ".", p
    monkeypatch.setattr(dns.resolver, "resolve", lambda d, t, lifetime=6: [MX("mx2.example.com", 20), MX("mx1.example.com", 10)])
    d = client.post("/api/sales/validate-email", json={"email": "info@example.com"}).json()
    assert d["primary_mx_server"] == "mx1.example.com" and d["mx_count"] == 2
    assert d["verdict"] == "OK_BUT_SHARED_INBOX" and d["checks"]["personal_address"] is False
    assert "bounce_risk" not in d and "cannot confirm" in d["note"]


def test_outreach_without_ai_is_a_template_with_no_invented_claims(client):
    d = client.post("/api/sales/generate-outreach", json={"prospect_name": "Asha", "company_name": "Acme"}).json()
    assert d["source"] == "template"
    body = d["email_draft"]
    assert "Alex Mercer" not in body and "%" not in body and "Synthesis" not in body
    assert "[Your name]" in body and "Nothing was sent" in d["note"]


def test_outreach_requires_prospect(client):
    assert client.post("/api/sales/generate-outreach", json={"prospect_name": "", "company_name": ""}).status_code == 400


def test_visitor_key_is_used(client, monkeypatch):
    import llm_gateway
    seen = {}

    def fake(provider, key, messages, temperature, cap, byok, model_override=None):
        seen["k"] = (provider, key, byok)
        return "Subject: hi\n\nHi Asha."
    monkeypatch.setattr(llm_gateway, "_call", fake)
    d = client.post("/api/sales/generate-outreach", json={"prospect_name": "Asha", "company_name": "Acme"},
                    headers={"X-Groq-API-Key": "gsk_test"}).json()
    assert d["source"] == "ai" and seen["k"] == ("groq", "gsk_test", True)


def test_company_intel_page_has_no_invented_company_data():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    for base in ("apps/sevenseed/backend/static", "sites"):
        txt = (root / base / "sevenforce/company-intel.html").read_text(encoding="utf-8")
        for name in ("Razorpay", "Zepto", "Meesho", "PhonePe", "companyDB", "ticker-item", "Unicorn"):
            assert name not in txt, f"{base}: {name}"
        assert "/sevenforce/api/brain/company-intel" in txt


def test_site_tool_detection_uses_specific_fingerprints():
    import importlib, sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/sevenforce/backend"))
    bw = importlib.import_module("brain_workspace")
    assert bw._detect_site_tools("<p>Read the next article about react</p>") == []
    tools = bw._detect_site_tools('<script src="/_next/static/a.js"></script><script src="https://js.stripe.com/v3"></script>')
    assert tools == ["Next.js", "Stripe"]


def test_interview_journal_has_no_invented_debriefs():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    for base in ("apps/sevenseed/backend/static", "sites"):
        for rel in ("comonk/experience-board.html", "comonk-ai/experience-board.html"):
            txt = (root / base / rel).read_text(encoding="utf-8")
            assert "var SEED_EXPERIENCES = [];" in txt
            for bad in ("Razorpay", "DeepMind", "Scale AI", "Verified Community"):
                assert bad not in txt, f"{base}/{rel}: {bad}"


def test_reference_registry_does_not_claim_integrations():
    src = (__import__("pathlib").Path(__file__).resolve().parents[1] / "apps/sevenseed/backend/advance_site_router.py").read_text(encoding="utf-8")
    assert "total_reference_sites_integrated" not in src
    assert "not integrated, partnered or affiliated" in src


def test_contact_submissions_are_never_public(monkeypatch):
    from fastapi.testclient import TestClient
    import sys
    from conftest import load_isolated_app
    client = TestClient(load_isolated_app("sevenseed"))
    main = sys.modules["main"]
    monkeypatch.setattr(main, "ADMIN_KEY", "")
    assert client.get("/api/history/contacts").status_code == 404
    monkeypatch.setattr(main, "ADMIN_KEY", "k-123")
    assert client.get("/api/history/contacts").status_code == 404
    assert client.get("/api/history/contacts", headers={"X-Admin-Key": "wrong"}).status_code == 404
    assert client.get("/api/history/contacts", headers={"X-Admin-Key": "k-123"}).status_code == 200


def test_studio_history_is_private_per_browser(monkeypatch):
    import sys
    from fastapi.testclient import TestClient
    from conftest import load_isolated_app
    app = load_isolated_app("sevenseed")
    main = sys.modules["main"]
    monkeypatch.setattr(main, "run_founder_assistant", lambda msg, sid="": {"reply": "ok:" + msg, "session_id": sid})
    monkeypatch.setattr(main, "ideate_venture", lambda d, p, m: {"ideas": "idea for " + d})
    alice, bob = TestClient(app), TestClient(app)

    r = alice.post("/api/founder", json={"message": "alice secret plan"})
    assert r.status_code == 200 and "ss_owner" in r.cookies
    sid = r.json()["session_id"]
    alice.post("/api/ideate", json={"domain": "alice-domain", "problem": "p", "target_market": "m"})

    a_sessions = alice.get("/api/history/sessions").json()["sessions"]
    assert any(s["session_id"] == sid for s in a_sessions)
    assert bob.get("/api/history/sessions").json()["sessions"] == []
    assert bob.get("/api/history/pitches").json()["pitches"] == []
    pid = alice.get("/api/history/pitches").json()["pitches"][0]["id"]

    # Bob cannot delete Alice's rows, nor hijack her session id.
    assert bob.delete(f"/api/history/sessions/{sid}").status_code == 404
    assert bob.delete(f"/api/history/pitches/{pid}").status_code == 404
    hijack = bob.post("/api/founder", json={"message": "bob", "session_id": sid}).json()
    assert hijack["session_id"] != sid
    msgs = [m["text"] for s in alice.get("/api/history/sessions").json()["sessions"] if s["session_id"] == sid for m in s["messages"]]
    assert "bob" not in msgs

    assert alice.delete(f"/api/history/sessions/{sid}").status_code == 200
    assert alice.delete(f"/api/history/pitches/{pid}").status_code == 200


def test_signed_in_history_follows_the_account(monkeypatch):
    import sys, uuid
    from fastapi.testclient import TestClient
    from conftest import load_isolated_app
    app = load_isolated_app("sevenseed")
    main = sys.modules["main"]
    monkeypatch.setattr(main, "run_founder_assistant", lambda msg, sid="": {"reply": "ok", "session_id": sid})
    email = f"hist-{uuid.uuid4().hex[:8]}@example.com"

    laptop = TestClient(app)
    sid = laptop.post("/api/founder", json={"message": "drafted before signing in"}).json()["session_id"]
    reg = laptop.post("/api/auth/register", json={"email": email, "password": "Str0ng-pass-123", "full_name": "T"})
    assert reg.status_code == 200, reg.text
    # First signed-in use claims the anonymous history into the account.
    laptop.post("/api/founder", json={"message": "after signing in"})

    phone = TestClient(app)
    assert phone.get("/api/history/sessions").json()["sessions"] == []
    assert phone.post("/api/auth/login", json={"email": email, "password": "Str0ng-pass-123"}).status_code == 200
    ids = [s["session_id"] for s in phone.get("/api/history/sessions").json()["sessions"]]
    assert sid in ids and len(ids) == 2

    stranger = TestClient(app)
    assert stranger.get("/api/history/sessions").json()["sessions"] == []


def test_no_endpoint_executes_snippets_outside_the_sandbox():
    # Behaviour of safe_exec itself is covered in test_safe_exec.py. Here: every
    # route that runs user snippets must go through it, never a bare exec().
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    for rel in ("apps/sevenseed/backend/features.py", "apps/sevenseed/backend/automusk_router.py",
                "advance-site/backend/features.py", "apps/avpu/backend/app/code_executor.py"):
        src = (root / rel).read_text(encoding="utf-8")
        assert not re.search(r"^\s*(?:\w+\s*=\s*)?exec\(", src, re.M), rel
        assert "safe_exec" in src, rel


def test_spec_verify_blocks_escape_in_tests():
    from fastapi.testclient import TestClient
    from conftest import load_isolated_app
    client = TestClient(load_isolated_app("sevenseed"))
    spec = client.post("/api/automusk/specs", json={"title": "t", "goal": "g"}).json()
    sid = spec.get("id") or spec.get("spec_id") or (spec.get("spec") or {}).get("id")
    probe = "w=[c for c in ().__class__.__base__.__subclasses__()]"
    r = client.post(f"/api/automusk/specs/{sid}/verify", json={"code": "x=1", "tests": [probe]}).json()
    assert r["passed"] is False and "private attribute" in " ".join(r["errors"])
