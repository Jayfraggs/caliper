"""Bounded, symlink-safe, read-only project file index (L4)."""

from __future__ import annotations

import json
import os
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

IGNORE_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "target",
        "build",
        "dist",
        "__pycache__",
        ".tox",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        ".caliper",
    }
)

_XML_UNSAFE_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


class UnsafeFileError(Exception):
    """Raised when a file is a symlink, oversized, or contains unsafe XML constructs."""


class FileIndex:
    """Read-only, bounded directory index that never follows symlinks."""

    def __init__(
        self,
        root: Path,
        *,
        max_depth: int = 8,
        max_files: int = 5000,
        max_file_bytes: int = 524_288,
    ) -> None:
        self.root = root.resolve()
        self.max_depth = max_depth
        self.max_files = max_files
        self.max_file_bytes = max_file_bytes
        self.files: list[str] = []
        self.truncated = False
        self.truncation_reasons: list[str] = []
        self.skipped_symlinks: list[str] = []
        self._scan()

    def _scan(self) -> None:
        if not self.root.is_dir():
            return
        visited_dirs: set[tuple[int, int]] = set()
        queue: list[tuple[Path, int]] = [(self.root, 0)]
        depth_hit = False

        while queue:
            cur_dir, depth = queue.pop(0)
            try:
                st = cur_dir.stat(follow_symlinks=False)
            except OSError:
                continue
            dir_key = (st.st_dev, st.st_ino)
            if dir_key in visited_dirs:
                continue
            visited_dirs.add(dir_key)

            try:
                entries = sorted(os.scandir(cur_dir), key=lambda e: e.name)
            except OSError:
                continue

            for entry in entries:
                rel = (Path(entry.path).relative_to(self.root)).as_posix()
                if entry.is_symlink():
                    self.skipped_symlinks.append(rel)
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if entry.name in IGNORE_DIRS:
                        continue
                    if depth + 1 > self.max_depth:
                        depth_hit = True
                        continue
                    queue.append((Path(entry.path), depth + 1))
                elif entry.is_file(follow_symlinks=False):
                    if len(self.files) >= self.max_files:
                        self.truncated = True
                        if not any("max_files" in r for r in self.truncation_reasons):
                            self.truncation_reasons.append(
                                f"max_files cap ({self.max_files}) reached"
                            )
                        return
                    self.files.append(rel)

        if depth_hit:
            self.truncated = True
            self.truncation_reasons.append(f"max_depth cap ({self.max_depth}) reached")

    def files_under(self, subroot_rel: str) -> list[str]:
        if subroot_rel in ("", "."):
            return list(self.files)
        prefix = subroot_rel.rstrip("/") + "/"
        return [f[len(prefix) :] for f in self.files if f.startswith(prefix)]

    def abs_path(self, rel: str) -> Path:
        candidate = self.root / rel
        if candidate.is_symlink():
            raise UnsafeFileError(f"Refusing to read symlinked file: {rel}")
        return candidate

    def read_text(self, rel: str) -> str | None:
        p = self.abs_path(rel)
        if not p.is_file():
            return None
        try:
            if p.stat(follow_symlinks=False).st_size > self.max_file_bytes:
                return None
            return p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

    def parse_toml(self, rel: str) -> dict[str, Any] | None:
        txt = self.read_text(rel)
        if txt is None:
            return None
        try:
            data = tomllib.loads(txt)
            return data if isinstance(data, dict) else None
        except tomllib.TOMLDecodeError:
            return None

    def parse_json(self, rel: str) -> dict[str, Any] | None:
        txt = self.read_text(rel)
        if txt is None:
            return None
        try:
            data = json.loads(txt)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def parse_yaml(self, rel: str) -> dict[str, Any] | None:
        txt = self.read_text(rel)
        if txt is None:
            return None
        try:
            data = yaml.safe_load(txt)
            return data if isinstance(data, dict) else None
        except yaml.YAMLError:
            return None

    def parse_xml_safe(self, rel: str) -> ET.Element | None:
        """Parse XML after rejecting DOCTYPE and ENTITY declarations."""
        txt = self.read_text(rel)
        if txt is None:
            return None
        if _XML_UNSAFE_RE.search(txt):
            raise UnsafeFileError(f"Rejected XML with DOCTYPE/ENTITY declaration: {rel}")
        try:
            return ET.fromstring(txt)
        except ET.ParseError:
            return None
