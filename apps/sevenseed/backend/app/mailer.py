# -*- coding: utf-8 -*-
"""Send one email to a Sevenseed user, through whichever provider is configured.

Checked in order (the first one fully configured is used):
    RESEND_API_KEY + NOTIFY_FROM           https://resend.com  (HTTP API)
    BREVO_API_KEY  + NOTIFY_FROM           https://brevo.com   (HTTP API)
    SMTP_HOST + SMTP_USER + SMTP_PASSWORD  any SMTP server (From: SMTP_FROM or SMTP_USER)

NOTIFY_FROM must be an address on a domain verified with that provider, e.g.
"Sevenseed <alerts@yourdomain.com>". With nothing configured, email is off and
notifications stay in-app only; ``status()`` says so instead of pretending.
"""
from __future__ import annotations

import os
import re
import smtplib
from email.message import EmailMessage
from typing import Tuple

import httpx


def _env(k: str) -> str:
    return os.environ.get(k, "").strip()


def provider() -> str:
    if _env("RESEND_API_KEY") and _env("NOTIFY_FROM"):
        return "resend"
    if _env("BREVO_API_KEY") and _env("NOTIFY_FROM"):
        return "brevo"
    if _env("SMTP_HOST") and _env("SMTP_USER") and _env("SMTP_PASSWORD"):
        return "smtp"
    return ""


def status() -> dict:
    p = provider()
    return {"email_enabled": bool(p), "provider": p or None}


def _split_from(value: str) -> Tuple[str, str]:
    m = re.match(r"\s*(.*?)\s*<([^>]+)>\s*$", value)
    return (m.group(1) or "Sevenseed", m.group(2)) if m else ("Sevenseed", value.strip())


def send(to: str, subject: str, text: str) -> Tuple[bool, str]:
    """Returns (sent, detail). Never raises."""
    p = provider()
    if not p:
        return False, "email is not configured on this server"
    try:
        if p == "resend":
            r = httpx.post("https://api.resend.com/emails", timeout=20,
                           headers={"Authorization": f"Bearer {_env('RESEND_API_KEY')}"},
                           json={"from": _env("NOTIFY_FROM"), "to": [to], "subject": subject, "text": text})
            return (r.status_code < 300), f"resend {r.status_code}: {r.text[:200]}"
        if p == "brevo":
            name, addr = _split_from(_env("NOTIFY_FROM"))
            r = httpx.post("https://api.brevo.com/v3/smtp/email", timeout=20,
                           headers={"api-key": _env("BREVO_API_KEY"), "accept": "application/json"},
                           json={"sender": {"name": name, "email": addr}, "to": [{"email": to}],
                                 "subject": subject, "textContent": text})
            return (r.status_code < 300), f"brevo {r.status_code}: {r.text[:200]}"
        msg = EmailMessage()
        msg["Subject"], msg["To"] = subject, to
        msg["From"] = _env("SMTP_FROM") or _env("SMTP_USER")
        msg.set_content(text)
        port = int(_env("SMTP_PORT") or "587")
        if port == 465:
            with smtplib.SMTP_SSL(_env("SMTP_HOST"), port, timeout=20) as s:
                s.login(_env("SMTP_USER"), _env("SMTP_PASSWORD"))
                s.send_message(msg)
        else:
            with smtplib.SMTP(_env("SMTP_HOST"), port, timeout=20) as s:
                s.starttls()
                s.login(_env("SMTP_USER"), _env("SMTP_PASSWORD"))
                s.send_message(msg)
        return True, "smtp ok"
    except Exception as exc:
        return False, f"{p} error: {type(exc).__name__}: {exc}"[:300]
