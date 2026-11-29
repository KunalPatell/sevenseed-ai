# -*- coding: utf-8 -*-
"""
Decode Forest Pharmacy — Community Health & Emergency Healthcare Intelligence Engine.
100% Free Public Service: Jan Aushadhi generic savings, drug interaction screening,
rupee savings per prescription, openFDA monograph lookup, and emergency directory.
"""
from typing import Dict, Any, List, Optional
import re
import httpx

GENERIC_CATALOG = [
    {
        "brand_name": "Augmentin 625 Duo",
        "generic_name": "Amoxicillin + Clavulanic Acid (500mg + 125mg)",
        "pmbjp_code": "PMBJP-0012",
        "brand_mrp_inr": 223.50,
        "jan_aushadhi_price_inr": 48.00,
        "savings_pct": 78.5,
        "category": "Antibiotic",
        "dosage_form": "Tablet (10s)",
        "indications": "Bacterial respiratory, dental, skin & soft tissue infections",
    },
    {
        "brand_name": "Lipitor 20mg / Atorva 20",
        "generic_name": "Atorvastatin Calcium 20mg",
        "pmbjp_code": "PMBJP-0045",
        "brand_mrp_inr": 185.00,
        "jan_aushadhi_price_inr": 18.50,
        "savings_pct": 90.0,
        "category": "Cardiovascular",
        "dosage_form": "Tablet (10s)",
        "indications": "Hypercholesterolemia, prevention of cardiovascular disease",
    },
    {
        "brand_name": "Glycomet 500mg / Glucophage",
        "generic_name": "Metformin Hydrochloride 500mg",
        "pmbjp_code": "PMBJP-0028",
        "brand_mrp_inr": 42.00,
        "jan_aushadhi_price_inr": 6.50,
        "savings_pct": 84.5,
        "category": "Antidiabetic",
        "dosage_form": "Tablet (10s)",
        "indications": "Type 2 Diabetes Mellitus",
    },
    {
        "brand_name": "Pantocid 40mg / Pan 40",
        "generic_name": "Pantoprazole Sodium 40mg",
        "pmbjp_code": "PMBJP-0033",
        "brand_mrp_inr": 165.00,
        "jan_aushadhi_price_inr": 19.00,
        "savings_pct": 88.5,
        "category": "Gastroenterology",
        "dosage_form": "Tablet (10s)",
        "indications": "GERD, acid peptic disease, gastric ulcer",
    },
    {
        "brand_name": "Telma 40mg / Telmikind 40",
        "generic_name": "Telmisartan 40mg",
        "pmbjp_code": "PMBJP-0081",
        "brand_mrp_inr": 138.00,
        "jan_aushadhi_price_inr": 14.50,
        "savings_pct": 89.5,
        "category": "Hypertension",
        "dosage_form": "Tablet (10s)",
        "indications": "Essential hypertension",
    },
    {
        "brand_name": "Azithral 500mg / Azee 500",
        "generic_name": "Azithromycin 500mg",
        "pmbjp_code": "PMBJP-0019",
        "brand_mrp_inr": 132.00,
        "jan_aushadhi_price_inr": 38.00,
        "savings_pct": 71.2,
        "category": "Antibiotic",
        "dosage_form": "Tablet (5s)",
        "indications": "Upper respiratory tract infections, ENT infections",
    },
    {
        "brand_name": "Montair-LC / Telekast-L",
        "generic_name": "Montelukast 10mg + Levocetirizine 5mg",
        "pmbjp_code": "PMBJP-0104",
        "brand_mrp_inr": 210.00,
        "jan_aushadhi_price_inr": 32.00,
        "savings_pct": 84.8,
        "category": "Respiratory / Allergy",
        "dosage_form": "Tablet (10s)",
        "indications": "Allergic rhinitis, bronchial asthma prophylaxis",
    },
    {
        "brand_name": "Thyronorm 50mcg / Eltroxin",
        "generic_name": "Levothyroxine Sodium 50mcg",
        "pmbjp_code": "PMBJP-0062",
        "brand_mrp_inr": 145.00,
        "jan_aushadhi_price_inr": 26.00,
        "savings_pct": 82.1,
        "category": "Endocrinology",
        "dosage_form": "Tablet (100s)",
        "indications": "Hypothyroidism replacement therapy",
    },
    {
        "brand_name": "Dolo 650 / Calpol 650 / Crocin 650",
        "generic_name": "Paracetamol 650mg",
        "pmbjp_code": "PMBJP-0008",
        "brand_mrp_inr": 34.50,
        "jan_aushadhi_price_inr": 6.80,
        "savings_pct": 80.3,
        "category": "Analgesic / Antipyretic",
        "dosage_form": "Tablet (15s)",
        "indications": "Fever, mild to moderate pain",
    },
    {
        "brand_name": "Pan-D",
        "generic_name": "Pantoprazole 40mg + Domperidone 30mg",
        "pmbjp_code": "PMBJP-0036",
        "brand_mrp_inr": 245.00,
        "jan_aushadhi_price_inr": 38.00,
        "savings_pct": 84.5,
        "category": "Gastroenterology",
        "dosage_form": "Capsule (15s)",
        "indications": "Acid reflux with nausea or bloating",
    },
    {
        "brand_name": "Glycomet GP 1",
        "generic_name": "Metformin 500mg + Glimepiride 1mg",
        "pmbjp_code": "PMBJP-0054",
        "brand_mrp_inr": 165.00,
        "jan_aushadhi_price_inr": 28.00,
        "savings_pct": 83.0,
        "category": "Diabetology",
        "dosage_form": "Tablet (15s)",
        "indications": "Type 2 diabetes (blood sugar control)",
    },
    {
        "brand_name": "Ecosprin 75 / Loprin 75",
        "generic_name": "Aspirin 75mg",
        "pmbjp_code": "PMBJP-0071",
        "brand_mrp_inr": 12.00,
        "jan_aushadhi_price_inr": 3.50,
        "savings_pct": 70.8,
        "category": "Cardiovascular",
        "dosage_form": "Tablet (14s)",
        "indications": "Antiplatelet prophylaxis",
    },
    {
        "brand_name": "Shelcal 500 / Gemcal",
        "generic_name": "Calcium 500mg + Vitamin D3 250 IU",
        "pmbjp_code": "PMBJP-0092",
        "brand_mrp_inr": 144.00,
        "jan_aushadhi_price_inr": 24.00,
        "savings_pct": 83.3,
        "category": "Nutrition / Orthopedics",
        "dosage_form": "Tablet (15s)",
        "indications": "Calcium and Vitamin D deficiency",
    },
]

