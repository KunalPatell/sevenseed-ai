"""Rakshak URL reputation with the visitor's own keys (bring your own key).

The browser sends its own VirusTotal and/or Google Safe Browsing key with each
request; the server only forwards the lookup (those services do not allow calls
straight from a web page) and never stores or logs the key. Looking up a URL
reveals that URL to the provider; submitting a URL for a fresh scan makes it
visible to VirusTotal's community, so that only happens when the visitor asks.
"""
from __future__ import annotations

import base64
import datetime as _dt
from typing import Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

router = APIRouter(tags=["rakshak-reputation"])


class RepReq(BaseModel):
    url: str
    submit: bool = False   # ask VirusTotal to scan a URL it has not seen


def _norm(url: str) -> str:
    u = (url or "").strip()
    if not u or len(u) > 2000:
        raise HTTPException(400, "Enter a URL.")
    if u.lower().startswith(("javascript:", "data:", "vbscript:", "file:")):
        raise HTTPException(400, "Only web addresses (http or https) can be checked.")
    return u if "://" in u else "https://" + u


def _virustotal(url: str, key: str, submit: bool) -> dict:
    uid = base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")
    h = {"x-apikey": key}
    try:
        r = httpx.get(f"https://www.virustotal.com/api/v3/urls/{uid}", headers=h, timeout=12)
        if r.status_code == 401:
            return {"status": "bad_key", "message": "VirusTotal did not accept this key."}
        if r.status_code == 429:
            return {"status": "rate_limited", "message": "Your VirusTotal key's quota is used up for now (free keys allow 4 lookups a minute)."}
        if r.status_code == 404:
            if not submit:
                return {"status": "unknown", "message": "VirusTotal has no report for this exact URL yet."}
            s = httpx.post("https://www.virustotal.com/api/v3/urls", headers=h, data={"url": url}, timeout=12)
            if s.status_code >= 300:
                return {"status": "error", "message": f"VirusTotal refused the scan request (HTTP {s.status_code})."}
            return {"status": "submitted", "message": "Sent to VirusTotal for scanning. Check again in a minute."}
        r.raise_for_status()
        a = (r.json().get("data") or {}).get("attributes") or {}
        stats = a.get("last_analysis_stats") or {}
        when = a.get("last_analysis_date")
        return {"status": "ok", "malicious": int(stats.get("malicious", 0)), "suspicious": int(stats.get("suspicious", 0)),
                "harmless": int(stats.get("harmless", 0)), "undetected": int(stats.get("undetected", 0)),
                "last_analysis": _dt.datetime.utcfromtimestamp(when).strftime("%Y-%m-%d %H:%M UTC") if when else "",
                "report_url": f"https://www.virustotal.com/gui/url/{uid}"}
    except httpx.HTTPError as exc:
        return {"status": "error", "message": f"VirusTotal could not be reached ({type(exc).__name__})."}


def _safe_browsing(url: str, key: str) -> dict:
    body = {"client": {"clientId": "sevenseed-rakshak", "clientVersion": "1.0"},
            "threatInfo": {"threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE", "POTENTIALLY_HARMFUL_APPLICATION"],
                           "platformTypes": ["ANY_PLATFORM"], "threatEntryTypes": ["URL"], "threatEntries": [{"url": url}]}}
    try:
        r = httpx.post("https://safebrowsing.googleapis.com/v4/threatMatches:find", params={"key": key}, json=body, timeout=12)
        if r.status_code in (400, 403):
            return {"status": "bad_key", "message": "Google Safe Browsing did not accept this key (is the API enabled for it?)."}
        r.raise_for_status()
        matches = r.json().get("matches") or []
        return {"status": "ok", "listed": bool(matches),
                "threats": sorted({m.get("threatType", "") for m in matches})}
    except httpx.HTTPError as exc:
        return {"status": "error", "message": f"Google Safe Browsing could not be reached ({type(exc).__name__})."}


@router.post("/api/rakshak/url-reputation")
def url_reputation(req: RepReq, x_virustotal_key: Optional[str] = Header(default=None),
                   x_safebrowsing_key: Optional[str] = Header(default=None)):
    url = _norm(req.url)
    vt, gsb = (x_virustotal_key or "").strip()[:200], (x_safebrowsing_key or "").strip()[:200]
    if not vt and not gsb:
        raise HTTPException(400, "Add your own VirusTotal or Google Safe Browsing key to check reputation.")
    out = {"url": url}
    if vt:
        out["virustotal"] = _virustotal(url, vt, req.submit)
    if gsb:
        out["safe_browsing"] = _safe_browsing(url, gsb)
    bad = (out.get("virustotal", {}).get("malicious", 0) > 0) or out.get("safe_browsing", {}).get("listed")
    out["summary"] = ("Listed as dangerous by a reputation service. Do not open it." if bad else
                      "Not listed as dangerous by the services checked. New scam links are often not listed yet, so still be careful.")
    return out
