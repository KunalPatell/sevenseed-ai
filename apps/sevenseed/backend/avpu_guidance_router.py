"""Avpu: ask a guide for study and career guidance.

Mounted at /api/avpu/guidance (venture_desk.make_desk). Operators: SEVENSEED_ADMIN_EMAILS or
AVPU_STAFF_EMAILS. Page /avpu/guidance.html, desk /avpu/guidance-desk.html.
"""
from venture_desk import make_desk

STATUSES = {
    "received": "Question received",
    "working": "A guide is looking at it",
    "answered": "Answered — see the message",
    "need_info": "We need something from you — see the message",
    "closed": "Closed",
    "cancelled": "Cancelled",
}
CATEGORIES = {
    "stream": "Which stream, course or college after 10th / 12th / graduation",
    "exam": "Preparing for an exam (board, JEE, NEET, CUET, govt jobs...)",
    "study_plan": "Make a study plan / I'm falling behind",
    "subject": "Stuck on a subject or topic",
    "scholarship": "Scholarships and fee help",
    "admission": "Admission forms and documents",
    "career": "Career after my studies",
    "other": "Something else",
}

router = make_desk(slug="avpu", base="/api/avpu/guidance", table="avpu_guidance_requests", code_prefix="AV",
                   staff_env="AVPU_STAFF_EMAILS", venture="avpu", statuses=STATUSES,
                   open_statuses=("received", "working", "need_info"), categories=CATEGORIES,
                   page="/avpu/guidance.html", desk_page="/avpu/guidance-desk.html", noun="study guidance question")
