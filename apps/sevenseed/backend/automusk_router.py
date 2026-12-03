# -*- coding: utf-8 -*-
"""
AutoMusk Spec-Plan-Verify Workspace, LangGraph Workflow Alias, and Cross-Venture Parity Endpoints.
Implements real, honest, BYOK-aware engineering specs/plans/verification + HITL gates,
plus reference parity endpoints for Pharmacy savings/openFDA, Trust Form 10BD prep,
E-Mart true landed price, and Breakdown IS 1200 CSV export.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sqlite3
import uuid
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

try:
    from app import config as _cfg
    DB_PATH = _cfg.DB_PATH
except Exception:  # pragma: no cover
    DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db.sqlite3")

router = APIRouter(tags=["AutoMusk & Reference Parity"])


def _c() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    return con


def _init() -> None:
    with _c() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS automusk_specs(
            id TEXT PRIMARY KEY,
            title TEXT,
            goal TEXT,
            constraints TEXT DEFAULT '',
            acceptance_criteria TEXT DEFAULT '',
            plan_json TEXT DEFAULT '[]',
            code_draft TEXT DEFAULT '',
            status TEXT DEFAULT 'draft',
            approved_by TEXT DEFAULT '',
            created_at TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS automusk_runs(
            id TEXT PRIMARY KEY,
            spec_id TEXT,
            kind TEXT,
            passed INTEGER DEFAULT 0,
            output_json TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS emart_price_observations(
            id TEXT PRIMARY KEY,
            product_key TEXT,
            product_name TEXT,
            store TEXT,
            mrp_inr REAL DEFAULT 0,
            observed_price_inr REAL,
            target_price_inr REAL DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS breakdown_observations(
            id TEXT PRIMARY KEY,
            location TEXT,
            defect_type TEXT,
            severity TEXT DEFAULT 'MEDIUM',
            notes TEXT DEFAULT '',
            estimated_rework_inr REAL DEFAULT 0,
            status TEXT DEFAULT 'open',
            created_at TEXT,
            resolved_at TEXT DEFAULT ''
        );
        """)
        con.execute("BEGIN IMMEDIATE")
        columns = {row["name"] for row in con.execute("PRAGMA table_info(emart_price_observations)")}
        if "browser_scope" not in columns:
            con.execute("ALTER TABLE emart_price_observations ADD COLUMN browser_scope TEXT NOT NULL DEFAULT ''")
        con.execute("CREATE INDEX IF NOT EXISTS emart_price_scope ON emart_price_observations(browser_scope, product_key, created_at)")
        bcols = {row["name"] for row in con.execute("PRAGMA table_info(breakdown_observations)")}
        if "owner_uid" not in bcols:
            # Rows from before this column belong to nobody and stay hidden.
            con.execute("ALTER TABLE breakdown_observations ADD COLUMN owner_uid TEXT NOT NULL DEFAULT ''")


_init()


def _now() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


# ── AutoMusk Spec -> Plan -> Verify -> HITL Approve ──────────────────────────

class SpecCreateReq(BaseModel):
    title: str
    goal: str
    constraints: str = ""
    acceptance_criteria: str = ""


class VerifyCodeReq(BaseModel):
    code: str
    tests: List[str] = []


class ApproveReq(BaseModel):
    approver: str = "Human Reviewer"
    notes: str = ""
    force: bool = False


@router.get("/api/automusk/specs")
def list_specs(limit: int = 30):
    with _c() as con:
        rows = con.execute(
            "SELECT * FROM automusk_specs ORDER BY updated_at DESC LIMIT ?",
            (max(1, min(100, limit)),),
        ).fetchall()
    return {
        "status": "ok",
        "specs": [
            {
                **dict(r),
                "plan": json.loads(r["plan_json"] or "[]"),
            }
            for r in rows
        ],
    }


@router.post("/api/automusk/specs")
def create_spec(req: SpecCreateReq):
    if not req.title.strip() or not req.goal.strip():
        raise HTTPException(400, "title and goal are required.")
    sid = "spec_" + uuid.uuid4().hex[:10]
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO automusk_specs(id,title,goal,constraints,acceptance_criteria,status,created_at,updated_at) VALUES(?,?,?,?,?,'draft',?,?)",
            (sid, req.title.strip()[:140], req.goal.strip()[:2000], req.constraints.strip()[:1000], req.acceptance_criteria.strip()[:1500], now, now),
        )
    return {"status": "ok", "spec_id": sid, "state": "draft", "created_at": now}


