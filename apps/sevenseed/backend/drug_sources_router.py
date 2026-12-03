"""Official-source medicine facts for Decode Pharmacy, straight from public US FDA data.

* /api/health/label: the openFDA drug label (boxed warning, interactions, pregnancy,
  lactation) with its effective date and a DailyMed link.
* /api/health/label-interactions: for each pair of medicines, the sentences in one
  label's "Drug interactions" section that name the other medicine.
* /api/health/recalls: openFDA drug recall (enforcement) reports.

US labels describe US products. Indian brands, strengths and combinations can
differ, and a label that does not mention a pair does not prove the pair is safe.
The responses say so.
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(tags=["pharmacy-sources"])
_TTL = 6 * 3600
_cache: Dict[str, tuple] = {}
LABEL_NOTE = ("From the US FDA label via openFDA. Indian brands, strengths and combinations can differ. "
              "If a label does not mention a pair, that does not prove the pair is safe. Ask your doctor or pharmacist.")

# Common Indian names -> the name used on US labels.
ALIASES = {"paracetamol": "acetaminophen", "salbutamol": "albuterol", "adrenaline": "epinephrine",
           "frusemide": "furosemide", "glibenclamide": "glyburide", "lignocaine": "lidocaine",
           "pethidine": "meperidine", "thyroxine": "levothyroxine", "aspirin": "aspirin"}


# Labels often name a class ("NSAIDs", "anticoagulants") instead of each medicine.
_SSRI = ["ssri", "ssris", "selective serotonin reuptake inhibitor", "serotonergic"]
_NSAID = ["nsaid", "nsaids", "non-steroidal anti-inflammatory"]
_ANTICOAG = ["anticoagulant", "anticoagulants", "anticoagulation", "blood thinner", "thinning the blood"]
_STATIN = ["statin", "statins"]
_ACEI = ["ace inhibitor", "ace inhibitors"]
_ARB = ["angiotensin ii receptor blocker", "arb", "arbs"]
_PPI = ["proton pump inhibitor", "ppi", "ppis"]
CLASSES = {
    "aspirin": _NSAID + ["antiplatelet", "salicylate", "salicylates"], "ibuprofen": _NSAID, "diclofenac": _NSAID,
    "naproxen": _NSAID, "aceclofenac": _NSAID, "clopidogrel": ["antiplatelet", "p2y12"], "warfarin": _ANTICOAG,
    "apixaban": _ANTICOAG, "rivaroxaban": _ANTICOAG, "dabigatran": _ANTICOAG, "sertraline": _SSRI,
    "fluoxetine": _SSRI, "escitalopram": _SSRI, "paroxetine": _SSRI, "atorvastatin": _STATIN, "simvastatin": _STATIN,
    "rosuvastatin": _STATIN, "amlodipine": ["calcium channel blocker"], "lisinopril": _ACEI, "enalapril": _ACEI,
    "ramipril": _ACEI, "telmisartan": _ARB, "losartan": _ARB, "spironolactone": ["potassium-sparing diuretic"],
    "omeprazole": _PPI, "pantoprazole": _PPI, "clarithromycin": ["macrolide", "strong cyp3a4 inhibitor", "strong cyp3a4 inhibitors"],
    "ciprofloxacin": ["fluoroquinolone", "fluoroquinolones", "quinolone"], "tramadol": ["opioid", "opioids", "serotonergic"],
    "alprazolam": ["benzodiazepine", "benzodiazepines", "cns depressant", "cns depressants"],
    "glimepiride": ["sulfonylurea", "sulfonylureas"],
}
_SEARCH_FIELDS = ("drug_interactions", "boxed_warning", "contraindications", "warnings_and_cautions", "warnings",
                  "do_not_use", "ask_doctor_or_pharmacist", "stop_use")


def _name(raw: str) -> str:
    q = re.sub(r"\(.*?\)", " ", raw or "")
    q = re.sub(r"\b\d+(\.\d+)?\s*(mg|mcg|g|ml|iu|%)\b", " ", q, flags=re.I)
    q = re.sub(r"[^a-zA-Z\s\-]", " ", q).strip().lower()
    q = re.sub(r"\s+", " ", q)
    return ALIASES.get(q, q)


def _get(url: str, params: dict) -> Any:
    key = url + repr(sorted(params.items()))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    r = httpx.get(url, params=params, timeout=10.0)
    if r.status_code == 404:
        data = None
    else:
        r.raise_for_status()
        data = r.json()
    if len(_cache) > 500:
        _cache.clear()
    _cache[key] = (time.time(), data)
    return data


def _first(res: dict, *fields: str) -> str:
    for f in fields:
        v = res.get(f)
        if v:
            return " ".join(v)[:4000] if isinstance(v, list) else str(v)[:4000]
    return ""


def fetch_label(drug: str) -> Dict[str, Any]:
    q = _name(drug)
    if len(q) < 3:
        return {"status": "error", "drug": drug, "message": "Enter a medicine name."}
    try:
        data = _get("https://api.fda.gov/drug/label.json",
                    {"search": f'openfda.generic_name:"{q}" OR openfda.substance_name:"{q}" OR openfda.brand_name:"{q}"',
                     "sort": "effective_time:desc", "limit": 1})
    except Exception as exc:
        return {"status": "unavailable", "drug": q, "message": f"The FDA label service did not answer ({type(exc).__name__}). Try again later."}
    res = ((data or {}).get("results") or [None])[0]
    if not res:
        return {"status": "not_found", "drug": q,
                "message": "No US FDA label found under this name. Try the generic (salt) name."}
    o = res.get("openfda", {})
    set_id = (o.get("spl_set_id") or [res.get("set_id") or ""])[0]
    eff = res.get("effective_time", "")
    return {
        "status": "ok", "drug": q, "source": "US FDA drug label (openFDA)",
        "generic_names": o.get("generic_name", [])[:3], "brand_names": o.get("brand_name", [])[:3],
        "label_date": f"{eff[:4]}-{eff[4:6]}-{eff[6:8]}" if len(eff) >= 8 else "",
        "dailymed_url": f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={set_id}" if set_id else "",
        "lactmed_url": f"https://www.ncbi.nlm.nih.gov/books/NBK501922/?term={q.replace(' ', '+')}",
        "boxed_warning": _first(res, "boxed_warning"),
        "drug_interactions": _first(res, "drug_interactions"),
        "pregnancy": _first(res, "pregnancy", "teratogenic_effects", "pregnancy_or_breast_feeding"),
        "lactation": _first(res, "lactation", "nursing_mothers") or _section(" ".join(res.get("use_in_specific_populations") or []), "8.2"),
        "_search": " ".join(_first(res, f) for f in _SEARCH_FIELDS),
        "warnings": _first(res, "warnings_and_cautions", "warnings")[:1500],
        "note": LABEL_NOTE,
    }


def _section(text: str, num: str) -> str:
    m = re.search(re.escape(num) + r"\s+\w.*?(?=\s8\.\d\s+[A-Z]|$)", text or "", re.S)
    return m.group(0)[:2500] if m else ""


@router.get("/api/health/label")
def label(drug: str):
    out = dict(fetch_label(drug))
    out.pop("_search", None)
    return out


def _sentences_naming(text: str, terms: List[str]) -> List[str]:
    out = []
    for s in re.split(r"(?<=[.;])\s+", text):
        low = s.lower()
        if any(re.search(r"\b" + re.escape(t) + r"\b", low) for t in terms if len(t) >= 3):
            out.append(s.strip()[:500])
        if len(out) >= 4:
            break
    return out


class PairsReq(BaseModel):
    drugs: List[str]


@router.post("/api/health/label-interactions")
def label_interactions(req: PairsReq):
    names = []
    for d in req.drugs[:6]:
        n = _name(d)
        if len(n) >= 3 and n not in names:
            names.append(n)
    if len(names) < 2:
        raise HTTPException(400, "Add at least two medicines.")
    labels = {n: fetch_label(n) for n in names}
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            found = []
            for x, y in ((a, b), (b, a)):
                lx, ly = labels[x], labels[y]
                if lx.get("status") != "ok":
                    continue
                names_y = {y, *[g.lower() for g in ly.get("generic_names", []) if len(g) < 40]} if ly.get("status") == "ok" else {y}
                hits = [(s, "") for s in _sentences_naming(lx.get("_search", ""), sorted(names_y))]
                if not hits:  # the label may name the class instead ("NSAIDs", "anticoagulants")
                    for s in _sentences_naming(lx.get("_search", ""), CLASSES.get(y, []))[:2]:
                        via = next((t for t in CLASSES.get(y, []) if re.search(r"\b" + re.escape(t) + r"\b", s.lower())), "")
                        hits.append((s, via))
                for s, via in hits:
                    found.append({"label_of": x, "mentions": y, "via": via, "text": s,
                                  "label_date": lx.get("label_date"), "dailymed_url": lx.get("dailymed_url")})
            checked = [x for x in (a, b) if labels[x].get("status") == "ok"]
            pairs.append({"pair": [a, b], "label_mentions": found, "labels_checked": checked})
    return {
        "status": "ok",
        "labels": {n: {k: labels[n].get(k) for k in ("status", "message", "label_date", "dailymed_url", "boxed_warning", "generic_names")}
                   for n in names},
        "pairs": pairs,
        "note": LABEL_NOTE,
    }


@router.get("/api/health/recalls")
def recalls(drug: str):
    q = _name(drug)
    if len(q) < 3:
        raise HTTPException(400, "Enter a medicine name.")
    try:
        data = _get("https://api.fda.gov/drug/enforcement.json",
                    {"search": f'product_description:"{q}"', "sort": "report_date:desc", "limit": 5})
    except Exception as exc:
        return {"status": "unavailable", "drug": q, "message": f"The FDA recall service did not answer ({type(exc).__name__})."}
    items = [{"date": f"{r.get('report_date', '')[:4]}-{r.get('report_date', '')[4:6]}-{r.get('report_date', '')[6:8]}",
              "classification": r.get("classification", ""), "status": r.get("status", ""),
              "product": (r.get("product_description") or "")[:300],
              "reason": (r.get("reason_for_recall") or "")[:400], "country": r.get("country", "")}
             for r in ((data or {}).get("results") or [])]
    return {"status": "ok", "drug": q, "recalls": items, "source": "US FDA recall reports (openFDA enforcement)",
            "note": "These are US recalls. For Indian drug quality alerts, see the CDSCO website.",
            "india_alerts_url": "https://cdsco.gov.in/"}
