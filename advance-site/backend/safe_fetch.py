"""Fetch a visitor-supplied URL without letting it reach internal networks (SSRF).

Checking only the first URL is not enough: a public page can answer with a
redirect to 169.254.169.254, localhost or a private service. ``fetch`` follows
redirects itself and re-checks every hop's resolved addresses, only connects to
globally routable IPs, and caps how much of the body it reads.
"""
from __future__ import annotations

import ipaddress
import socket
from typing import Dict, Optional
from urllib.parse import urljoin, urlparse

import requests

MAX_REDIRECTS = 5
MAX_BYTES = 2_000_000


class UnsafeURL(ValueError):
    """The URL (or a redirect target) is not a public http(s) address."""


def _ip_is_public(raw: str) -> bool:
    ip = ipaddress.ip_address(raw.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def check_url(url: str) -> str:
    """Return the normalised URL, or raise UnsafeURL."""
    u = urlparse((url or "").strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise UnsafeURL("Use a public http(s) URL.")
    host = u.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise UnsafeURL("That address is not a public website.")
    try:
        infos = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80))
    except socket.gaierror:
        raise UnsafeURL("Could not resolve that website.")
    if not infos or not all(_ip_is_public(i[4][0]) for i in infos):
        raise UnsafeURL("That address is not a public website.")
    return u.geturl()


def fetch(url: str, *, headers: Optional[Dict[str, str]] = None, timeout: float = 10,
          max_redirects: int = MAX_REDIRECTS, max_bytes: int = MAX_BYTES) -> requests.Response:
    """GET a public URL, validating every redirect hop. Raises UnsafeURL or a
    requests exception. ``resp.url`` is the final URL; the body is capped."""
    current = check_url(url)
    for _ in range(max_redirects + 1):
        resp = requests.get(current, headers=headers or {}, timeout=timeout,
                            allow_redirects=False, stream=True)
        location = resp.headers.get("location")
        if resp.status_code in (301, 302, 303, 307, 308) and location:
            resp.close()
            current = check_url(urljoin(current, location))
            continue
        try:
            resp._content = resp.raw.read(max_bytes, decode_content=True) or b""
        finally:
            resp.close()
        resp.url = current
        return resp
    raise UnsafeURL(f"Too many redirects (more than {max_redirects}).")


def post_json(url: str, payload, *, timeout: float = 10, max_bytes: int = 500) -> requests.Response:
    """POST JSON to a public URL (webhooks). Redirects are not followed, so the
    request only ever goes to the address that passed the check."""
    target = check_url(url)
    resp = requests.post(target, json=payload, timeout=timeout, allow_redirects=False, stream=True)
    try:
        resp._content = resp.raw.read(max_bytes, decode_content=True) or b""
    finally:
        resp.close()
    return resp
