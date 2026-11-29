"""Regression coverage for website landmarks and generated-file parity."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_site_structure_quality_gate() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "scripts/verify_site_structure.py"],
        cwd=repo_root,
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
