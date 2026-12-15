#!/usr/bin/env python3
"""Static validation for repository-level documentation and links.

Standard library only. Checks required root files, relative links and anchors
in root *.md and docs/**/*.md, README logo reference, and absence of local
absolute paths. Exits non-zero if any check fails.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_ROOT_FILES = [
    "README.md",
    "LICENSE",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SOURCES-AND-INTEGRATION.md",
    "assets/caliper.jpeg",
    "skills/caliper/SKILL.md",
    "skills/caliper/LICENSE",
]

ABS_PATH_RE = re.compile(r"(/home/|/Users/|/mnt/|[A-Za-z]:\\\\)")
FENCE_RE = re.compile(r"^```.*?^```", re.S | re.M)
LINK_RE = re.compile(r"(?<!\!)\[([^\]]*)\]\(([^)\s]+)\)")
IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
HTML_IMG_RE = re.compile(r'<img[^>]+src="([^"]+)"', re.I)

EXCLUDED_PREFIXES = (
    "docs/caliper-prompt-pack/",
)


def is_excluded(rel: str) -> bool:
    return any(rel.startswith(p) for p in EXCLUDED_PREFIXES)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def slug(heading: str) -> str:
    h = heading.strip().lower().replace("`", "")
    h = re.sub(r"[^\w\s-]", "", h)
    return re.sub(r"\s", "-", h)


def headings(text: str) -> set[str]:
    text = FENCE_RE.sub("", text)
    return {slug(m.group(2)) for m in re.finditer(r"^(#{1,6})\s+(.*?)\s*$", text, re.M)}


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, ok, detail))

    missing = [f for f in REQUIRED_ROOT_FILES if not (ROOT / f).is_file()]
    record("required root files exist", not missing, ", ".join(missing))

    md_files = sorted(
        [p for p in ROOT.glob("*.md") if p.is_file()]
        + [
            p
            for p in (ROOT / "docs").rglob("*.md")
            if p.is_file() and not is_excluded(p.relative_to(ROOT).as_posix())
        ]
    )

    broken: list[str] = []
    abspaths: list[str] = []
    readme_has_logo = False

    for p in md_files:
        rel = p.relative_to(ROOT).as_posix()
        raw = read(p)
        if ABS_PATH_RE.search(raw):
            abspaths.append(rel)

        text = FENCE_RE.sub("", raw)
        targets = (
            [t for _, t in LINK_RE.findall(text)]
            + [t for _, t in IMG_RE.findall(text)]
            + HTML_IMG_RE.findall(text)
        )
        for t in targets:
            if re.match(r"^(https?:|mailto:)", t):
                continue
            path_part, _, anchor = t.partition("#")
            dest = p if path_part == "" else (p.parent / path_part).resolve()
            if p.name == "README.md" and p.parent == ROOT and dest == (ROOT / "assets/caliper.jpeg").resolve():
                readme_has_logo = True
            if not dest.exists():
                broken.append(f"{rel} -> {t}")
                continue
            if anchor and dest.is_file() and dest.suffix == ".md":
                hset = headings(read(dest))
                if slug(anchor) not in hset and anchor not in hset:
                    broken.append(f"{rel} -> {t} (anchor not found)")

    record("all relative links and anchors in root and docs resolve", not broken, "; ".join(broken[:10]))
    record("README references assets/caliper.jpeg", readme_has_logo)
    record("no local absolute paths in root and docs", not abspaths, ", ".join(abspaths))

    width = max(len(n) for n, _, _ in results)
    failed = 0
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}" + (f"  [{detail}]" if detail and not ok else ""))
        failed += not ok

    total = len(results)
    print(f"\n{total - failed}/{total} checks passed. Markdown files checked: {len(md_files)}.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
