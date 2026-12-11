# -*- coding: utf-8 -*-
"""AVP Trust: people ask the trust for help; the trust team verifies, helps or refers them.

Mounted at /api/trust/help (see venture_desk.make_desk). Operators: SEVENSEED_ADMIN_EMAILS
or TRUST_ADMIN_EMAILS, or X-Admin-Key. Customer page /trust/get-help.html, desk /trust/help-desk.html.
"""
from venture_desk import make_desk

STATUSES = {
    "received": "Request received",
    "verifying": "We are checking the details",
    "approved": "Approved — help is being arranged",
    "helped": "Help given",
    "referred": "Referred to a scheme or partner who can help",
    "declined": "We could not help this time",
    "cancelled": "Cancelled",
}
CATEGORIES = {
    "food": "Food / ration",
    "medical": "Medical treatment or medicines",
    "education": "School or college fees, books",
    "shelter": "Shelter or housing",
    "disability": "Disability aids (wheelchair, hearing aid…)",
    "livelihood": "Job, skills or small business",
    "elderly": "Elderly care",
    "disaster": "Flood, fire or other disaster",
    "documents": "Help getting Aadhaar, ration card, pension or scheme benefits",
    "other": "Something else",
}

router = make_desk(slug="trust", base="/api/trust/help", table="trust_help_requests", code_prefix="TR",
                   staff_env="TRUST_ADMIN_EMAILS", venture="trust", statuses=STATUSES,
                   open_statuses=("received", "verifying", "approved"), categories=CATEGORIES,
                   page="/trust/get-help.html", desk_page="/trust/help-desk.html", noun="help request")
