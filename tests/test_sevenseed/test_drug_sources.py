# -*- coding: utf-8 -*-
"""Decode Pharmacy official-source lookups (drug_sources_router.py) with openFDA mocked."""
import os
import sys

BACKEND = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "sevenseed", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import drug_sources_router as d  # noqa: E402

LABELS = {
    "warfarin": {"openfda": {"generic_name": ["WARFARIN SODIUM"], "spl_set_id": ["abc"]}, "effective_time": "20261109",
                 "boxed_warning": ["Warfarin can cause major or fatal bleeding."],
                 "drug_interactions": ["Concomitant use of drugs that increase bleeding risk. For patients taking sertraline, monitor INR."]},
    "aspirin": {"openfda": {"generic_name": ["ASPIRIN"]}, "effective_time": "20261125",
                "warnings": ["Ask a doctor before use if you take a blood-thinning (anticoagulant) drug."]},
    "sertraline": {"openfda": {"generic_name": ["SERTRALINE HYDROCHLORIDE"]}, "effective_time": "20261105",
                   "pregnancy": ["8.1 Pregnancy risk summary."],
                   "use_in_specific_populations": ["8.1 Pregnancy x. 8.2 Lactation Risk Summary low levels in milk. 8.4 Pediatric Use y"]},
}


def fake_get(url, params):
    if "enforcement" in url:
        return {"results": [{"report_date": "20260708", "classification": "Class II", "status": "Ongoing",
                             "recalling_firm": "Some firm", "product_description": "Metformin tablets", "reason_for_recall": "CGMP"}]}
    q = params["search"].split('"')[1]
    return {"results": [LABELS[q]]} if q in LABELS else None


def test_label_pairs_class_match_lactation_and_recalls(monkeypatch):
    monkeypatch.setattr(d, "_get", fake_get)
    lab = d.label("Sertraline 50mg")
    assert lab["status"] == "ok" and lab["label_date"] == "2026-11-05" and "_search" not in lab
    assert lab["lactation"].startswith("8.2 Lactation") and "Pediatric" not in lab["lactation"]
    assert d.label("paracetamol")["drug"] == "acetaminophen"           # Indian name -> US label name
    assert d.label("nosuchdrugzz")["status"] == "not_found"

    r = d.label_interactions(d.PairsReq(drugs=["Warfarin (5mg)", "Aspirin 75mg", "Sertraline"]))
    pairs = {tuple(p["pair"]): p for p in r["pairs"]}
    wa = pairs[("warfarin", "aspirin")]["label_mentions"]
    assert any(m["label_of"] == "aspirin" and m["via"] == "anticoagulant" for m in wa)
    ws = pairs[("warfarin", "sertraline")]["label_mentions"]
    assert any(m["label_of"] == "warfarin" and m["via"] == "" and "sertraline" in m["text"] for m in ws)
    assert pairs[("aspirin", "sertraline")]["label_mentions"] == []      # no mention -> no claim
    assert "not prove" in r["note"] and r["labels"]["warfarin"]["boxed_warning"]

    rc = d.recalls("metformin")
    assert rc["recalls"][0]["classification"] == "Class II" and "firm" not in rc["recalls"][0]
