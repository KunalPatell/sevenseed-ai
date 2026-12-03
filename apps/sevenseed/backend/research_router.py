"""Research assistant: real web sources, then an answer that cites only those sources.

Search runs with the visitor's own key when given (Brave Search or Tavily, sent
per request, never stored); without a key it searches Wikipedia, which needs none.
For web results the server reads the top pages (public addresses only, size and
time limited) and the AI answers strictly from that text with [n] citations,
or says the sources are not enough. Without an AI key the sources are returned
on their own.
"""
from __future__ import annotations

import html as _html
import ipaddress
import re
import socket
from typing import List, Optional
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

router = APIRouter(tags=["research"])
UA = {"User-Agent": "Sevenseed-Research/1.0 (+https://sevenseed.onrender.com)"}
MAX_PAGE_BYTES = 400_000


class ResearchReq(BaseModel):
    query: str
    max_sources: int = 5
    lang: str = "en"


def _public(url: str) -> bool:
    try:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            return False
        for info in socket.getaddrinfo(p.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except Exception:
        return False


def _text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header|form)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", _html.unescape(raw)).strip()


def _read_page(url: str) -> str:
    if not _public(url):
        return ""
    try:
        with httpx.stream("GET", url, headers=UA, timeout=7, follow_redirects=False) as r:
            if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
                return ""
            buf = b""
            for chunk in r.iter_bytes():
                buf += chunk
                if len(buf) > MAX_PAGE_BYTES:
                    break
        return _text(buf.decode("utf-8", "replace"))[:6000]
    except Exception:
        return ""


def _wikipedia(q: str, n: int, lang: str) -> List[dict]:
    lang = lang if re.fullmatch(r"[a-z]{2,3}", lang or "") else "en"
    api = f"https://{lang}.wikipedia.org/w/api.php"
    s = httpx.get(api, params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": n},
                  headers=UA, timeout=8).json()
    titles = [h["title"] for h in s.get("query", {}).get("search", [])]
    if not titles:
        return []
    e = httpx.get(api, params={"action": "query", "prop": "extracts", "explaintext": 1, "exintro": 1, "exlimit": n,
                               "titles": "|".join(titles), "format": "json", "redirects": 1}, headers=UA, timeout=8).json()
    pages = {p.get("title"): p.get("extract", "") for p in e.get("query", {}).get("pages", {}).values()}
    return [{"title": t, "url": f"https://{lang}.wikipedia.org/wiki/{t.replace(' ', '_')}", "text": (pages.get(t) or "")[:4000]}
            for t in titles if pages.get(t)]


def _brave(q: str, n: int, key: str) -> List[dict]:
    r = httpx.get("https://api.search.brave.com/res/v1/web/search", params={"q": q, "count": n},
                  headers={"X-Subscription-Token": key, "Accept": "application/json"}, timeout=10)
    if r.status_code in (401, 403, 422):
        raise HTTPException(400, "Brave Search did not accept this key.")
    r.raise_for_status()
    return [{"title": x.get("title", ""), "url": x.get("url", ""), "text": _text(x.get("description", ""))}
            for x in (r.json().get("web", {}).get("results") or [])[:n]]


def _tavily(q: str, n: int, key: str) -> List[dict]:
    r = httpx.post("https://api.tavily.com/search", json={"api_key": key, "query": q, "max_results": n}, timeout=15)
    if r.status_code in (401, 403):
        raise HTTPException(400, "Tavily did not accept this key.")
    r.raise_for_status()
    return [{"title": x.get("title", ""), "url": x.get("url", ""), "text": (x.get("content") or "")[:4000]}
            for x in (r.json().get("results") or [])[:n]]


@router.post("/api/research")
def research(req: ResearchReq, request: Request, x_brave_key: Optional[str] = Header(default=None),
             x_tavily_key: Optional[str] = Header(default=None)):
    q = " ".join((req.query or "").split())[:300]
    if len(q) < 3:
        raise HTTPException(400, "Ask a question.")
    n = max(2, min(int(req.max_sources or 5), 8))
    try:
        from app.ratelimit import check_rate_limit
        check_rate_limit(request, bucket="research", limit=40, window_s=3600)
    except HTTPException:
        raise
    except Exception:
        pass
    brave, tavily = (x_brave_key or "").strip()[:200], (x_tavily_key or "").strip()[:200]
    try:
        if brave:
            engine, sources = "Brave Search (your key)", _brave(q, n, brave)
            for s in sources[:4]:  # snippets are short; read the pages themselves
                page = _read_page(s["url"])
                if len(page) > len(s["text"]):
                    s["text"] = page
        elif tavily:
            engine, sources = "Tavily (your key)", _tavily(q, n, tavily)
        else:
            engine, sources = "Wikipedia", _wikipedia(q, n, req.lang)
    except HTTPException:
        raise
    except Exception as exc:
        return {"status": "unavailable", "message": f"The search service could not be reached ({type(exc).__name__}).", "sources": []}
    sources = [s for s in sources if s.get("url") and s.get("text")]
    for i, s in enumerate(sources, 1):
        s["n"] = i
    out = {"status": "ok", "query": q, "engine": engine,
           "sources": [{"n": s["n"], "title": s["title"], "url": s["url"], "snippet": s["text"][:300]} for s in sources]}
    if not sources:
        out.update(answer="", ai="none", message="No sources found. Try different words" + ("" if brave or tavily else ", or add a web search key") + ".")
        return out
    from llm_gateway import try_complete
    numbered = "\n\n".join(f"[{s['n']}] {s['title']} ({s['url']})\n{s['text'][:2200]}" for s in sources)
    res = try_complete(request, [
        {"role": "system", "content": "You answer questions using ONLY the numbered sources given. Cite every claim with its "
         "source number like [2]. If the sources do not answer the question, say exactly what is missing. Do not use outside "
         "knowledge. Be concise: a direct answer first, then key details as short bullet points."},
        {"role": "user", "content": f"Question: {q}\n\nSources:\n{numbered}"}], temperature=0.2, max_tokens=900)
    if res and res.get("text"):
        text = res["text"].strip()
        cited = sorted({int(m) for m in re.findall(r"\[(\d+)\]", text) if 0 < int(m) <= len(sources)})
        out.update(answer=text, ai=res.get("provider", "ai"), cited=cited)
    else:
        out.update(answer="", ai="none", message="No AI key is available right now, so here are the sources to read yourself. Add your own key on the AI keys page for written answers.")
    return out
