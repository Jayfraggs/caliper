"""Atomic JSON and append-only JSONL storage under `.caliper/`."""

from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path
from typing import Any

from caliper.storage.locking import FileLock, _is_pid_alive

SUPPORTED_RECORD_SCHEMA = (1, 0)

CALIPER_SUBDIRS = (
    "benchmarks/definitions",
    "benchmarks/raw",
    "benchmarks/summaries",
    "profiles",
    "baselines",
    "regressions",
    "experiments",
    "history",
    "reports",
    "cache",
    "backups",
    "database",
)

GITIGNORE_TEMPLATE = """# Caliper local data (.caliper/.gitignore)
# Raw samples, profiles, caches, locks, and optional SQLite index stay local by default.
# You may choose to commit: config.yaml, project.json, budgets.yaml,
# benchmarks/definitions/, selected baselines/, and experiment summaries.

benchmarks/raw/
profiles/
cache/
database/
backups/
*.lock
*.tmp.*
"""


class StorageError(Exception):
    """Base error for storage failures."""


class StorageExistsError(StorageError):
    """Raised when an exclusive-create record already exists."""


class StorageCorruptError(StorageError):
    """Raised when stored JSON/JSONL cannot be parsed."""


class UnsupportedSchemaError(StorageError):
    """Raised when a record's schema_version is newer than supported."""


def _parse_schema(version: str) -> tuple[int, int]:
    parts = version.split(".")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        raise StorageCorruptError(f"Invalid schema_version {version!r}.")
    return int(parts[0]), int(parts[1])


def _replace_with_retry(src: Path, dst: Path) -> None:
    """Atomically replace *dst* with *src*, retrying boundedly on Windows PermissionError."""
    delays = (0.01, 0.02, 0.05, 0.1)
    for attempt in range(len(delays) + 1):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt >= len(delays):
                raise
            time.sleep(delays[attempt])


