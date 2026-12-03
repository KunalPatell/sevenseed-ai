# -*- coding: utf-8 -*-
"""POST /api/_jobs/run: where the Sevenseed hub runs Sevenforce's background jobs.

Only the hub can call it. The hub's proxy refuses /_jobs paths from browsers,
and every call must carry an HMAC of its body made with SEVENSEED_INTERNAL_SECRET.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter()


def _handlers() -> dict:
    from whatsapp import JOB_HANDLERS
    from brain_triggers import JOB_HANDLERS as BRAIN_JOBS
    return {**JOB_HANDLERS, **BRAIN_JOBS}


@router.post("/api/_jobs/run")
async def run_job(request: Request):
    body = await request.body()
    try:
        from sevenseed_common import jobs
    except Exception:
        return JSONResponse({"ok": False, "error": "background jobs are not available"}, status_code=503)
    if not jobs.verify_body(body, request.headers.get(jobs.JOB_HEADER)):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    job = json.loads(body)
    handler = _handlers().get(job.get("kind"))
    if not handler:
        return JSONResponse({"ok": False, "error": f"unknown job kind {job.get('kind')!r}"}, status_code=400)
    from starlette.concurrency import run_in_threadpool
    try:
        return await run_in_threadpool(handler, job)
    except Exception as exc:  # the hub records it and retries with backoff
        return JSONResponse({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, status_code=500)