INTERACTIONS_DB = [
    {
        "drugs": ["aspirin", "warfarin"],
        "pair": "Aspirin + Warfarin (Oral Anticoagulant)",
        "severity": "CRITICAL",
        "mechanism": "Additive pharmacodynamic inhibition of platelet aggregation (Aspirin) and clotting factor synthesis (Warfarin).",
        "clinical_effect": "Major bleeding hazard: upper gastrointestinal hemorrhage, hematuria, and elevated PT/INR.",
        "management": "Avoid combination unless strictly indicated for prosthetic heart valves under tight INR monitoring (target 2.0-2.5).",
        "actionable_protocol": "Substitute with low-risk cardioprotective regimen if permitted by cardiologist; co-prescribe PPI (Pantoprazole).",
        "food_warning": "Maintain consistent dietary Vitamin K intake (spinach, kale, broccoli); avoid binge alcohol.",
    },
    {
        "drugs": ["metformin", "lisinopril"],
        "pair": "Metformin + Lisinopril",
        "severity": "MODERATE",
        "mechanism": "Lisinopril may increase insulin sensitivity and enhance hypoglycemic response to Metformin.",
        "clinical_effect": "Potential hypoglycemic episodes and transient dizziness.",
        "management": "Monitor blood glucose closely during initiation or dosage titration of Lisinopril.",
        "actionable_protocol": "Maintain regular meal intervals and carry fast-acting glucose tablets.",
        "food_warning": "Limit alcohol consumption; alcohol increases lactic acidosis risk with Metformin.",
    },
    {
        "drugs": ["aspirin", "ibuprofen"],
        "pair": "Aspirin + Ibuprofen (NSAID)",
        "severity": "HIGH",
        "mechanism": "Concurrent NSAID use competitively inhibits Aspirin's COX-1 acetylation and increases GI ulceration risk.",
        "clinical_effect": "Loss of cardioprotection and increased risk of gastric erosions.",
        "management": "Avoid co-administration. If analgesia is needed, consider Acetaminophen/Paracetamol.",
        "actionable_protocol": "Switch to Paracetamol 500mg for analgesia without antiplatelet interference.",
        "food_warning": "Take with meals or milk to minimize gastric mucosal irritation.",
    },
    {
        "drugs": ["atorvastatin", "clarithromycin"],
        "pair": "Atorvastatin + Clarithromycin",
        "severity": "CRITICAL",
        "mechanism": "Strong CYP3A4 inhibition by Clarithromycin dramatically elevates Atorvastatin serum levels.",
        "clinical_effect": "Acute rhabdomyolysis, severe myopathy, and secondary acute renal failure.",
        "management": "Temporarily withhold Atorvastatin during Clarithromycin antibiotic course, or substitute Azithromycin.",
        "actionable_protocol": "Pause Atorvastatin for duration of antibiotic course + 3 days clearance window.",
        "food_warning": "Avoid grapefruit and grapefruit juice (CYP3A4 intestinal inhibitor).",
    },
    {
        "drugs": ["telmisartan", "spironolactone"],
        "pair": "Telmisartan + Spironolactone",
        "severity": "HIGH",
        "mechanism": "Co-administration of ARBs with potassium-sparing diuretics produces additive hyperkalemia risk.",
        "clinical_effect": "Cardiac arrhythmias, muscle weakness, and acute hyperkalemia.",
        "management": "Frequent serum potassium and creatinine monitoring required. Discontinue potassium supplements.",
        "actionable_protocol": "Monitor serum K+ levels (<5.0 mEq/L target) and ECG PR interval.",
        "food_warning": "Avoid salt substitutes formulated with potassium chloride.",
    },
]