class JsonStorage:
    """Local-first JSON/JSONL storage manager for `.caliper/`."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._cleaned_orphans = False

    def _cleanup_orphans(self) -> None:
        if self._cleaned_orphans or not self.root.exists():
            self._cleaned_orphans = True
            return
        cutoff = time.time() - 60.0
        for orphan in self.root.rglob("*.tmp.*"):
            try:
                if not orphan.is_file():
                    continue
                parts = orphan.name.split(".tmp.")
                pid_str = parts[-1].split(".")[0] if len(parts) >= 2 else ""
                if pid_str.isdigit():
                    if _is_pid_alive(int(pid_str)):
                        continue
                elif orphan.stat().st_mtime >= cutoff:
                    continue
                orphan.unlink(missing_ok=True)
            except OSError:
                continue
        self._cleaned_orphans = True

    def ensure_layout(self) -> list[Path]:
        """Create `.caliper/` directory tree and `.gitignore` if missing."""
        created: list[Path] = []
        if not self.root.exists():
            self.root.mkdir(parents=True, exist_ok=True)
            created.append(self.root)
        self._cleanup_orphans()
        for rel in CALIPER_SUBDIRS:
            sub = self.root / rel
            if not sub.exists():
                sub.mkdir(parents=True, exist_ok=True)
                created.append(sub)
        gi = self.root / ".gitignore"
        if not gi.exists():
            gi.write_text(GITIGNORE_TEMPLATE, encoding="utf-8", newline="\n")
            created.append(gi)
        return created

    def write_json_atomic(
        self,
        path: Path,
        data: dict[str, Any],
        *,
        sort_keys: bool = True,
    ) -> None:
        """Atomically write JSON (temp file + flush + fsync + os.replace)."""
        self._cleanup_orphans()
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2, sort_keys=sort_keys, ensure_ascii=False) + "\n"
        tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}.{secrets.token_hex(4)}")
        try:
            with tmp.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            _replace_with_retry(tmp, path)
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)

    def create_exclusive_json(
        self,
        path: Path,
        data: dict[str, Any],
        *,
        sort_keys: bool = True,
    ) -> None:
        """Write JSON using exclusive create (`x` mode); never overwrites existing records."""
        self._cleanup_orphans()
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2, sort_keys=sort_keys, ensure_ascii=False) + "\n"
        try:
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
        except FileExistsError as exc:
            raise StorageExistsError(f"Refusing to overwrite existing record: {path}") from exc

    def read_json(self, path: Path) -> dict[str, Any]:
        """Read and validate JSON record and its schema_version."""
        self._cleanup_orphans()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise StorageCorruptError(f"Invalid UTF-8 in {path}: {exc}") from exc
        except OSError as exc:
            raise StorageError(f"Cannot read {path}: {exc}") from exc
        try:
            loaded = json.loads(text)
        except json.JSONDecodeError as exc:
            raise StorageCorruptError(f"Corrupt JSON in {path}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise StorageCorruptError(f"Corrupt JSON in {path}: expected object.")

        schema_ver = loaded.get("schema_version")
        if isinstance(schema_ver, str):
            parsed = _parse_schema(schema_ver)
            if parsed > SUPPORTED_RECORD_SCHEMA:
                supported = f"{SUPPORTED_RECORD_SCHEMA[0]}.{SUPPORTED_RECORD_SCHEMA[1]}"
                raise UnsupportedSchemaError(
                    f"{path} uses schema_version {schema_ver!r}, newer than supported {supported}."
                )
        return loaded

    def append_jsonl(
        self,
        path: Path,
        record: dict[str, Any],
        *,
        timeout_seconds: float = 10.0,
    ) -> None:
        """Append a single JSONL record under an advisory FileLock."""
        self._cleanup_orphans()
        path.parent.mkdir(parents=True, exist_ok=True)
        line = (json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n").encode(
            "utf-8"
        )
        lock_path = path.with_name(f"{path.name}.lock")
        with FileLock(lock_path, timeout_seconds=timeout_seconds):
            fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o666)
            try:
                os.write(fd, line)
                os.fsync(fd)
            finally:
                os.close(fd)

    def read_jsonl(self, path: Path) -> tuple[list[dict[str, Any]], list[str]]:
        """Read JSONL records, tolerating and reporting one truncated trailing line."""
        self._cleanup_orphans()
        if not path.exists():
            return [], []
        try:
            raw_lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        except UnicodeDecodeError as exc:
            raise StorageCorruptError(f"Invalid UTF-8 in {path}: {exc}") from exc
        except OSError as exc:
            raise StorageError(f"Cannot read {path}: {exc}") from exc

        records: list[dict[str, Any]] = []
        warnings: list[str] = []
        total = len(raw_lines)
        for idx, raw_line in enumerate(raw_lines, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError as exc:
                if idx == total:
                    warnings.append(f"{path}:{idx}: ignored truncated trailing JSONL line ({exc})")
                    break
                raise StorageCorruptError(f"Corrupt JSONL at {path}:{idx}: {exc}") from exc
            if not isinstance(obj, dict):
                raise StorageCorruptError(f"Corrupt JSONL at {path}:{idx}: expected object.")
            records.append(obj)
        return records, warnings

    def validate_store(self) -> list[str]:
        """Validate all JSON and JSONL files in `.caliper/`; returns list of issues."""
        self._cleanup_orphans()
        issues: list[str] = []
        if not self.root.is_dir():
            return [f"Storage directory missing: {self.root}"]

        for p in sorted(self.root.rglob("*.json")):
            try:
                self.read_json(p)
            except StorageError as exc:
                issues.append(str(exc))

        for p in sorted(self.root.rglob("*.jsonl")):
            try:
                _, warnings = self.read_jsonl(p)
                issues.extend(warnings)
            except StorageError as exc:
                issues.append(str(exc))
        return issues
