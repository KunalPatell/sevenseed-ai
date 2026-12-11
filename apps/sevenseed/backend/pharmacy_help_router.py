"""Decode Forest Pharmacy: ask the team for help finding a medicine, insurance, a camp or a doctor.

Mounted at /api/pharmacy/help (venture_desk.make_desk). Operators: SEVENSEED_ADMIN_EMAILS or
PHARMACY_STAFF_EMAILS. Page /pharmacy/ask.html, desk /pharmacy/help-desk.html. The team are not
doctors: medical questions are pointed to eSanjeevani (free government tele-consultation) or a clinic.
"""
from venture_desk import make_desk

STATUSES = {
    "received": "Request received",
    "working": "We are working on it",
    "answered": "Answered — see the message",
    "referred": "Referred to a doctor, hospital or scheme",
    "closed": "Closed",
    "cancelled": "Cancelled",
}
CATEGORIES = {
    "find_medicine": "Find a medicine or a cheaper option",
    "insurance": "Free health insurance (Ayushman Bharat / state schemes)",
    "camp": "Free health camp near me, or request one for our area",
    "doctor": "Find a doctor, hospital or free consultation",
    "other": "Something else",
}

router = make_desk(slug="pharmacy", base="/api/pharmacy/help", table="pharmacy_help_requests", code_prefix="DF",
                   staff_env="PHARMACY_STAFF_EMAILS", venture="pharmacy", statuses=STATUSES,
                   open_statuses=("received", "working"), categories=CATEGORIES,
                   page="/pharmacy/ask.html", desk_page="/pharmacy/help-desk.html", noun="health help request")