EMERGENCY_HOSPITALS = {
    "Ahmedabad": [
        {"name": "Civil Hospital (Asarwa)", "type": "Government Apex Hospital", "address": "Asarwa, Ahmedabad, Gujarat 380016", "phone": "+91 79 2268 0074", "emergency_24x7": "+91 79 2268 0074", "er_247": True, "free_services": "100% Free ER & Trauma Center", "blood_bank": True, "beds": 2800},
        {"name": "SVP Hospital (Sardar Vallabhbhai Patel)", "type": "Municipal Tertiary Hospital", "address": "Ellisbridge, Ahmedabad, Gujarat 380006", "phone": "+91 79 2657 7621", "emergency_24x7": "+91 79 2657 7621", "er_247": True, "free_services": "Ayushman Bharat / PMJAY Free Ward", "blood_bank": True, "beds": 1500},
        {"name": "Pradhan Mantri Jan Aushadhi Kendra (Navrangpura)", "type": "Generic Pharmacy Store", "address": "Shop 4, Stadium Commerce Complex, Navrangpura", "phone": "+91 79 2640 1822", "emergency_24x7": "+91 79 2640 1822", "er_247": False, "free_services": "70-85% Discounted Generic Medicines", "blood_bank": False, "beds": 0},
    ],
    "Mumbai": [
        {"name": "KEM Hospital (King Edward Memorial)", "type": "Municipal Corporation Apex Hospital", "address": "Acharya Donde Marg, Parel, Mumbai 400012", "phone": "+91 22 2410 7000", "emergency_24x7": "+91 22 2410 7000", "er_247": True, "free_services": "Free Emergency & Trauma Critical Care", "blood_bank": True, "beds": 2250},
        {"name": "Tata Memorial Cancer Hospital", "type": "Autonomous Charitable Center", "address": "Dr. E Borges Road, Parel, Mumbai 400012", "phone": "+91 22 2417 7000", "emergency_24x7": "+91 22 2417 7000", "er_247": True, "free_services": "Free/Subsidized Oncology Treatment", "blood_bank": True, "beds": 700},
    ],
    "Delhi": [
        {"name": "AIIMS (All India Institute of Medical Sciences)", "type": "National Apex Medical Institute", "address": "Sri Aurobindo Marg, Ansari Nagar, New Delhi 110029", "phone": "+91 11 2658 8500", "emergency_24x7": "+91 11 2658 8500", "er_247": True, "free_services": "Free Emergency Triage & Diagnostic Labs", "blood_bank": True, "beds": 2500},
        {"name": "Safdarjung Hospital", "type": "Central Government Hospital", "address": "Ring Road, Opposite AIIMS, New Delhi 110029", "phone": "+91 11 2616 5060", "emergency_24x7": "+91 11 2616 5060", "er_247": True, "free_services": "100% Free Government ER & Burn Unit", "blood_bank": True, "beds": 1600},
    ],
    "Bengaluru": [
        {"name": "Victoria Hospital (BMCRI)", "type": "Government Tertiary Hospital", "address": "Fort Road, Near City Market, Bengaluru 560002", "phone": "+91 80 2670 1150", "emergency_24x7": "+91 80 2670 1150", "er_247": True, "free_services": "Emergency Trauma & Free Medical Care", "blood_bank": True, "beds": 1200},
        {"name": "Bowring & Lady Curzon Hospital", "type": "Government Teaching Hospital", "address": "Shivaji Nagar, Bengaluru 560001", "phone": "+91 80 2559 1362", "emergency_24x7": "+91 80 2559 1362", "er_247": True, "free_services": "Free Outpatient & Emergency Triage", "blood_bank": True, "beds": 686},
    ],
}

