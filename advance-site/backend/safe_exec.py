"""Run untrusted Python snippets (code labs, spec verification) safely.

Two independent layers:

1. AST allow-check before anything runs: only ``import math``; no attribute whose
   name starts with ``_`` (closes the ``().__class__.__base__.__subclasses__()``
   escape), no dunder names or dunder strings, no introspection builtins.
2. Execution in a separate, throwaway Python process (``python -I``) with a wall
   clock timeout and, on POSIX, CPU / memory / file-size limits. Even if layer 1
   were bypassed, the snippet cannot hang or read the web server's memory.

``run(code, tests)`` executes ``code`` once, then each test statement in the same
namespace, and reports per-test pass/fail. ``print`` output is captured.
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional

MAX_SOURCE_CHARS = 12000
MAX_TESTS = 20
DEFAULT_TIMEOUT_S = 5.0

ALLOWED_IMPORTS = {"math"}
BLOCKED_NAMES = {
    "__import__", "eval", "exec", "compile", "open", "input", "breakpoint",
    "globals", "locals", "vars", "dir", "getattr", "setattr", "delattr",
    "__builtins__", "memoryview", "type", "object", "super", "help", "exit", "quit",
    "classmethod", "staticmethod", "property", "id",
}
_INTROSPECTION_PREFIXES = ("gi_", "cr_", "ag_", "f_", "tb_", "co_")
_INTROSPECTION_ATTRS = {"mro", "with_traceback", "format_map", "func_globals", "func_code"}


def check(source: str) -> Optional[str]:
    """Return a human-readable violation, or None if the snippet may run.
    Raises SyntaxError for code that does not parse."""
    if len(source) > MAX_SOURCE_CHARS:
        return f"Code exceeds the {MAX_SOURCE_CHARS:,}-character sandbox limit."
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in ALLOWED_IMPORTS:
                    return f"Blocked import '{alias.name}'. Only 'math' is allowed."
        elif isinstance(node, ast.ImportFrom):
            if node.module not in ALLOWED_IMPORTS or node.level:
                return f"Blocked import from '{node.module}'. Only 'math' is allowed."
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                return f"Blocked access to private attribute '{node.attr}'."
            # Frame / code / traceback introspection reaches the real builtins
            # without any underscore (e.g. generator.gi_frame.f_back.f_globals).
            if node.attr.startswith(_INTROSPECTION_PREFIXES) or node.attr in _INTROSPECTION_ATTRS:
                return f"Blocked introspection attribute '{node.attr}'."
        elif isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES or node.id.startswith("__"):
                return f"Blocked identifier '{node.id}'."
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if "__" in node.value:
                return "Blocked string containing '__'."
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            return "global/nonlocal statements are not allowed."
    return None


# Runs inside the child process. Reads {"code", "tests"} JSON on stdin and writes
# one JSON result line on stdout.
_CHILD = r'''
import json, sys, math, io
try:
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
except Exception:
    pass
req = json.loads(sys.stdin.read())
out = io.StringIO()
real_stdout = sys.stdout
def _print(*a, **k):
    k.pop("file", None)
    print(*a, file=out, **k)
def _imp(name, globals=None, locals=None, fromlist=(), level=0):
    if name == "math" and not level:
        return math
    raise ImportError("Only 'math' can be imported.")
B = {n: __builtins__[n] if isinstance(__builtins__, dict) else getattr(__builtins__, n) for n in (
    "len", "range", "min", "max", "sum", "abs", "round", "sorted", "reversed", "enumerate",
    "zip", "map", "filter", "any", "all", "list", "dict", "set", "frozenset", "tuple", "str",
    "int", "float", "bool", "isinstance", "repr", "divmod", "pow", "chr", "ord", "hash",
    "iter", "next", "slice", "bin", "hex", "oct", "format",
    "Exception", "ValueError", "TypeError", "KeyError", "IndexError", "AssertionError",
    "ZeroDivisionError", "StopIteration", "ArithmeticError", "RuntimeError", "NameError")}
B["print"] = _print
B["__import__"] = _imp
env = {"__builtins__": B, "math": math, "__name__": "__sandbox__"}
res = {"load_error": None, "results": []}
try:
    exec(compile(req["code"], "<snippet>", "exec"), env, env)
except BaseException as e:
    res["load_error"] = f"{type(e).__name__}: {e}"
if res["load_error"] is None:
    for i, t in enumerate(req["tests"], 1):
        try:
            exec(compile(t, f"<test-{i}>", "exec"), env, env)
            res["results"].append({"passed": True, "detail": "Assertion passed"})
        except BaseException as e:
            res["results"].append({"passed": False, "detail": f"{type(e).__name__}: {e}"})
res["stdout"] = out.getvalue()[:4000]
real_stdout.write(json.dumps(res))
'''


def run(code: str, tests: Optional[List[str]] = None, timeout: float = DEFAULT_TIMEOUT_S) -> Dict[str, Any]:
    """Check and execute a snippet. Result keys: ok, syntax_ok, violation,
    load_error, timed_out, results [{passed, detail}], stdout."""
    tests = [t for t in (tests or [])[:MAX_TESTS] if t and t.strip()]
    base: Dict[str, Any] = {"ok": False, "syntax_ok": True, "violation": None, "load_error": None,
                            "timed_out": False, "results": [], "stdout": ""}
    for label, src in [("code", code)] + [(f"test {i}", t) for i, t in enumerate(tests, 1)]:
        try:
            v = check(src)
        except SyntaxError as exc:
            base.update(syntax_ok=False, violation=f"SyntaxError in {label} line {exc.lineno}: {exc.msg}")
            return base
        if v:
            base["violation"] = v if label == "code" else f"{label}: {v}"
            return base
    try:
        with tempfile.TemporaryDirectory() as cwd:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _CHILD],
                input=json.dumps({"code": code, "tests": tests}),
                capture_output=True, text=True, timeout=timeout, cwd=cwd,
                env={"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")},
            )
    except subprocess.TimeoutExpired:
        base.update(timed_out=True, load_error=f"Timed out after {timeout:g}s (infinite loop?)")
        return base
    try:
        child = json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:
        base["load_error"] = "Sandbox process stopped unexpectedly (memory or CPU limit?)."
        return base
    base.update(load_error=child.get("load_error"), results=child.get("results", []), stdout=child.get("stdout", ""))
    base["ok"] = base["load_error"] is None and all(r["passed"] for r in base["results"])
    return base
