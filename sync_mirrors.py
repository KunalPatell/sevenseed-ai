"""Synchronize branded marketing sites into their canonical route aliases.

The deployment workflow calls this command before copying sites into the
runtime static directory. Only top-level marketing assets are synchronized so
venture-specific tool pages in either route directory remain untouched.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil


REPO_ROOT = Path(__file__).resolve().parent
SITES_ROOT = REPO_ROOT / "sites"
MIRROR_PAIRS = (
    ("decode-forest-pharmacy", "pharmacy"),
    ("breakdown-factor", "breakdown"),
    ("comonk", "comonk-ai"),
    ("avp-charitable-trust", "trust"),
)
MARKETING_SHELL_FILES = ("index.html", "style.css", "app.js")


def different(source: Path, target: Path) -> bool:
    return not target.is_file() or source.read_bytes() != target.read_bytes()


def synchronize(check_only: bool = False) -> tuple[int, list[str]]:
    changed = 0
    messages: list[str] = []
    for source_name, target_name in MIRROR_PAIRS:
        source_dir = SITES_ROOT / source_name
        target_dir = SITES_ROOT / target_name
        if not source_dir.is_dir():
            raise FileNotFoundError(f"Missing mirror source: {source_dir}")
        if not check_only:
            target_dir.mkdir(parents=True, exist_ok=True)

        for filename in MARKETING_SHELL_FILES:
            source = source_dir / filename
            if not source.is_file():
                raise FileNotFoundError(f"Missing marketing shell file: {source}")
            target = target_dir / source.name
            if not different(source, target):
                continue
            changed += 1
            messages.append(f"{source.relative_to(REPO_ROOT)} -> {target.relative_to(REPO_ROOT)}")
            if not check_only:
                shutil.copy2(source, target)
    return changed, messages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report mirror drift without changing files.",
    )
    args = parser.parse_args()

    changed, messages = synchronize(check_only=args.check)
    if args.check and changed:
        print(f"Mirror check failed with {changed} differing files.")
        for message in messages:
            print(f"  - {message}")
        return 1

    if changed:
        print(f"Synchronized {changed} marketing mirror files.")
        for message in messages:
            print(f"  - {message}")
    else:
        print("Marketing mirror files are already synchronized.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
