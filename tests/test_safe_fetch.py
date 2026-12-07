"""Visitor-supplied URLs must never reach internal addresses, including via redirects."""
import importlib.util
import io
import socket
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "sf_safe_fetch", Path(__file__).resolve().parents[1] / "apps/sevenforce/backend/safe_fetch.py")
sf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sf)

DNS = {"public.example": "93.184.216.34", "evil.example": "93.184.216.35", "inner.example": "10.0.0.5"}


class _Raw(io.BytesIO):
    def read(self, n=-1, decode_content=False):
        return super().read(n)


class _Resp:
    def __init__(self, status, location=None, body=b""):
        self.status_code = status
        self.headers = {"location": location} if location else {}
        self.raw = _Raw(body)
        self.url = None
        self.encoding = "utf-8"

    def close(self):
        pass


@pytest.fixture
def fake_net(monkeypatch):
    calls = []

    def getaddrinfo(host, port, *a, **k):
        if host in DNS:
            return [(socket.AF_INET, 1, 6, "", (DNS[host], port))]
        try:
            socket.inet_aton(host)
            return [(socket.AF_INET, 1, 6, "", (host, port))]
        except OSError:
            raise socket.gaierror("nx")

    routes = {
        "https://public.example/": _Resp(200, body=b"<title>ok</title>"),
        "https://evil.example/": _Resp(302, location="http://169.254.169.254/latest/meta-data/"),
        "https://evil.example/inner": _Resp(301, location="https://inner.example/admin"),
        "https://public.example/hop": _Resp(302, location="/"),
    }

    def get(url, **kw):
        calls.append(url)
        assert kw.get("allow_redirects") is False
        return routes[url]

    monkeypatch.setattr(sf.socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(sf.requests, "get", get)
    return calls


def test_redirect_to_metadata_ip_is_refused_before_connecting(fake_net):
    with pytest.raises(sf.UnsafeURL):
        sf.fetch("https://evil.example/")
    assert fake_net == ["https://evil.example/"]


def test_redirect_to_private_dns_name_is_refused(fake_net):
    with pytest.raises(sf.UnsafeURL):
        sf.fetch("https://evil.example/inner")
    assert "https://inner.example/admin" not in fake_net


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://localhost/", "http://10.1.2.3/",
                                 "http://169.254.169.254/", "http://[::1]/", "ftp://public.example/",
                                 "http://100.64.0.1/", "http://inner.example/"])
def test_direct_internal_targets_are_refused(fake_net, url):
    with pytest.raises(sf.UnsafeURL):
        sf.check_url(url)


def test_public_page_and_relative_redirect_work(fake_net):
    r = sf.fetch("https://public.example/hop")
    assert r.status_code == 200 and r.url == "https://public.example/"
    assert b"<title>ok</title>" in r._content
