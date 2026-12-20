"""Monorepo and multi-root discovery (L4)."""

from __future__ import annotations

import re
from pathlib import Path

from caliper.detection.file_index import FileIndex

ROOT_MANIFESTS = frozenset(
    {
        "pyproject.toml",
        "Cargo.toml",
        "package.json",
        "go.mod",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "CMakeLists.txt",
        "global.json",
        "Makefile",
        "requirements.txt",
        "setup.py",
        "tsconfig.json",
    }
)

ROOT_MANIFEST_SUFFIXES = (".csproj", ".fsproj", ".sln")


def _is_root_manifest(name: str) -> bool:
    return name in ROOT_MANIFESTS or name.endswith(ROOT_MANIFEST_SUFFIXES)


def _expand_workspace_patterns(index: FileIndex, patterns: list[str]) -> list[str]:
    roots: list[str] = []
    all_dirs = {Path(f).parent.as_posix() for f in index.files if "/" in f}
    for pat in patterns:
        clean = pat.strip().rstrip("/")
        if not clean or clean.startswith("!"):
            continue
        if clean.endswith("/*"):
            prefix = clean[:-2]
            for d in sorted(all_dirs):
                if d.startswith(prefix + "/") and d.count("/") == prefix.count("/") + 1:
                    roots.append(d)
        elif clean in all_dirs:
            roots.append(clean)
    return roots


def discover_roots(index: FileIndex) -> list[str]:
    """Return discovered project roots ('.' plus any workspace or nested manifest roots)."""
    roots: list[str] = ["."]
    seen = {"."}

    def _add(r: str) -> None:
        norm = r.strip("./") or "."
        if norm not in seen:
            seen.add(norm)
            roots.append(norm)

    if "Cargo.toml" in index.files:
        cargo = index.parse_toml("Cargo.toml")
        if cargo and isinstance(cargo.get("workspace"), dict):
            members = cargo["workspace"].get("members", [])
            if isinstance(members, list):
                for r in _expand_workspace_patterns(index, [str(m) for m in members]):
                    _add(r)

    if "package.json" in index.files:
        pkg = index.parse_json("package.json")
        if pkg:
            ws = pkg.get("workspaces")
            pats: list[str] = []
            if isinstance(ws, list):
                pats = [str(x) for x in ws]
            elif isinstance(ws, dict) and isinstance(ws.get("packages"), list):
                pats = [str(x) for x in ws["packages"]]
            for r in _expand_workspace_patterns(index, pats):
                _add(r)

    if "pyproject.toml" in index.files:
        pyp = index.parse_toml("pyproject.toml")
        if pyp and isinstance(pyp.get("tool"), dict):
            uv_ws = pyp["tool"].get("uv", {}).get("workspace", {})
            if isinstance(uv_ws, dict) and isinstance(uv_ws.get("members"), list):
                for r in _expand_workspace_patterns(index, [str(m) for m in uv_ws["members"]]):
                    _add(r)

    if "go.work" in index.files:
        txt = index.read_text("go.work") or ""
        for m in re.finditer(r"^\s*\./(\S+)", txt, re.M):
            _add(m.group(1))

    # Also discover nested manifest directories up to depth 3
    for rel in index.files:
        p = Path(rel)
        if not (_is_root_manifest(p.name) and 2 <= len(p.parts) <= 4):
            continue
        if p.name == "requirements.txt" and "docs" in p.parts[:-1]:
            continue
        if p.name == "tsconfig.json" and "src" in p.parts[:-1]:
            continue
        _add(p.parent.as_posix())

    return roots
