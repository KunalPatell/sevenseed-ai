# -*- coding: utf-8 -*-
"""
Tests for AVP E-Mart Price Comparator and Comonk Recruitment Intelligence Engines.
Validates multi-site arbitrage, deal integrity, skill taxonomy ATS matching,
company search, and Sevenforce digital employee dispatch.
"""
import os
import sys
import pytest
from fastapi.testclient import TestClient

backend_dir = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "apps", "sevenseed", "backend"))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
import emart_engine
import recruitment_engine


@pytest.fixture
def client():
    return TestClient(app)


def test_emart_compare_products_offline():
    res = emart_engine.compare_ecommerce_products("iPhone 16")
    assert res["status"] in ("success", "no_live_data")
    if res["status"] == "success":
        assert res["total_stores_compared"] >= 4
        assert "best_recommendation" in res
        assert res["best_recommendation"] is not None
        assert "price" in res["best_recommendation"]
        assert "final_score" in res["best_recommendation"]
        assert "price_range" in res
        assert len(res["qcommerce_radar"]) >= 1
    else:
        assert "message" in res or "total_stores_compared" in res


def test_emart_dynamic_query_fallback():
    res = emart_engine.compare_ecommerce_products("Sony Wireless Headphones")
    assert res["status"] in ("success", "no_live_data")
    if res["status"] == "success":
        assert len(res["all_results"]) >= 4
        for item in res["all_results"]:
            assert item["price"] > 0
            assert item["deal_integrity"] in ("HIGH", "CAUTION (Inflated MRP)")


def test_recruitment_canonical_skills():
    engine = recruitment_engine.get_recruitment_engine()
    resume = "Senior AI Engineer skilled in Python, FastAPI, Docker, LangGraph, and PostgreSQL."
    jd = "Seeking Backend AI Engineer with Python, FastAPI, Docker, Kubernetes, and AWS Cloud Architecture."

    analysis = engine.analyze_resume_fit(resume, jd)
    assert analysis["status"] == "success"
    assert analysis["ats_score"] > 50
    assert "Python" in analysis["matched_skills"]
    assert "FastAPI" in analysis["matched_skills"]
    assert "Docker & Containers" in analysis["matched_skills"]
    assert "Kubernetes" in analysis["missing_skills"]
    assert len(analysis["google_xyz_recommendations"]) > 0


def test_recruitment_company_directory_removed():
    # The old list named real companies with guessed HR emails; nothing is invented now.
    engine = recruitment_engine.get_recruitment_engine()
    assert engine.search_companies(city="Ahmedabad") == []


def test_resume_fit_quotes_evidence_and_never_assumes_skills():
    engine = recruitment_engine.get_recruitment_engine()
    res = engine.analyze_resume_fit("Built APIs in Python. Deployed with Docker.", "We need Python, Docker and Kubernetes.")
    py = [m for m in res["evidence"]["matched"] if m["skill"] == "Python"][0]
    assert py["resume_says"] == ["Built APIs in Python."]
    k8s = [m for m in res["evidence"]["missing"] if m["skill"] == "Kubernetes"][0]
    assert "Kubernetes" in k8s["job_asks"][0]
    assert all("%" not in b["bullet"] or "[" in b["bullet"] for b in res["google_xyz_recommendations"])
    empty = engine.analyze_resume_fit("anything", "a vague role with no listed skills")
    assert empty["status"] == "no_skills_found" and empty["ats_score"] is None


def test_recruitment_ctc_salary_breakdown():
    engine = recruitment_engine.get_recruitment_engine()
    res_new = engine.calculate_in_hand_salary(1200000.0, regime="new")
    assert res_new["status"] == "success"
    assert res_new["monthly_in_hand_numeric"] > 70000
    assert "breakdown" in res_new

    res_old = engine.calculate_in_hand_salary(1200000.0, regime="old")
    assert res_old["status"] == "success"
    assert res_old["monthly_in_hand_numeric"] > 60000


def test_api_endpoints_emart_and_recruitment(client):
    # E-Mart compare endpoint
    resp = client.post("/api/emart/compare", json={"query": "MacBook Air M3"})
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("status") in ("success", "no_live_data") or "data_mode" in data

    # E-Mart trending endpoint
    resp = client.get("/api/emart/trending")
    assert resp.status_code == 200
    assert len(resp.json()["trending_queries"]) >= 4

    # Recruitment companies endpoint
    resp = client.get("/api/recruitment/companies?location=Ahmedabad")
    assert resp.status_code == 200
    assert resp.json()["companies"] == []

    # Recruitment ATS match endpoint
    resp = client.post("/api/recruitment/resume-match", json={
        "resume_text": "Experienced Python and LangChain developer.",
        "job_description": "We need Python, LangChain, and Docker."
    })
    assert resp.status_code == 200
    assert resp.json()["ats_score"] > 40

    # Recruitment CTC calculator endpoint
    resp = client.post("/api/recruitment/ctc-calculate", json={
        "ctc_annual": 1500000.0,
        "regime": "new"
    })
    assert resp.status_code == 200
    assert resp.json()["monthly_in_hand_numeric"] > 80000

    # Sevenforce Digital Employee Dispatch endpoint
    resp = client.post("/api/sevenforce/dispatch-employee", json={
        "employee_name": "Dexter",
        "role": "Full-Stack Engineer",
        "objective": "Build a REST endpoint for real-time price comparison"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "success"
    assert "deliverable" in resp.json()
