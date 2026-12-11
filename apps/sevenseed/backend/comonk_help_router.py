"""Comonk: ask the team for help at any step of getting a job.

Mounted at /api/comonk/help (venture_desk.make_desk). Operators: SEVENSEED_ADMIN_EMAILS or
COMONK_STAFF_EMAILS. Page /comonk-ai/get-help.html, desk /comonk-ai/help-desk.html.
"""
from venture_desk import make_desk

STATUSES = {
    "received": "Request received",
    "working": "We are working on it",
    "answered": "Answered — see the message",
    "need_info": "We need something from you — see the message",
    "closed": "Closed",
    "cancelled": "Cancelled",
}
CATEGORIES = {
    "find_job": "Help me find jobs that suit me",
    "resume": "Make or fix my resume / CV",
    "apply": "Help me fill an application or government form",
    "interview": "Prepare me for an interview",
    "scam_check": "Is this job offer or company real?",
    "offer": "Understand my offer letter or salary",
    "skills": "Which course or skill should I learn?",
    "other": "Something else",
}

router = make_desk(slug="comonk", base="/api/comonk/help", table="comonk_help_requests", code_prefix="CM",
                   staff_env="COMONK_STAFF_EMAILS", venture="comonk", statuses=STATUSES,
                   open_statuses=("received", "working", "need_info"), categories=CATEGORIES,
                   page="/comonk-ai/get-help.html", desk_page="/comonk-ai/help-desk.html", noun="job help request")
