# -*- coding: utf-8 -*-
"""Decode Forest Pharmacy: is my medicine sold as a Jan Aushadhi generic?

Source: the official annexure "The list of 2110 generic medicines under PMBJP
till 31.12.2025" (Press Information Bureau, Feb 2026, Lok Sabha reply by the
Minister for Chemicals and Fertilizers). It gives the PMBJP drug code, the
generic name with strength, and the pack size. It has no prices, so this API
never shows one: the shopper reads the MRP at the Kendra and the savings
calculator on the page works from prices they enter.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["pharmacy-janaushadhi"])
DATA = Path(__file__).resolve().parent / "reference_data" / "janaushadhi_2110.json"
SOURCE = {
    "title": "List of 2110 generic medicines under PMBJP till 31.12.2025",
    "publisher": "Press Information Bureau, Government of India (Feb 2026)",
    "url": "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/feb/doc202626781701.pdf",
    "kendra_locator": "https://janaushadhi.gov.in/",
    "note": "The official list has drug codes and pack sizes but no prices. Ask for the drug code at any Jan Aushadhi Kendra; "
            "check the MRP there. Only switch medicines with your doctor's or pharmacist's agreement.",
}
# Common spellings people type -> the spelling used in the list.
ALIASES = {"amoxicillin": "amoxycillin", "paracetamol": "paracetamol", "acetaminophen": "paracetamol",
           "clavulanic": "clavulan", "metformin": "metformin", "pantoprazole": "pantoprazole",
           "vitamin d": "cholecalciferol", "vit d": "cholecalciferol", "b12": "cyanocobalamin",
           "salbutamol": "salbutamol", "albuterol": "salbutamol", "thyroxine": "thyroxine", "eltroxin": "thyroxine",
           "duloxetine": "duloxetin", "aspirin": "aspirin", "ecosprin": "aspirin", "dolo": "paracetamol",
           "crocin": "paracetamol", "calpol": "paracetamol", "augmentin 625": "amoxycillin 500 clavulan 125",
           "augmentin": "amoxycillin clavulan",
           "pan 40": "pantoprazole 40", "pan-40": "pantoprazole 40", "glycomet": "metformin", "telma": "telmisartan",
           "amlong": "amlodipine", "atorva": "atorvastatin", "rosuvas": "rosuvastatin", "azee": "azithromycin",
           "montair": "montelukast", "allegra": "fexofenadine", "shelcal": "calcium", "thyronorm": "thyroxine",
           "zerodol": "aceclofenac", "combiflam": "ibuprofen paracetamol", "cetzine": "cetirizine", "okacet": "cetirizine"}


@lru_cache(maxsize=1)
def _items() -> list[dict]:
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    for r in rows:
        r["_h"] = re.sub(r"[^a-z0-9.]+", " ", r["n"].lower())
    return rows


def _norm_num(s: str) -> str:
    return s.rstrip("0").rstrip(".") if "." in s else s


def search(q: str, limit: int = 30) -> list[dict]:
    q = q.lower().strip()
    for k, v in ALIASES.items():
        if re.search(rf"\b{re.escape(k)}\b", q):
            q = re.sub(rf"\b{re.escape(k)}\b", v, q)
    words = [w for w in re.split(r"[^a-z]+", q) if len(w) >= 3 and w not in {"tablet", "tablets", "tab", "caps", "capsule",
                                                                           "capsules", "syrup", "and", "with", "injection", "mg"}]
    nums = {_norm_num(n) for n in re.findall(r"\d+(?:\.\d+)?", q)}
    if not words:
        return []
    out = []
    for r in _items():
        h = r["_h"]
        hits = sum(1 for w in words if re.search(rf"\b{re.escape(w[:max(5, len(w) - 2)])}", h))
        if hits < len(words):
            continue
        have = {_norm_num(n) for n in re.findall(r"\d+(?:\.\d+)?", h)}
        num_hits = len(nums & have)
        # fewer extra ingredients first: "paracetamol" should rank plain paracetamol above combinations
        n = r["n"].lower()
        extra = n.count(" and ") + n.count(",") + n.count("+")
        if not re.search(r"inj|vial|amp", q) and re.search(r"injection|vial|infusion", n):
            extra += 3  # most people look for tablets, not hospital injections
        out.append((num_hits, -extra, -len(h), r))
    out.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    return [{"drug_code": r["c"], "name": r["n"], "pack": r["p"], "strength_match": nh > 0 if nums else None}
            for nh, _, _, r in out[:limit]]


@router.get("/api/health/janaushadhi")
def janaushadhi(q: str = "", limit: int = 30):
    if len(q.strip()) < 3:
        raise HTTPException(400, "Type at least 3 letters of the medicine's salt (generic) name.")
    res = search(q[:120], max(1, min(limit, 60)))
    return {"query": q, "results": res, "count": len(res), "total_in_list": len(_items()), "source": SOURCE}