COMMUNITY_CAMPS = [
    {
        "id": "camp_ahd_01",
        "title": "Free Mega Cardiac & Diabetes Health Checkup Camp",
        "organizer": "Decode Forest Pharmacy & AVP Charitable Trust",
        "city": "Ahmedabad",
        "location": "Community Health Center, Vatva Industrial Zone",
        "date": "Every Second Sunday",
        "time": "08:00 AM - 02:00 PM IST",
        "services": ["Free Blood Glucose (HbA1c)", "ECG & Blood Pressure Screening", "Free 1-Month Generic Metformin & Telmisartan", "Cardiologist Consultation"],
        "eligibility": "Open to all community members; zero charges.",
    },
    {
        "id": "camp_ahd_02",
        "title": "Voluntary Blood Donation Drive & Plasma Registry",
        "organizer": "Red Cross Society in association with Sevenseed",
        "city": "Ahmedabad",
        "location": "Town Hall Ground, Ellisbridge",
        "date": "Every Third Saturday",
        "time": "09:00 AM - 05:00 PM IST",
        "services": ["Free Complete Blood Count (CBC)", "Donor Certificate & Donor Card", "Nutritional Kit & Refreshments"],
        "eligibility": "Healthy adults aged 18-60 years, weight > 45kg.",
    },
]


def search_generic_medicines(query: str) -> List[Dict[str, Any]]:
    q = query.strip().lower()
    if not q:
        return GENERIC_CATALOG[:6]

    # Match the whole query first, then any non-numeric word of 3+ letters.
    # No match returns [] rather than an unrelated medicine.
    def _hay(item: Dict[str, Any]) -> str:
        return " ".join((item["brand_name"], item["generic_name"], item["category"], item["indications"])).lower()

    results = [item for item in GENERIC_CATALOG if q in _hay(item)]
    if not results:
        words = [w for w in re.split(r"[\s/\-,]+", q) if len(w) >= 3 and not w.isdigit()]
        results = [item for item in GENERIC_CATALOG if any(w in _hay(item) for w in words)]
    return results


def check_drug_interactions(drugs: List[str]) -> Dict[str, Any]:
    cleaned = [d.strip().lower() for d in drugs if d.strip()]
    if len(cleaned) < 2:
        return {
            "status": "nominal",
            "message": "At least 2 medications are required to evaluate drug-drug interactions.",
            "interactions": [],
            "food_guidance": "Always take prescription medications with plenty of water. Check package insert for meal timing.",
        }

    detected = []
    for rule in INTERACTIONS_DB:
        r_drugs = rule["drugs"]
        matches = [any(rd in input_drug for input_drug in cleaned) for rd in r_drugs]
        if all(matches):
            detected.append({k: v for k, v in rule.items() if k != "cdsco_advisory"})

    if detected:
        return {
            "status": "interaction_flagged",
            "interaction_count": len(detected),
            "highest_severity": "CRITICAL" if any(d["severity"] == "CRITICAL" for d in detected) else "HIGH",
            "interactions": detected,
            "disclaimer": "General information only, not medical advice. Don't stop or change a medicine without asking your doctor.",
        }

    # Not finding a pair in this short list says nothing about safety, so never call it "safe".
    return {
        "status": "not_in_list",
        "interaction_count": 0,
        "highest_severity": "UNKNOWN",
        "interactions": [],
        "message": (
            f"No interaction for this combination is in our reference list, which covers only {len(INTERACTIONS_DB)} common pairs. "
            "That does NOT mean it is safe: ask your pharmacist or doctor before taking these together."
        ),
        "disclaimer": "General information only, not medical advice.",
    }


