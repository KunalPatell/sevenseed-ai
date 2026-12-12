# -*- coding: utf-8 -*-
"""AVP Trust: volunteers. People offer their time at /trust/volunteer-portal.html (codes TV-...).

The trust team calls each one, checks ID, and marks them verified on /trust/volunteers-desk.html.
Nothing is public: volunteers are never listed, and there are no invented openings or counts.
Operators: SEVENSEED_ADMIN_EMAILS or TRUST_ADMIN_EMAILS, or X-Admin-Key.
"""
from partners import make_partners

KINDS = {
    "health_camps": "Help at health camps",
    "teaching": "Teach or mentor students",
    "food_relief": "Food and ration drives",
    "disaster": "Disaster relief",
    "elderly": "Visit or help elderly people",
    "documents": "Help people get scheme benefits and documents",
    "tech": "Tech, design or data work",
    "fundraising": "Fundraising and CSR outreach",
    "driving": "Driving / transport",
    "other": "Something else",
}

router, _helpers = make_partners(slug="trust", base="/api/trust/volunteers", table="trust_volunteers",
                                 code_prefix="TV", staff_env="TRUST_ADMIN_EMAILS", venture="trust", kinds=KINDS,
                                 noun="volunteer", desk_page="/trust/volunteers-desk.html", public_listing=False)
