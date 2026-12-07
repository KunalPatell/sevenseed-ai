"""The idle reaper must not kill a child that a request is still waiting on."""
import asyncio
import importlib.util
import time
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "hub_child_processes", Path(__file__).resolve().parents[1] / "apps/sevenseed/backend/child_processes.py")
cp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cp)


class _Proc:
    def poll(self):
        return None


def _one_reaper_pass(monkeypatch):
    calls = {"n": 0}

    async def sleep_once(_):
        calls["n"] += 1
        if calls["n"] > 1:
            raise asyncio.CancelledError

    monkeypatch.setattr(cp.asyncio, "sleep", sleep_once)
    try:
        asyncio.run(cp._reap_idle_children())
    except asyncio.CancelledError:
        pass


def test_child_with_request_in_flight_is_not_reaped(monkeypatch):
    stopped = []
    monkeypatch.setattr(cp, "_stop", lambda p: stopped.append(p))
    monkeypatch.setattr(cp, "_procs", {"sevenforce": _Proc(), "avpu": _Proc()})
    old = time.monotonic() - cp.IDLE_TIMEOUT_SECONDS - 30
    monkeypatch.setattr(cp, "_last_used", {"sevenforce": old, "avpu": old})
    monkeypatch.setattr(cp, "_inflight", {"sevenforce": 1})
    monkeypatch.setattr(cp, "_locks", {p: asyncio.Lock() for p in cp.CHILDREN})
    _one_reaper_pass(monkeypatch)
    assert stopped == ["avpu"]  # booting sevenforce survives; idle avpu is reaped


def test_proxy_marks_the_child_busy_until_the_response(monkeypatch):
    seen = {}

    async def fake_inner(request, prefix, tail):
        seen["during"] = cp._inflight.get(prefix)
        return "resp"

    monkeypatch.setattr(cp, "_proxy_to_child", fake_inner)
    monkeypatch.setattr(cp, "_inflight", {})
    assert asyncio.run(cp.proxy_to_child(None, "sevenforce", "health")) == "resp"
    assert seen["during"] == 1 and cp._inflight["sevenforce"] == 0