def get_emergency_directory(city: str = "Ahmedabad") -> Dict[str, Any]:
    matched_city = city.strip().title()
    matched_city = {"New Delhi": "Delhi", "Bangalore": "Bengaluru"}.get(matched_city, matched_city)
    cities = list(EMERGENCY_HOSPITALS) if matched_city == "All" else [matched_city]
    hospitals = [
        {**facility, "city": directory_city}
        for directory_city in cities
        for facility in EMERGENCY_HOSPITALS.get(directory_city, [])
    ]
    camps = [camp for camp in COMMUNITY_CAMPS if matched_city == "All" or camp["city"].casefold() == matched_city.casefold()]
    return {
        "city": matched_city,
        "emergency_helpline": "108 (Free Emergency Ambulance) · 112 (National Unified Emergency)",
        "poison_helpline": "1800-116-117 (National Poison Information Centre - AIIMS)",
        "hospitals": hospitals,
        "upcoming_camps": camps,
        "official_kendra_locator": "https://janaushadhi.gov.in/locate-kendra",
        "official_hospital_locator": "https://hem.nha.gov.in/search",
        "disclaimer": "Reference directory — confirm availability directly with the hospital or call 108/112 in an emergency.",
    }


def calculate_prescription_savings(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Computes rupee savings per prescription using Jan Aushadhi PMBJP catalog."""
    line_items = []
    unmatched = []
    monthly_branded = 0.0
    monthly_generic = 0.0

    for entry in items:
        name = str(entry.get("medicine") or entry.get("name") or "").strip()
        strips_per_month = max(0.5, float(entry.get("strips_per_month", 2) or 2))
        if not name:
            continue
        matches = search_generic_medicines(name)
        if not matches:
            unmatched.append(name)
            continue
        best = matches[0]
        b_cost = round(best["brand_mrp_inr"] * strips_per_month, 2)
        g_cost = round(best["jan_aushadhi_price_inr"] * strips_per_month, 2)
        save = round(max(0.0, b_cost - g_cost), 2)
        monthly_branded += b_cost
        monthly_generic += g_cost
        line_items.append({
            "queried_name": name,
            "brand_reference": best["brand_name"],
            "generic_salt": best["generic_name"],
            "pmbjp_code": best["pmbjp_code"],
            "strips_per_month": strips_per_month,
            "monthly_branded_inr": b_cost,
            "monthly_generic_inr": g_cost,
            "monthly_savings_inr": save,
            "savings_pct": best["savings_pct"],
        })

    monthly_saved = round(max(0.0, monthly_branded - monthly_generic), 2)
    annual_saved = round(monthly_saved * 12.0, 2)
    return {
        "status": "success",
        "matched_count": len(line_items),
        "unmatched": unmatched,
        "line_items": line_items,
        "monthly_branded_inr": round(monthly_branded, 2),
        "monthly_generic_inr": round(monthly_generic, 2),
        "monthly_savings_inr": monthly_saved,
        "annual_savings_inr": annual_saved,
        "official_kendra_finder": "https://janaushadhi.gov.in/",
        "note": "Ask your prescribing doctor or pharmacist before substituting any brand or combination.",
    }


def lookup_fda_drug_label(drug: str) -> Dict[str, Any]:
    """Queries the public openFDA Drug Label API for official warnings & indications."""
    q = re.sub(r"[^a-zA-Z0-9\s\-]", "", (drug or "")).strip()
    if not q:
        return {"status": "error", "message": "Enter a generic molecule name (e.g. atorvastatin, metformin)."}
    try:
        r = httpx.get(
            "https://api.fda.gov/drug/label.json",
            params={"search": f'openfda.generic_name:"{q}" OR openfda.brand_name:"{q}"', "limit": 1},
            timeout=8.0,
        )
        if r.status_code == 404:
            return {"status": "not_found", "drug": q, "message": "No matching label found in openFDA."}
        r.raise_for_status()
        res = (r.json().get("results") or [None])[0]
        if not res:
            return {"status": "not_found", "drug": q, "message": "No label record returned."}
        openfda = res.get("openfda", {})
        return {
            "status": "ok",
            "source": "openFDA Official Drug Label API (api.fda.gov)",
            "drug": q,
            "brand_names": openfda.get("brand_name", [])[:5],
            "generic_names": openfda.get("generic_name", [])[:5],
            "boxed_warning": (res.get("boxed_warning") or [""])[0][:800],
            "warnings": (res.get("warnings") or res.get("warnings_and_cautions") or [""])[0][:1000],
            "drug_interactions": (res.get("drug_interactions") or [""])[0][:1000],
            "indications_and_usage": (res.get("indications_and_usage") or [""])[0][:800],
        }
    except Exception as exc:
        return {"status": "unavailable", "drug": q, "message": f"openFDA lookup unavailable ({type(exc).__name__})."}


def parse_prescription(text: str) -> Dict[str, Any]:
    """
    Parses doctor prescription notes, extracts active molecules, matches against PMBJP Jan Aushadhi
    generic registry, calculates monthly/annual savings, evaluates clinical drug interactions,
    and structures a 4-quadrant daily dosing schedule.
    """
    t = text.lower()
    matched_meds = []
    drug_names = []

    for item in GENERIC_CATALOG:
        brand_tokens = [tok.strip().lower() for tok in re.split(r"[/,\s]+", item["brand_name"]) if len(tok.strip()) >= 3]
        g_key = item["generic_name"].split()[0].lower()
        if any(bt in t for bt in brand_tokens) or g_key in t or item["category"].lower() in t:
            matched_meds.append({
                "brand": item["brand_name"],
                "salt": item["generic_name"],
                "pmbjp": f"Jan Aushadhi {item['generic_name'].split('+')[0].strip()}",
                "pmbjp_code": item["pmbjp_code"],
                "bPrice": f"₹{item['brand_mrp_inr']:.2f} ({item['dosage_form']})",
                "gPrice": f"₹{item['jan_aushadhi_price_inr']:.2f} ({item['dosage_form']})",
                "savings_inr": item["brand_mrp_inr"] - item["jan_aushadhi_price_inr"],
                "savings_pct": item["savings_pct"],
            })
            drug_names.append(g_key)

    if not matched_meds:
        return {
            "status": "no_match",
            "savingsMonth": "₹0 / month",
            "savingsYear": "₹0 / yr",
            "savingsPct": "No catalogued brand/salt detected in pasted text",
            "meds": [],
            "caution": "No known medicines from the Jan Aushadhi starter list matched your text. Enter exact brand or salt names (e.g. Augmentin, Dolo 650, Telma 40, Pan-D).",
            "schedule": [],
            "interaction_alert": check_drug_interactions([]),
        }

    monthly_savings = round(sum(m["savings_inr"] for m in matched_meds) * 2)
    annual_savings = monthly_savings * 12
    avg_pct = round(sum(m["savings_pct"] for m in matched_meds) / len(matched_meds))

    interaction_res = check_drug_interactions(drug_names)
    caution = (
        "Take medicines at consistent daily times. Maintain hydration. Avoid self-adjusting dosages without clinical consultation."
    )
    if interaction_res.get("interaction_count", 0) > 0:
        caution = f"CLINICAL ADVISORY: {interaction_res['interactions'][0]['clinical_effect']} {interaction_res['interactions'][0]['actionable_protocol']}"

    schedule = [
        {"time": "Morning (Empty Stomach / Breakfast)", "pills": matched_meds[0]["brand"] if len(matched_meds) > 0 else "None"},
        {"time": "Afternoon (Lunch)", "pills": matched_meds[1]["brand"] if len(matched_meds) > 1 else "None"},
        {"time": "Evening (Snack)", "pills": "Hydration / Electrolytes"},
        {"time": "Night (Dinner / Bedtime)", "pills": matched_meds[2]["brand"] if len(matched_meds) > 2 else (matched_meds[0]["brand"] if len(matched_meds) == 1 else "None")},
    ]

    return {
        "status": "success",
        "savingsMonth": f"₹{monthly_savings:,} / month",
        "savingsYear": f"₹{annual_savings:,} / yr",
        "savingsPct": f"{avg_pct}% savings with PMBJP Jan Aushadhi substitution",
        "meds": matched_meds,
        "caution": caution,
        "schedule": schedule,
        "interaction_alert": interaction_res,
    }


LAB_REFERENCE_RANGES: Dict[str, Dict[str, Any]] = {
    "hba1c": {"label": "HbA1c (3-Month Avg Sugar)", "unit": "%", "low": 4.0, "high": 5.6, "borderline_high": 6.4, "critical_high": 9.5, "meaning": "Long-term glycemic control; >=6.5% is typically in the diabetic range."},
    "fasting_glucose": {"label": "Fasting Blood Glucose", "unit": "mg/dL", "low": 70.0, "high": 99.0, "borderline_high": 125.0, "critical_low": 54.0, "critical_high": 250.0, "meaning": "Fasting plasma sugar after 8+ hours without food."},
    "total_cholesterol": {"label": "Total Cholesterol", "unit": "mg/dL", "low": 0.0, "high": 199.0, "borderline_high": 239.0, "meaning": "Combined HDL, LDL, and VLDL lipid burden."},
    "ldl": {"label": "LDL Cholesterol", "unit": "mg/dL", "low": 0.0, "high": 99.0, "borderline_high": 159.0, "meaning": "Atherogenic cholesterol fraction; targets are stricter with diabetes or cardiac history."},
    "hdl": {"label": "HDL Cholesterol", "unit": "mg/dL", "low_male": 40.0, "low_female": 50.0, "high": 120.0, "meaning": "Cardioprotective cholesterol; lower levels raise cardiovascular risk."},
    "triglycerides": {"label": "Triglycerides", "unit": "mg/dL", "low": 0.0, "high": 149.0, "borderline_high": 199.0, "critical_high": 500.0, "meaning": "Blood fats influenced by refined carbs, alcohol, and insulin sensitivity; >=500 raises pancreatitis risk."},
    "tsh": {"label": "TSH (Thyroid Stimulating Hormone)", "unit": "mIU/L", "low": 0.4, "high": 4.2, "borderline_high": 10.0, "meaning": "Pituitary marker regulating thyroid; high TSH often suggests hypothyroidism, very low suggests hyperthyroidism."},
    "hemoglobin": {"label": "Hemoglobin (CBC)", "unit": "g/dL", "low_male": 13.5, "low_female": 12.0, "high_male": 17.5, "high_female": 15.5, "critical_low": 8.0, "meaning": "Oxygen-carrying protein in red cells; low values suggest anemia."},
    "creatinine": {"label": "Serum Creatinine", "unit": "mg/dL", "low_male": 0.7, "low_female": 0.5, "high_male": 1.3, "high_female": 1.1, "critical_high": 3.0, "meaning": "Kidney filtration marker used with age and sex to compute CKD-EPI eGFR."},
    "vit_d": {"label": "Vitamin D (25-OH)", "unit": "ng/mL", "low": 30.0, "high": 100.0, "borderline_low": 20.0, "meaning": "<20 ng/mL indicates deficiency, 20-29 insufficiency; very common across urban India."},
    "vit_b12": {"label": "Vitamin B12", "unit": "pg/mL", "low": 210.0, "high": 900.0, "meaning": "Supports red cell synthesis and nerves; frequently low in vegetarian diets or long-term metformin/PPI use."},
    "alt": {"label": "ALT / SGPT (Liver Enzyme)", "unit": "U/L", "low": 0.0, "high": 45.0, "borderline_high": 90.0, "critical_high": 200.0, "meaning": "Hepatocellular enzyme elevated in fatty liver, viral hepatitis, or drug-induced liver stress."},
    "uric_acid": {"label": "Serum Uric Acid", "unit": "mg/dL", "low_male": 3.4, "low_female": 2.4, "high_male": 7.0, "high_female": 6.0, "meaning": "Purine metabolite linked with gout flares and renal stone risk when elevated."},
}


def analyze_lab_biomarkers(biomarkers: Dict[str, Any], age: int = 35, sex: str = "male") -> Dict[str, Any]:
    """
    Decodes standard pathology lab markers against adult reference intervals and computes
    race-free CKD-EPI 2021 eGFR when serum creatinine is supplied.
    """
    sx = "female" if str(sex or "").strip().lower().startswith("f") else "male"
    age_clamped = max(18, min(110, int(age or 35)))

    interpreted: List[Dict[str, Any]] = []
    flagged_count = 0
    urgent_flags: List[str] = []

    for key, raw_val in (biomarkers or {}).items():
        norm_key = str(key).strip().lower()
        spec = LAB_REFERENCE_RANGES.get(norm_key)
        if not spec or raw_val in (None, ""):
            continue
        try:
            val = float(raw_val)
        except (TypeError, ValueError):
            continue
        if val < 0:
            continue

        low = spec.get(f"low_{sx}", spec.get("low", 0.0))
        high = spec.get(f"high_{sx}", spec.get("high", 999999.0))
        crit_low = spec.get("critical_low")
        crit_high = spec.get("critical_high")
        bord_low = spec.get("borderline_low")
        bord_high = spec.get("borderline_high")

        status = "NORMAL"
        if crit_low is not None and val <= crit_low:
            status = "CRITICAL_LOW"
            urgent_flags.append(f"{spec['label']} critically low ({val} {spec['unit']})")
        elif crit_high is not None and val >= crit_high:
            status = "CRITICAL_HIGH"
            urgent_flags.append(f"{spec['label']} critically elevated ({val} {spec['unit']})")
        elif val < low:
            status = "BORDERLINE_LOW" if (bord_low is not None and val >= bord_low) else "LOW"
        elif val > high:
            status = "BORDERLINE_HIGH" if (bord_high is not None and val <= bord_high) else "HIGH"

        if status != "NORMAL":
            flagged_count += 1

        interpreted.append({
            "key": norm_key,
            "label": spec["label"],
            "value": round(val, 2),
            "unit": spec["unit"],
            "reference_range": f"{low} – {high} {spec['unit']}",
            "status": status,
            "clinical_note": spec["meaning"],
        })

    # Compute CKD-EPI 2021 eGFR if creatinine provided (> 0)
    egfr_info: Optional[Dict[str, Any]] = None
    scr_raw = (biomarkers or {}).get("creatinine")
    if scr_raw not in (None, ""):
        try:
            scr = float(scr_raw)
            if scr > 0:
                kappa = 0.7 if sx == "female" else 0.9
                alpha = -0.241 if sx == "female" else -0.302
                mult = 1.012 if sx == "female" else 1.0
                egfr = 142.0 * (min(scr / kappa, 1.0) ** alpha) * (max(scr / kappa, 1.0) ** -1.200) * (0.9938 ** age_clamped) * mult
                egfr_round = round(egfr, 1)
                if egfr_round >= 90:
                    stage = "G1 (>=90 mL/min/1.73m² — normal filtration unless structural/urine findings exist)"
                elif egfr_round >= 60:
                    stage = "G2 (60-89 mL/min/1.73m² — mildly reduced filtration)"
                elif egfr_round >= 30:
                    stage = "G3 (30-59 mL/min/1.73m² — moderate reduction; physician evaluation needed)"
                else:
                    stage = "G4/G5 (<30 mL/min/1.73m² — severe reduction; urgent nephrology review)"
                    urgent_flags.append(f"CKD-EPI eGFR {egfr_round} requires prompt nephrology evaluation")
                egfr_info = {
                    "equation": "CKD-EPI 2021 (Race-Free Creatinine)",
                    "egfr_ml_min_173m2": egfr_round,
                    "age": age_clamped,
                    "sex": sx,
                    "interpretation": stage,
                }
        except (TypeError, ValueError):
            pass

    return {
        "status": "ok",
        "analyzed_count": len(interpreted),
        "flagged_count": flagged_count,
        "urgent_flags": urgent_flags,
        "biomarkers": interpreted,
        "ckd_epi_egfr": egfr_info,
        "available_keys": list(LAB_REFERENCE_RANGES.keys()),
        "disclaimer": (
            "Educational reference-range decoder only — never a diagnosis. Lab ranges vary by assay kit and clinical context; review results with a licensed physician."
        ),
    }
