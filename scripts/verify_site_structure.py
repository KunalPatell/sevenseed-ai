"""Validate Sevenseed website structure and generated-artifact ownership."""

from __future__ import annotations

import copy
import hashlib
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_STATIC = REPO_ROOT / "apps" / "sevenseed" / "backend" / "static"
SITES = REPO_ROOT / "sites"
HOMEPAGES = (
    Path("index.html"),
    Path("sevenseed/index.html"),
    Path("avpu/index.html"),
    Path("avp-emart/index.html"),
    Path("comonk/index.html"),
    Path("comonk-ai/index.html"),
    Path("breakdown/index.html"),
    Path("breakdown-factor/index.html"),
    Path("pharmacy/index.html"),
    Path("decode-forest-pharmacy/index.html"),
    Path("trust/index.html"),
    Path("avp-charitable-trust/index.html"),
    Path("rakshak-ai/index.html"),
    Path("sevenforce/index.html"),
)
DEPLOYABLE_SUFFIXES = {
    ".html",
    ".js",
    ".css",
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".ico",
    ".json",
}


class StructureParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: Counter[str] = Counter()
        self.ids: Counter[str] = Counter()
        self.lang = ""
        self.title = ""
        self.description = ""
        self.stylesheets: set[str] = set()
        self.skip_target = ""
        self.dummy_socials: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        self.tags[tag] += 1
        if values.get("id"):
            self.ids[values["id"]] += 1
        if tag == "html":
            self.lang = values.get("lang", "")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and values.get("name", "").lower() == "description":
            self.description = values.get("content", "").strip()
        elif tag == "link" and "stylesheet" in values.get("rel", "").split():
            href = values.get("href")
            if href:
                self.stylesheets.add(href)
        elif tag == "a":
            classes = values.get("class", "").split()
            if "skip-link" in classes:
                self.skip_target = values.get("href", "")
            if (
                values.get("href") == "#"
                and values.get("aria-label") in {"LinkedIn", "Instagram", "Facebook"}
            ):
                self.dummy_socials.append(values["aria-label"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def audit_html(label: str, html: str) -> list[str]:
    parser = StructureParser()
    parser.feed(html)
    errors: list[str] = []

    required_singletons = ("h1", "main", "nav", "footer")
    for tag in required_singletons:
        if parser.tags[tag] != 1:
            errors.append(f"{label}: expected one {tag} element, found {parser.tags[tag]}")
    if parser.lang != "en":
        errors.append(f"{label}: html language must be en")
    if not parser.title.strip():
        errors.append(f"{label}: missing document title")
    if not parser.description:
        errors.append(f"{label}: missing meta description")
    if parser.skip_target != "#main-content":
        errors.append(f"{label}: skip link must target #main-content")
    if parser.ids["main-content"] != 1:
        errors.append(f"{label}: main-content ID must appear once")
    if parser.ids["cmdkOverlay"] != 1:
        errors.append(f"{label}: tool finder dialog must appear once")
    if "/site-shell.css" not in parser.stylesheets:
        errors.append(f"{label}: missing shared site-shell stylesheet")
    if "/tool-finder.css" not in parser.stylesheets:
        errors.append(f"{label}: missing shared tool-finder stylesheet")
    if parser.dummy_socials:
        errors.append(f"{label}: empty social links remain for {', '.join(parser.dummy_socials)}")
    duplicates = sorted(item for item, count in parser.ids.items() if count > 1)
    if duplicates:
        errors.append(f"{label}: duplicate IDs {', '.join(duplicates)}")
    return errors


def audit_homepages() -> tuple[list[str], int]:
    errors: list[str] = []
    checked = 0
    for root in (RUNTIME_STATIC, SITES):
        for relative in HOMEPAGES:
            path = root / relative
            if not path.is_file():
                errors.append(f"{path.relative_to(REPO_ROOT)}: missing homepage")
                continue
            errors.extend(
                audit_html(
                    str(path.relative_to(REPO_ROOT)),
                    path.read_text(encoding="utf-8"),
                )
            )
            checked += 1
    return errors, checked


def audit_generated_templates() -> tuple[list[str], int]:
    sys.path.insert(0, str(REPO_ROOT))
    import generate_sites

    errors: list[str] = []
    checked = 0
    for original in generate_sites.COMPANIES:
        company = copy.deepcopy(original)
        company.update(generate_sites.EXTRA.get(company["slug"], {}))
        errors.extend(
            audit_html(
                f"generate_sites.py:{company['slug']}",
                generate_sites.render_html(company),
            )
        )
        checked += 1
    return errors, checked


def audit_mirror() -> tuple[list[str], int]:
    errors: list[str] = []
    checked = 0
    for source in SITES.rglob("*"):
        if not source.is_file() or source.suffix.lower() not in DEPLOYABLE_SUFFIXES:
            continue
        relative = source.relative_to(SITES)
        if "_next" in relative.parts:
            continue
        target = RUNTIME_STATIC / relative
        if not target.is_file():
            errors.append(f"mirror target missing: {relative}")
            continue
        checked += 1
        if digest(source) != digest(target):
            errors.append(f"mirror drift: {relative}")
    return errors, checked


def audit_deployment_files() -> list[str]:
    errors: list[str] = []
    root_dockerfile = REPO_ROOT / "Dockerfile"
    app_dockerfile = REPO_ROOT / "apps" / "sevenseed" / "Dockerfile"
    def docker_instructions(path: Path) -> list[str]:
        return [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]

    if docker_instructions(root_dockerfile) != docker_instructions(app_dockerfile):
        errors.append("Dockerfile drift: root and apps/sevenseed instructions differ")
    for name in ("site-shell.css", "tool-finder.css", "tool-finder.js"):
        if digest(SITES / name) != digest(RUNTIME_STATIC / name):
            errors.append(f"shared asset drift: {name}")
    return errors


def main() -> int:
    errors: list[str] = []
    homepage_errors, homepage_count = audit_homepages()
    template_errors, template_count = audit_generated_templates()
    mirror_errors, mirror_count = audit_mirror()
    errors.extend(homepage_errors)
    errors.extend(template_errors)
    errors.extend(mirror_errors)
    errors.extend(audit_deployment_files())

    if errors:
        print("Sevenseed structure verification failed.")
        for error in errors:
            print(f"  - {error}")
        return 1

    print(
        "Sevenseed structure verification passed "
        f"for {homepage_count} homepage artifacts, "
        f"{template_count} generated templates, and "
        f"{mirror_count} mirrored deployable files."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
