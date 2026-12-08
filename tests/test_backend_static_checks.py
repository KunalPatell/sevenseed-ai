"""Static checks that catch two bugs which only showed up as 500s in production.

1. A function-level ``from module import name`` where ``name`` no longer
   exists (the AVPU tutor chat failed on every request this way).
2. A request model defined twice in a module that uses
   ``from __future__ import annotations``: FastAPI resolves the annotation
   lazily, so the *later* class silently replaces the earlier one for every
   endpoint, and those endpoints crash or reject valid input.
"""
import ast
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps")
BACKENDS = sorted(glob.glob(os.path.join(ROOT, "*", "backend"))) + [os.path.join(ROOT, "comonk-ai")]


def _py_files(base):
    for f in glob.glob(os.path.join(base, "**", "*.py"), recursive=True):
        if any(part in f for part in ("tests", "venv", "site-packages", "node_modules")):
            continue
        yield f


def _parse(f):
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            return ast.parse(fh.read())
    except SyntaxError:
        return None


def _module_file(base, mod):
    p = os.path.join(base, *mod.split("."))
    for c in (p + ".py", os.path.join(p, "__init__.py")):
        if os.path.exists(c):
            return c
    return None


_names_cache = {}


def _defined_names(f):
    if f not in _names_cache:
        names = set()
        tree = _parse(f)
        for n in ast.walk(tree) if tree else ():
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(n.name)
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                names.add(n.id)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    names.add("*" if a.name == "*" else (a.asname or a.name).split(".")[0])
        _names_cache[f] = names
    return _names_cache[f]


def test_local_imports_name_things_that_exist():
    missing = []
    for base in BACKENDS:
        for f in _py_files(base):
            tree = _parse(f)
            for n in ast.walk(tree) if tree else ():
                if not (isinstance(n, ast.ImportFrom) and n.module and n.level == 0):
                    continue
                target = _module_file(base, n.module) or _module_file(os.path.dirname(f), n.module)
                if not target:
                    continue
                names = _defined_names(target)
                if "*" in names:
                    continue
                for a in n.names:
                    if a.name != "*" and a.name not in names and not _module_file(base, f"{n.module}.{a.name}"):
                        missing.append(f"{os.path.relpath(f, ROOT)}:{n.lineno} from {n.module} import {a.name}")
    assert not missing, "imports of names that do not exist:\n" + "\n".join(missing)


def test_no_shadowed_classes_under_lazy_annotations():
    dupes = []
    for base in BACKENDS:
        for f in _py_files(base):
            with open(f, encoding="utf-8", errors="replace") as fh:
                src = fh.read()
            if "from __future__ import annotations" not in src[:5000]:
                continue
            seen = {}
            for m in re.finditer(r"(?m)^class (\w+)\(", src):
                seen.setdefault(m.group(1), []).append(src.count("\n", 0, m.start()) + 1)
            for name, lines in seen.items():
                if len(lines) < 2:
                    continue
                bodies = set()
                for ln in lines:
                    seg = src.splitlines()[ln - 1:ln + 6]
                    bodies.add("\n".join(seg[1:]).split("\n\n")[0].strip())
                if len(bodies) > 1:  # identical re-definitions are harmless
                    dupes.append(f"{os.path.relpath(f, ROOT)}: class {name} at lines {lines}")
    assert not dupes, "classes defined twice with different fields:\n" + "\n".join(dupes)