@router.post("/api/automusk/specs/{spec_id}/plan")
def generate_spec_plan(spec_id: str, request: Request):
    with _c() as con:
        row = con.execute("SELECT * FROM automusk_specs WHERE id=?", (spec_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Spec not found.")

    plan_steps = [
        f"1. Clarify boundaries & data contracts for: {row['title']}",
        f"2. Implement core logic satisfying goal: {row['goal'][:120]}",
        f"3. Respect constraints: {row['constraints'][:120] or 'Zero external secrets, input validation'}",
        f"4. Verify empirical pass/fail assertions: {row['acceptance_criteria'][:120] or 'Happy-path + edge-case assertions'}",
    ]
    code_draft = (
        "def solve_task(payload: dict) -> dict:\n"
        f"    \"\"\"Starter scaffold for: {row['title']}\"\"\"\n"
        "    if not isinstance(payload, dict):\n"
        "        raise ValueError('payload must be a dict')\n"
        "    return {'ok': True, 'keys': sorted(payload.keys())}\n"
    )
    mode = "structured_scaffold"

    try:
        from llm_gateway import try_complete
        ai_res = try_complete(
            request,
            [
                {
                    "role": "system",
                    "content": (
                        "You are AutoMusk, an autonomous spec-driven software engineer. "
                        'Return JSON only: {"plan": ["step 1...", "step 2..."], "code": "python function definition + sample assert"}. '
                        "Keep code self-contained Python using stdlib only (no eval/exec/os.system)."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Title: {row['title']}\nGoal: {row['goal']}\n"
                        f"Constraints: {row['constraints']}\nAcceptance Criteria: {row['acceptance_criteria']}"
                    ),
                },
            ],
            temperature=0.25,
            max_tokens=1100,
        )
        if ai_res and ai_res.get("text"):
            import re as _re
            m = _re.search(r"\{.*\}", ai_res["text"], _re.S)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed.get("plan"), list) and parsed["plan"]:
                    plan_steps = [str(s) for s in parsed["plan"][:8]]
                if parsed.get("code"):
                    code_draft = str(parsed["code"])
                mode = f"ai ({ai_res.get('provider')})"
    except Exception:
        pass

    now = _now()
    with _c() as con:
        con.execute(
            "UPDATE automusk_specs SET plan_json=?, code_draft=?, status='planned', updated_at=? WHERE id=?",
            (json.dumps(plan_steps), code_draft, now, spec_id),
        )
    return {
        "status": "ok",
        "spec_id": spec_id,
        "mode": mode,
        "state": "planned",
        "plan": plan_steps,
        "code_draft": code_draft,
    }


@router.post("/api/automusk/specs/{spec_id}/verify")
def verify_spec_code(spec_id: str, req: VerifyCodeReq):
    with _c() as con:
        row = con.execute("SELECT * FROM automusk_specs WHERE id=?", (spec_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Spec not found.")

    import ast
    code = (req.code or "").strip()
    if not code:
        raise HTTPException(400, "code is required.")

    # Static safety check + AST parse + restricted execution
    forbidden = ("os.system", "subprocess", "__import__", "eval(", "exec(", "open(")
    hits = [f for f in forbidden if f in code]
    if hits:
        res = {
            "passed": False,
            "syntax_ok": True,
            "errors": [f"Blocked unsafe construct: {', '.join(hits)}"],
            "assertions_run": 0,
        }
    else:
        try:
            ast.parse(code)
            safe_globals: Dict[str, Any] = {
                "__builtins__": {
                    "len": len, "range": range, "min": min, "max": max, "sum": sum,
                    "abs": abs, "round": round, "sorted": sorted, "enumerate": enumerate,
                    "list": list, "dict": dict, "set": set, "tuple": tuple, "str": str,
                    "int": int, "float": float, "bool": bool, "isinstance": isinstance,
                    "ValueError": ValueError, "TypeError": TypeError, "KeyError": KeyError,
                    "AssertionError": AssertionError,
                }
            }
            exec(compile(code, "<automusk-verify>", "exec"), safe_globals, safe_globals)
            assertions_passed = 0
            errors: List[str] = []
            for idx, test_expr in enumerate(req.tests[:15], 1):
                t = test_expr.strip()
                if not t:
                    continue
                try:
                    exec(compile(t, f"<test-{idx}>", "exec"), safe_globals, safe_globals)
                    assertions_passed += 1
                except Exception as exc:
                    errors.append(f"Assertion {idx} ({t[:60]}): {type(exc).__name__}: {exc}")
            res = {
                "passed": len(errors) == 0,
                "syntax_ok": True,
                "assertions_run": assertions_passed + len(errors),
                "assertions_passed": assertions_passed,
                "errors": errors,
            }
        except SyntaxError as exc:
            res = {"passed": False, "syntax_ok": False, "errors": [f"SyntaxError line {exc.lineno}: {exc.msg}"], "assertions_run": 0}
        except Exception as exc:
            res = {"passed": False, "syntax_ok": True, "errors": [f"{type(exc).__name__}: {exc}"], "assertions_run": 0}

    run_id = "run_" + uuid.uuid4().hex[:10]
    now = _now()
    next_state = "verified" if res["passed"] else "verification_failed"
    with _c() as con:
        con.execute(
            "INSERT INTO automusk_runs(id,spec_id,kind,passed,output_json,created_at) VALUES(?,?,?,?,?,?)",
            (run_id, spec_id, "verify", 1 if res["passed"] else 0, json.dumps(res), now),
        )
        con.execute(
            "UPDATE automusk_specs SET code_draft=?, status=?, updated_at=? WHERE id=?",
            (code, next_state, now, spec_id),
        )
    return {"status": "ok", "run_id": run_id, "spec_id": spec_id, "state": next_state, **res}


@router.post("/api/automusk/specs/{spec_id}/approve")
def approve_spec(spec_id: str, req: ApproveReq):
    with _c() as con:
        row = con.execute("SELECT * FROM automusk_specs WHERE id=?", (spec_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Spec not found.")
    if row["status"] != "verified" and not req.force:
        raise HTTPException(
            409,
            f"Spec is currently '{row['status']}'. Verify code assertions first before HITL approval (or set force=true).",
        )
    now = _now()
    with _c() as con:
        con.execute(
            "UPDATE automusk_specs SET status='approved', approved_by=?, updated_at=? WHERE id=?",
            (req.approver.strip()[:80] or "Human Reviewer", now, spec_id),
        )
    return {
        "status": "ok",
        "spec_id": spec_id,
        "state": "approved",
        "approved_by": req.approver,
        "notes": req.notes,
        "approved_at": now,
    }


# ── Fix 404 in sevenforce/workflows.html: POST /api/agent/workflows ──────────

class WorkflowRunReq(BaseModel):
    goal: str = "Build and verify a FastAPI rate-limiter middleware"
    hitl: bool = False


@router.post("/api/agent/workflows")
async def run_agent_workflow(req: WorkflowRunReq, request: Request):
    """Real LangGraph + BYOK workflow runner backing /sevenforce/workflows.html."""
    wf_id = "wf_" + uuid.uuid4().hex[:10]
    goal = (req.goal or "").strip() or "Multi-agent workflow execution"

    from advance_site_router import COMPILED_GRAPH
    graph_out = COMPILED_GRAPH.invoke({
        "query": goal,
        "venture_filter": "auto",
        "selected_model": "byok-or-local",
        "detected_domain": "auto",
        "retrieved_docs": [],
        "langchain_prompt_rendered": "",
        "tool_computation": {},
        "critic_score": 0.0,
        "iteration": 0,
        "trace_steps": [],
        "final_response": "",
    })

    final_output = graph_out.get("final_response", "")
    ai_mode = "langgraph_rag"
    try:
        from llm_gateway import try_complete
        ai_res = try_complete(
            request,
            [
                {
                    "role": "system",
                    "content": (
                        "You are the Sevenforce Multi-Agent Swarm (Supervisor -> Researcher -> Coder -> Critic). "
                        "Produce a concise, actionable technical plan + concrete implementation snippet + verification checklist for the goal."
                    ),
                },
                {"role": "user", "content": f"Goal: {goal}"},
            ],
            temperature=0.3,
            max_tokens=900,
        )
        if ai_res and ai_res.get("text"):
            final_output = ai_res["text"]
            ai_mode = f"langgraph_ai ({ai_res.get('provider')})"
    except Exception:
        pass

    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO automusk_runs(id,spec_id,kind,passed,output_json,created_at) VALUES(?,?,?,1,?,?)",
            (wf_id, goal[:80], "langgraph_workflow", json.dumps({"mode": ai_mode, "domain": graph_out.get("detected_domain")}), now),
        )

    return {
        "status": "awaiting_hitl_approval" if req.hitl else "completed",
        "workflow_id": wf_id,
        "goal": goal,
        "mode": ai_mode,
        "detected_domain": graph_out.get("detected_domain"),
        "critic_score": graph_out.get("critic_score"),
        "trace_steps": graph_out.get("trace_steps", []),
        "final_output": final_output,
        "checkpointed_at": now,
    }


# ── Cross-Venture Reference Parity Endpoints ──────────────────────────────────

class PrescriptionSavingsReq(BaseModel):
    items: List[Dict[str, Any]] = []


@router.post("/api/health/prescription-savings")
def api_health_prescription_savings(req: PrescriptionSavingsReq):
    import health_engine
    return health_engine.calculate_prescription_savings(req.items)


@router.get("/api/health/fda-label")
def api_health_fda_label(drug: str = ""):
    import health_engine
    return health_engine.lookup_fda_drug_label(drug)


class Form10BDReq(BaseModel):
    donations: List[Dict[str, Any]] = []
    financial_year: str = "2025-26"


@router.post("/api/trust/form-10bd-prep")
def api_trust_form_10bd_prep(req: Form10BDReq):
    import trust_engine
    return trust_engine.generate_form_10bd_prep_export(req.donations, req.financial_year)


class LandedPriceReq(BaseModel):
    base_price_inr: float
    coupon_discount_inr: float = 0.0
    bank_discount_pct: float = 10.0
    bank_discount_cap_inr: float = 2000.0
    bank_min_order_inr: float = 5000.0
    cashback_pct: float = 0.0
    shipping_inr: float = 0.0
    emi_months: int = 0
    emi_interest_pct: float = 15.0


@router.post("/api/emart/landed-price")
def api_emart_landed_price(req: LandedPriceReq):
    import emart_engine
    return emart_engine.calculate_landed_price(**req.model_dump())


@router.get("/api/emart/barcode/{code}")
def api_emart_lookup_barcode(code: str):
    if len(code) not in {8, 12, 13, 14} or not re.fullmatch(r"[0-9]+", code):
        raise HTTPException(422, "Enter an 8, 12, 13 or 14 digit barcode.")
    try:
        response = httpx.get(
            f"https://world.openfoodfacts.org/api/v3.6/product/{code}.json",
            params={"fields": "product_name,product_name_en,brands,quantity"},
            headers={"User-Agent": "Sevenseed AVP E-Mart/1.0 (hello@sevenseed.in)"},
            timeout=5.0,
        )
        if response.status_code == 404:
            return {"status": "not_found"}
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("product"), dict):
            raise ValueError("Missing product")
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "The product catalogue is unavailable. Try again later.")
    product = data["product"]
    return {
        "status": "found",
        "name": product.get("product_name") or product.get("product_name_en") or "Unnamed product",
        "brand": product.get("brands") or "",
        "quantity": product.get("quantity") or "",
        "source_url": f"https://world.openfoodfacts.org/product/{code}",
    }


class BreakdownCsvReq(BaseModel):
    sample_id: str = "wall_crack"
    image_base64: str = ""
    confidence_threshold: float = 0.25


@router.post("/api/breakdown/export-boq-csv")
def api_breakdown_export_boq_csv(req: BreakdownCsvReq):
    import base64
    import cv_engine
    image_bytes = b""
    if req.image_base64:
        raw = req.image_base64.split(",", 1)[1] if "," in req.image_base64 else req.image_base64
        try:
            image_bytes = base64.b64decode(raw, validate=True)
            if not image_bytes:
                raise ValueError("Empty image")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid image data.")
    res = cv_engine.detect_damage(image_bytes, conf_thresh=req.confidence_threshold, sample_id=req.sample_id)
    if res["status"] in {"invalid_image", "unavailable"}:
        raise HTTPException(status_code=422 if res["status"] == "invalid_image" else 503, detail=res["message"])
    csv_text = cv_engine.format_boq_csv(res)
    return {
        "status": "ok",
        "is_sample": res.get("is_sample", False),
        "detection_count": res.get("detection_count", 0),
        "boq_takeoff": res.get("boq_takeoff", {}),
        "csv_export": csv_text,
    }


# ── Pharmacy Lab Biomarker Decoder ───────────────────────────────────────────

class LabDecodeReq(BaseModel):
    biomarkers: Dict[str, Any] = {}
    age: int = 35
    sex: str = "male"


@router.post("/api/health/lab-decode")
def api_health_lab_decode(req: LabDecodeReq, request: Request):
    import health_engine
    decoded = health_engine.analyze_lab_biomarkers(req.biomarkers, age=req.age, sex=req.sex)
    doctor_questions: List[str] = []
    mode = "reference_ranges"
    if decoded["analyzed_count"] > 0:
        try:
            from llm_gateway import try_complete
            summary_items = [f"{b['label']}={b['value']} {b['unit']} ({b['status']})" for b in decoded["biomarkers"]]
            ai = try_complete(
                request,
                [
                    {
                        "role": "system",
                        "content": (
                            "You are a cautious clinical communication assistant. Return JSON only: "
                            '{"questions": ["q1?", "q2?", "q3?"]}. Never diagnose or prescribe; give practical questions the patient can ask their doctor.'
                        ),
                    },
                    {"role": "user", "content": "Lab markers: " + "; ".join(summary_items)},
                ],
                temperature=0.3,
                max_tokens=300,
            )
            if ai and ai.get("text"):
                import re as _re
                m = _re.search(r"\{.*\}", ai["text"], _re.S)
                if m:
                    parsed = json.loads(m.group(0))
                    if isinstance(parsed.get("questions"), list):
                        doctor_questions = [str(q) for q in parsed["questions"][:4]]
                        mode = f"reference_ranges+{ai.get('provider')}"
        except Exception:
            pass
    if not doctor_questions and decoded["flagged_count"] > 0:
        doctor_questions = [
            "Which out-of-range markers need a repeat fasting test vs immediate treatment?",
            "Do any of my current medications or supplements affect these values?",
            "What follow-up timeframe should we set for re-checking flagged markers?",
        ]
    decoded["mode"] = mode
    decoded["doctor_questions"] = doctor_questions
    return decoded


# ── Rakshak AI HIBP k-Anonymity Password Range & Live URL/DNS Audit ──────────

@router.get("/api/rakshak/pwned-range")
def api_rakshak_pwned_range(prefix: str):
    """K-anonymity HaveIBeenPwned range check: accepts only a 5-char SHA-1 prefix (never passwords/full hashes)."""
    import re as _re
    p = (prefix or "").strip().upper()
    if not _re.fullmatch(r"[0-9A-F]{5}", p):
        raise HTTPException(400, "prefix must be exactly 5 hex characters of a SHA-1 hash.")
    try:
        import httpx
        r = httpx.get(
            f"https://api.pwnedpasswords.com/range/{p}",
            headers={"Add-Padding": "true", "User-Agent": "Sevenseed-Rakshak-Security/1.0"},
            timeout=6.0,
        )
        r.raise_for_status()
        suffixes: Dict[str, int] = {}
        for line in r.text.splitlines():
            if ":" in line:
                suf, cnt = line.strip().split(":", 1)
                if cnt.isdigit() and int(cnt) > 0:
                    suffixes[suf.upper()] = int(cnt)
        return {"status": "ok", "prefix": p, "source": "api.pwnedpasswords.com (k-anonymity)", "suffix_counts": suffixes}
    except Exception as exc:
        return {"status": "unavailable", "prefix": p, "source": "offline", "suffix_counts": {}, "note": f"Could not reach HIBP API ({type(exc).__name__}). Local entropy check still applies."}


class UrlAuditReq(BaseModel):
    url: str


@router.post("/api/rakshak/url-audit")
def api_rakshak_url_audit(req: UrlAuditReq):
    import ipaddress
    import re as _re
    import socket
    from urllib.parse import urlparse

    raw = (req.url or "").strip()
    if not raw:
        raise HTTPException(400, "url is required.")
    if raw.lower().startswith(("javascript:", "data:", "vbscript:")):
        return {
            "status": "ok",
            "risk_score": 100,
            "verdict": "DANGEROUS_SCHEME",
            "flags": ["Uses executable script/data URI scheme"],
            "dns_resolved": False,
            "ips": [],
            "guidance": "Do not open. Report scam links on 1930 or https://cybercrime.gov.in.",
        }

    normalized = raw if "://" in raw else "https://" + raw
    parsed = urlparse(normalized)
    host = (parsed.hostname or "").lower()
    if not host:
        raise HTTPException(400, "Could not parse hostname from URL.")

    flags: List[str] = []
    score = 0
    if parsed.scheme != "https":
        score += 20
        flags.append("Not using HTTPS")
    if "@" in raw:
        score += 30
        flags.append("Contains '@' userinfo trick in URL")
    if "xn--" in host:
        score += 30
        flags.append("Internationalized punycode (xn--) domain — verify visually for homographs")
    if parsed.port and parsed.port not in (80, 443):
        score += 15
        flags.append(f"Non-standard port :{parsed.port}")

    is_ip_literal = False
    try:
        ip_obj = ipaddress.ip_address(host)
        is_ip_literal = True
        score += 35
        flags.append("Raw IP literal instead of domain name")
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
            flags.append("Points to non-public/internal IP address")
    except ValueError:
        pass

    dns_resolved = False
    ips: List[str] = []
    private_target = False
    if not is_ip_literal:
        try:
            infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
            for info in infos:
                addr = info[4][0]
                if addr not in ips:
                    ips.append(addr)
                ip_val = ipaddress.ip_address(addr)
                if ip_val.is_private or ip_val.is_loopback or ip_val.is_link_local:
                    private_target = True
            dns_resolved = len(ips) > 0
            if private_target:
                score += 25
                flags.append("Resolves to private/internal IP (possible intranet SSRF target)")
        except Exception:
            score += 15
            flags.append("Domain does not resolve via DNS right now")

    brands = {
        "sbi": ("sbi.co.in", "onlinesbi.sbi", "sbi.bank.in"),
        "hdfc": ("hdfcbank.com",),
        "icici": ("icicibank.com",),
        "paytm": ("paytm.com",),
        "phonepe": ("phonepe.com",),
        "irctc": ("irctc.co.in",),
        "incometax": ("incometax.gov.in",),
        "uidai": ("uidai.gov.in",),
    }
    norm_l = host.replace("0", "o").replace("1", "l").replace("3", "e").replace("5", "s")
    norm_i = host.replace("0", "o").replace("1", "i").replace("3", "e").replace("5", "s")
    for b, legit in brands.items():
        if (b in host or b in norm_l or b in norm_i) and not any(host == d or host.endswith("." + d) for d in legit):
            score += 35
            flags.append(f"References '{b}' outside official domains ({', '.join(legit)})")
            break

    suspicious_words = ("kyc", "verify", "otp", "suspend", "refund", "reward", "apk")
    hits = [w for w in suspicious_words if w in (parsed.path + parsed.query + host).lower()]
    if hits:
        score += min(25, 10 * len(hits))
        flags.append(f"High-pressure keywords present: {', '.join(hits[:4])}")

    score = min(100, score)
    verdict = "HIGH_RISK" if score >= 55 else ("SUSPICIOUS" if score >= 25 else "LOW_RISK")
    return {
        "status": "ok",
        "host": host,
        "scheme": parsed.scheme,
        "risk_score": score,
        "verdict": verdict,
        "dns_resolved": dns_resolved,
        "ips": ips[:5],
        "flags": flags or ["No major lexical/DNS red flags detected; verify domain spelling before login."],
        "guidance": "Never enter OTPs or banking passwords via forwarded links. Report Indian cyber fraud at 1930 or https://cybercrime.gov.in.",
    }


# ── AVP E-Mart Observed Price Watch & MRP Spike ("Fake Discount") Detector ───

class PriceObservationReq(BaseModel):
    product_name: str
    store: str = "Amazon India"
    mrp_inr: float = Field(default=0, ge=0, allow_inf_nan=False)
    observed_price_inr: float = Field(allow_inf_nan=False)
    target_price_inr: float = Field(default=0, ge=0, allow_inf_nan=False)


def _price_watch_summary(product: str, browser_scope: str):
    import math
    q_key = product.strip().lower()
    with _c() as con:
        if q_key:
            rows = [dict(r) for r in con.execute(
                "SELECT * FROM emart_price_observations WHERE browser_scope=? AND product_key=? ORDER BY created_at DESC, rowid DESC LIMIT 80",
                (browser_scope, q_key),
            ).fetchall()]
        else:
            rows = [dict(r) for r in con.execute(
                "SELECT * FROM emart_price_observations WHERE browser_scope=? ORDER BY created_at DESC, rowid DESC LIMIT 80",
                (browser_scope,),
            ).fetchall()]

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(row["product_key"], []).append(row)

    summaries = []
    for key, pts in grouped.items():
        pts.reverse()
        prices = [float(p["observed_price_inr"]) for p in pts]
        mrps = [float(p["mrp_inr"] or 0) for p in pts if float(p["mrp_inr"] or 0) > 0]
        latest = pts[-1]
        avg_p = sum(prices) / len(prices)
        min_p = min(prices)
        max_p = max(prices)
        stddev = math.sqrt(sum((x - avg_p) ** 2 for x in prices) / len(prices)) if len(prices) > 1 else 0.0
        latest_mrp = mrps[-1] if mrps else 0.0
        cur_p = float(latest["observed_price_inr"])
        target_p = float(latest["target_price_inr"] or 0)
        disc_pct = round(((latest_mrp - cur_p) / latest_mrp) * 100.0, 1) if latest_mrp > cur_p else 0.0
        mrp_spike_suspect = bool(latest_mrp > 0 and avg_p > 0 and latest_mrp >= 1.8 * avg_p and disc_pct >= 45.0)
        summaries.append({
            "product_key": key,
            "product_name": latest["product_name"],
            "observations_count": len(pts),
            "latest_price_inr": round(cur_p, 2),
            "latest_store": latest["store"],
            "min_price_inr": round(min_p, 2),
            "max_price_inr": round(max_p, 2),
            "avg_price_inr": round(avg_p, 2),
            "volatility_stddev_inr": round(stddev, 2),
            "mrp_inr": round(latest_mrp, 2),
            "claimed_discount_pct": disc_pct,
            "mrp_inflation_warning": mrp_spike_suspect,
            "target_price_inr": round(target_p, 2),
            "target_met": bool(target_p > 0 and cur_p <= target_p),
            "history": [{"store": p["store"], "price_inr": p["observed_price_inr"], "mrp_inr": p["mrp_inr"], "at": p["created_at"]} for p in pts[-20:]],
        })
    return {"status": "ok", "products": summaries}


@router.get("/api/emart/price-watch")
def list_price_watch(response: Response, product: str = "", browser_scope: str = Header(default="", alias="X-Price-Watch-Scope", pattern=r"^(?:[0-9a-f]{64})?$")):
    response.headers["Cache-Control"] = "private, no-store"
    return _price_watch_summary(product, browser_scope)


@router.post("/api/emart/price-watch")
def log_price_watch(req: PriceObservationReq, browser_scope: str = Header(default="", alias="X-Price-Watch-Scope", pattern=r"^(?:[0-9a-f]{64})?$")):
    name = req.product_name.strip()
    if not name or req.observed_price_inr <= 0:
        raise HTTPException(400, "product_name and observed_price_inr > 0 are required.")
    if len(name) > 140:
        raise HTTPException(400, "Product name must be at most 140 characters.")
    pkey = name.lower()
    oid = "obs_" + uuid.uuid4().hex[:10]
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO emart_price_observations(id,product_key,product_name,store,mrp_inr,observed_price_inr,target_price_inr,created_at,browser_scope) VALUES(?,?,?,?,?,?,?,?,?)",
            (oid, pkey, name, req.store.strip()[:60] or "Other", req.mrp_inr, req.observed_price_inr, req.target_price_inr, now, browser_scope),
        )
    summary = _price_watch_summary(name, browser_scope)
    return {"status": "ok", "observation_id": oid, "summary": (summary["products"] or [None])[0]}


# ── Breakdown Factor Procore-Style Field Inspection & Punch-List Tracker ─────

class ObservationReq(BaseModel):
    location: str
    defect_type: str
    severity: str = "HIGH"
    notes: str = ""
    estimated_rework_inr: float = 0.0


def _site_owner(request: Request) -> str:
    """The signed-in account's id. A punch list holds one firm's site records, so it is never shared."""
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.startswith("Bearer ") else request.cookies.get("access_token", "")
    try:
        from auth.security import decode_access_token
        payload = decode_access_token(token) if token else None
    except Exception:
        payload = None
    if not payload or not payload.get("sub"):
        raise HTTPException(401, "Sign in to your Sevenseed account to keep a punch list.")
    return str(payload["sub"])


@router.get("/api/breakdown/observations")
def list_breakdown_observations(request: Request):
    owner = _site_owner(request)
    with _c() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM breakdown_observations WHERE owner_uid=? ORDER BY created_at DESC LIMIT 60", (owner,)).fetchall()]
    open_rework = sum(float(r["estimated_rework_inr"] or 0) for r in rows if r["status"] != "resolved")
    return {"status": "ok", "observations": rows, "open_count": sum(1 for r in rows if r["status"] != "resolved"), "open_rework_inr": round(open_rework, 2)}


@router.post("/api/breakdown/observations")
def create_breakdown_observation(req: ObservationReq, request: Request):
    owner = _site_owner(request)
    if not req.location.strip() or not req.defect_type.strip():
        raise HTTPException(400, "location and defect_type are required.")
    oid = "punch_" + uuid.uuid4().hex[:10]
    now = _now()
    with _c() as con:
        con.execute(
            "INSERT INTO breakdown_observations(id,location,defect_type,severity,notes,estimated_rework_inr,status,created_at,owner_uid) VALUES(?,?,?,?,?,?,?,?,?)",
            (oid, req.location.strip()[:140], req.defect_type.strip()[:100], req.severity.strip().upper()[:20], req.notes.strip()[:500], max(0.0, float(req.estimated_rework_inr or 0)), "open", now, owner),
        )
    return {"status": "ok", "id": oid, "state": "open"}


@router.patch("/api/breakdown/observations/{obs_id}/resolve")
def resolve_breakdown_observation(obs_id: str, request: Request):
    owner = _site_owner(request)
    now = _now()
    with _c() as con:
        cur = con.execute("UPDATE breakdown_observations SET status='resolved', resolved_at=? WHERE id=? AND owner_uid=?", (now, obs_id, owner))
    if cur.rowcount == 0:
        raise HTTPException(404, "Observation not found.")
    return {"status": "resolved", "id": obs_id, "resolved_at": now}


# ── AVPU Sandboxed Python Code Lab Runner (Real AST + Unit-Test Assertions) ──

class CodeLabRunReq(BaseModel):
    challenge_id: str
    code: str


_CODELAB_SUITES: Dict[str, List[Dict[str, str]]] = {
    "attention": [
        {
            "name": "1. Dimension Preservation: Output shape matches Query rows & Value dim",
            "test": (
                "out, w = scaled_dot_product_attention([[1.0, 0.0], [0.0, 1.0]], [[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]], [[10.0, 1.0], [20.0, 2.0], [30.0, 3.0]])\n"
                "assert len(out) == 2 and len(out[0]) == 2, f'Expected [2,2] output, got [{len(out)}, {len(out[0]) if out else 0}]'\n"
                "assert len(w) == 2 and len(w[0]) == 3, 'Attention weight shape must be [N, M]'"
            ),
        },
        {
            "name": "2. Softmax Normalization: Attention weights sum to 1.0 per row",
            "test": (
                "_, w = scaled_dot_product_attention([[1.0, 2.0], [0.5, -1.0]], [[1.0, 0.0], [0.0, 1.0]], [[1.0], [2.0]])\n"
                "for r in w:\n"
                "    assert abs(sum(r) - 1.0) < 1e-5, f'Row weights sum to {sum(r)}, expected 1.0'\n"
                "    assert all(x >= 0.0 for x in r), 'Weights must be non-negative'"
            ),
        },
        {
            "name": "3. Numerical Stability: No NaN / Infinity under high magnitude logits",
            "test": (
                "out, w = scaled_dot_product_attention([[500.0, 500.0]], [[500.0, 500.0], [1.0, 1.0]], [[3.0, 4.0], [1.0, 2.0]])\n"
                "assert all(math.isfinite(x) for row in out for x in row), 'Non-finite value in output'\n"
                "assert all(math.isfinite(x) for row in w for x in row), 'Non-finite value in weights'\n"
                "assert abs(out[0][0] - 3.0) < 1e-4, f'Expected dominant value ~3.0, got {out[0][0]}'"
            ),
        },
    ],
    "cosine": [
        {
            "name": "1. Orthogonal & Zero Vectors: Returns 0.0 cleanly",
            "test": (
                "assert abs(cosine_similarity([1.0, 0.0], [0.0, 1.0])) < 1e-6, 'Orthogonal vectors must have similarity 0.0'\n"
                "assert cosine_similarity([0.0, 0.0], [1.0, 2.0]) == 0.0, 'Zero vector must return 0.0 safely'"
            ),
        },
        {
            "name": "2. Identical Vectors: Similarity evaluates to 1.0",
            "test": (
                "assert abs(cosine_similarity([3.0, 4.0], [6.0, 8.0]) - 1.0) < 1e-6, 'Parallel vectors must have similarity 1.0'"
            ),
        },
        {
            "name": "3. Top-K Sorting: Descending ranking by cosine score verified",
            "test": (
                "ranked = rank_documents([1.0, 0.0], [[0.0, 1.0], [0.9, 0.1], [1.0, 0.0], [-1.0, 0.0]], top_k=2)\n"
                "assert len(ranked) == 2, f'Expected 2 results, got {len(ranked)}'\n"
                "assert ranked[0][0] == 2 and ranked[1][0] == 1, f'Wrong top-k order: {ranked}'\n"
                "assert ranked[0][1] >= ranked[1][1], 'Scores must be sorted descending'"
            ),
        },
    ],
    "sampling": [
        {
            "name": "1. Low Temperature Collapse: Picks highest logit token first",
            "test": (
                "idx = top_p_sampling([0.5, 4.0, 1.2, -2.0], temperature=0.05, top_p=0.9)\n"
                "assert isinstance(idx, list) and len(idx) >= 1, 'Must return non-empty list of token indices'\n"
                "assert idx[0] == 1, f'Expected argmax token 1 first, got {idx[0]}'"
            ),
        },
        {
            "name": "2. Cumulative Top-P Cutoff: Excludes low-probability tail",
            "test": (
                "idx = top_p_sampling([5.0, 4.8, -5.0, -6.0, -7.0], temperature=1.0, top_p=0.9)\n"
                "assert len(idx) <= 2, f'Tail tokens should be pruned; got {idx}'\n"
                "assert 0 in idx and 1 in idx, f'Top two tokens missing: {idx}'"
            ),
        },
        {
            "name": "3. Valid Unique Indices: Returns valid indices within logit range",
            "test": (
                "logits = [1.0, 1.0, 1.0, 1.0]\n"
                "idx = top_p_sampling(logits, temperature=1.0, top_p=0.6)\n"
                "assert len(idx) == 3, f'Uniform 4 tokens with top_p=0.6 should select 3 tokens, got {len(idx)}'\n"
                "assert len(set(idx)) == len(idx) and all(0 <= i < 4 for i in idx)"
            ),
        },
    ],
    "bpe": [
        {
            "name": "1. Consecutive Pair Merge: Combines target adjacent bigrams",
            "test": (
                "assert bpe_merge(['l', 'o', 'w', 'e', 'r'], ('l', 'o')) == ['lo', 'w', 'e', 'r']\n"
                "assert bpe_merge(['a', 'a', 'a', 'a'], ('a', 'a')) == ['aa', 'aa']"
            ),
        },
        {
            "name": "2. Non-Target Preservation: Leaves unrelated tokens intact",
            "test": (
                "assert bpe_merge(['t', 'h', 'e', ' ', 'c', 'a', 't'], ('x', 'y')) == ['t', 'h', 'e', ' ', 'c', 'a', 't']"
            ),
        },
        {
            "name": "3. Empty & Single Element Handling: Returns cleanly without mutation",
            "test": (
                "orig = ['z']\n"
                "assert bpe_merge([], ('a', 'b')) == []\n"
                "assert bpe_merge(orig, ('z', 'z')) == ['z'] and orig == ['z']"
            ),
        },
    ],
    "toposort": [
        {
            "name": "1. Dependency Order: Prerequisites always precede dependents",
            "test": (
                "order = kahn_toposort(['py', 'math', 'pytorch', 'transformers'], [('py', 'math'), ('math', 'pytorch'), ('pytorch', 'transformers')])\n"
                "assert order == ['py', 'math', 'pytorch', 'transformers'], f'Unexpected order: {order}'"
            ),
        },
        {
            "name": "2. Branching DAG: All nodes emitted respecting all edges",
            "test": (
                "edges = [('a', 'b'), ('a', 'c'), ('b', 'd'), ('c', 'd')]\n"
                "order = kahn_toposort(['a', 'b', 'c', 'd'], edges)\n"
                "assert set(order) == {'a', 'b', 'c', 'd'} and len(order) == 4\n"
                "for u, v in edges:\n"
                "    assert order.index(u) < order.index(v), f'{u} must appear before {v}'"
            ),
        },
        {
            "name": "3. Cycle Detection: Raises ValueError on cyclic graph",
            "test": (
                "raised = False\n"
                "try:\n"
                "    kahn_toposort(['a', 'b'], [('a', 'b'), ('b', 'a')])\n"
                "except ValueError:\n"
                "    raised = True\n"
                "assert raised, 'Cyclic graph must raise ValueError'"
            ),
        },
    ],
    "sm2": [
        {
            "name": "1. Initial & Second Recall Intervals: 1d then 6d",
            "test": (
                "r1, i1, ef1 = sm2_schedule(0, 0, 2.5, 4)\n"
                "assert r1 == 1 and i1 == 1, f'First recall should be (1, 1), got ({r1}, {i1})'\n"
                "r2, i2, ef2 = sm2_schedule(r1, i1, ef1, 4)\n"
                "assert r2 == 2 and i2 == 6, f'Second recall should be (2, 6), got ({r2}, {i2})'"
            ),
        },
        {
            "name": "2. Lapse Reset: Quality < 3 resets repetitions to 0 and interval to 1",
            "test": (
                "r, iv, ef = sm2_schedule(4, 30, 2.5, 1)\n"
                "assert r == 0 and iv == 1, f'Lapse must reset to (0, 1), got ({r}, {iv})'\n"
                "assert ef < 2.5, 'Lapse must reduce ease factor'"
            ),
        },
        {
            "name": "3. Ease Factor Floor & Exponential Growth: EF never drops below 1.3",
            "test": (
                "_, _, ef_low = sm2_schedule(1, 1, 1.32, 0)\n"
                "assert ef_low >= 1.3, f'Ease factor floor violated: {ef_low}'\n"
                "r3, i3, ef3 = sm2_schedule(2, 6, 2.5, 5)\n"
                "assert r3 == 3 and i3 >= 15 and ef3 > 2.5, f'Expected exponential growth, got ({r3}, {i3}, {ef3})'"
            ),
        },
    ],
}


def _validate_safe_python_ast(code: str) -> Optional[str]:
    import ast
    if len(code) > 12000:
        return "Code exceeds 12,000 character sandbox limit."
    tree = ast.parse(code)
    blocked_names = {
        "__import__", "eval", "exec", "compile", "open", "input",
        "breakpoint", "globals", "locals", "vars", "getattr", "setattr",
        "delattr", "__builtins__", "memoryview", "type",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name != "math":
                    return f"Blocked import '{alias.name}'. Only 'math' is permitted in the sandbox."
        elif isinstance(node, ast.ImportFrom):
            if node.module != "math":
                return f"Blocked import from '{node.module}'. Only 'math' is permitted in the sandbox."
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                return f"Blocked dunder attribute access '{node.attr}'."
        elif isinstance(node, ast.Name):
            if node.id in blocked_names:
                return f"Blocked unsafe identifier '{node.id}'."
    return None


@router.post("/api/avpu/code-lab/run")
def run_avpu_code_lab(req: CodeLabRunReq):
    import math
    import time

    cid = (req.challenge_id or "").strip().lower()
    suite = _CODELAB_SUITES.get(cid)
    if not suite:
        raise HTTPException(400, f"Unknown challenge_id '{cid}'. Valid: {', '.join(_CODELAB_SUITES.keys())}")
    code = (req.code or "").strip()
    if not code:
        raise HTTPException(400, "code is required.")

    t0 = time.perf_counter()
    try:
        violation = _validate_safe_python_ast(code)
    except SyntaxError as exc:
        return {
            "status": "ok",
            "challenge_id": cid,
            "passed": False,
            "syntax_ok": False,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "error": f"SyntaxError on line {exc.lineno}: {exc.msg}",
            "results": [{"name": c["name"], "passed": False, "detail": "Not run due to SyntaxError"} for c in suite],
        }

    if violation:
        return {
            "status": "ok",
            "challenge_id": cid,
            "passed": False,
            "syntax_ok": True,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "error": violation,
            "results": [{"name": c["name"], "passed": False, "detail": violation} for c in suite],
        }

    def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "math":
            return math
        raise ImportError(f"Module '{name}' is blocked in AVPU sandbox.")

    safe_builtins = {
        "__import__": _safe_import,
        "len": len, "range": range, "min": min, "max": max, "sum": sum,
        "abs": abs, "round": round, "sorted": sorted, "reversed": reversed,
        "enumerate": enumerate, "zip": zip, "map": map, "filter": filter,
        "any": any, "all": all, "list": list, "dict": dict, "set": set,
        "tuple": tuple, "str": str, "int": int, "float": float, "bool": bool,
        "isinstance": isinstance, "ValueError": ValueError, "TypeError": TypeError,
        "KeyError": KeyError, "IndexError": IndexError, "AssertionError": AssertionError,
        "ZeroDivisionError": ZeroDivisionError,
    }
    env: Dict[str, Any] = {"__builtins__": safe_builtins, "math": math}

    try:
        exec(compile(code, f"<avpu-{cid}>", "exec"), env, env)
    except Exception as exc:
        return {
            "status": "ok",
            "challenge_id": cid,
            "passed": False,
            "syntax_ok": True,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "error": f"Runtime error loading code: {type(exc).__name__}: {exc}",
            "results": [{"name": c["name"], "passed": False, "detail": f"{type(exc).__name__}: {exc}"} for c in suite],
        }

    case_results = []
    passed_count = 0
    for idx, case in enumerate(suite, 1):
        try:
            exec(compile(case["test"], f"<avpu-{cid}-test-{idx}>", "exec"), env, env)
            passed_count += 1
            case_results.append({"name": case["name"], "passed": True, "detail": "Assertion passed"})
        except Exception as exc:
            case_results.append({"name": case["name"], "passed": False, "detail": f"{type(exc).__name__}: {exc}"})

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "status": "ok",
        "challenge_id": cid,
        "passed": passed_count == len(suite),
        "syntax_ok": True,
        "passed_count": passed_count,
        "total_count": len(suite),
        "elapsed_ms": elapsed_ms,
        "error": None,
        "results": case_results,
    }


