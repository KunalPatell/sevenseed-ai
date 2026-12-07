"""The code sandbox must stop known escapes and runaway snippets."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "hub_safe_exec", Path(__file__).resolve().parents[1] / "apps/sevenseed/backend/safe_exec.py")
safe_exec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(safe_exec)

ESCAPES = [
    "import os\nos.system('echo hi')",
    "__import__('os').getcwd()",
    "x = ().__class__.__base__.__subclasses__()",
    "g = (i for i in ())\nfr = g.gi_frame.f_back",
    "b = getattr(len, 'x')",
    "s = '__' + 'class__'",
    "t = type(1)",
    "from os import path",
    "open('x.txt', 'w')",
    "def f():\n    global q\n",
    "try:\n    1/0\nexcept Exception as e:\n    tb = e.with_traceback(None)",
]


def test_known_escapes_are_rejected_before_running():
    for src in ESCAPES:
        r = safe_exec.run(src)
        assert r["violation"], src
        assert r["ok"] is False


def test_escape_inside_a_test_line_is_rejected_too():
    r = safe_exec.run("x = 1", ["assert ().__class__ is tuple"])
    assert r["violation"] and r["violation"].startswith("test 1")


def test_infinite_loop_times_out():
    r = safe_exec.run("while True:\n    pass", timeout=2)
    assert r["timed_out"] and r["ok"] is False


def test_normal_code_math_and_print_work():
    r = safe_exec.run("import math\ndef area(r):\n    return math.pi * r * r\nprint('hi')",
                      ["assert round(area(1), 2) == 3.14", "assert area(0) == 1"])
    assert r["violation"] is None and r["load_error"] is None
    assert [x["passed"] for x in r["results"]] == [True, False]
    assert r["stdout"].strip() == "hi"

