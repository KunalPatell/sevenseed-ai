# -*- coding: utf-8 -*-
"""
Python Code Interpreter / Sandboxed Executor module.
Allows AVPU students to execute Python snippets and view stdout/stderr/results.
"""
from __future__ import annotations
import sys
import subprocess
import tempfile
import os
import time

def execute_python_code(code: str, timeout: float = 5.0) -> dict:
    """Run a student snippet through the shared sandbox (AST checks + isolated,
    time-limited child process). The old keyword blocklist was trivially bypassed
    and the child inherited every server secret in the environment."""
    from . import safe_exec
    code = code or ""
    if not code.strip():
        return {"success": False, "error": "No code provided to execute."}
    start = time.perf_counter()
    r = safe_exec.run(code, [], timeout=timeout)
    elapsed = round(time.perf_counter() - start, 4)
    if r["violation"] or r["load_error"]:
        return {"success": False, "error": r["violation"] or r["load_error"],
                "stdout": r["stdout"], "execution_time_sec": elapsed}
    return {"success": True, "stdout": r["stdout"], "stderr": "", "exit_code": 0, "execution_time_sec": elapsed}
