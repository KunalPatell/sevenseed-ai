# -*- coding: utf-8 -*-
"""Decode Forest Pharmacy: health advisors — doctors, pharmacists and other professionals who volunteer.

Professionals apply at /pharmacy/advisors.html (codes HA-...). The team checks their registration
(e.g. State Medical Council / Pharmacy Council number) on /pharmacy/advisors-desk.html. Only verified
advisors who chose to be listed appear publicly, with how and when people can reach them.
"""
from partners import make_partners

KINDS = {
    "doctor": "Doctor (MBBS / MD)",
    "ayush_doctor": "AYUSH doctor (BAMS / BHMS / BUMS)",
    "pharmacist": "Pharmacist",
    "nurse": "Nurse",
    "dietitian": "Dietitian / nutritionist",
    "physio": "Physiotherapist",
    "counsellor": "Counsellor / psychologist",
    "yoga": "Yoga instructor",
}

router, _helpers = make_partners(slug="pharmacy", base="/api/pharmacy/advisors", table="pharmacy_advisors",
                                 code_prefix="HA", staff_env="PHARMACY_STAFF_EMAILS", venture="pharmacy", kinds=KINDS,
                                 noun="health advisor", desk_page="/pharmacy/advisors-desk.html", public_listing=True)
