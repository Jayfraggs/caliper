"""Config schema migration framework (D-16)."""

from __future__ import annotations

import copy
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from caliper.utils import utc_now

MigrationFn = Callable[[dict[str, Any]], dict[str, Any]]


class ConfigMigrationError(Exception):
    """Raised when configuration migration cannot proceed."""


def _parse_version(version: str) -> tuple[int, ...]:
    parts = version.split(".")
    if len(parts) < 2 or not all(p.isdigit() for p in parts):
        raise ConfigMigrationError(f"Invalid schema_version {version!r}; expected 'MAJOR.MINOR'.")
    return tuple(int(p) for p in parts)


@dataclass(frozen=True)
class MigrationStep:
    from_version: str
    to_version: str
    fn: MigrationFn


class MigrationRegistry:
    """Ordered registry of raw-dict config migrations."""

    def __init__(self) -> None:
        self._steps: list[MigrationStep] = []

    def register(self, from_version: str, to_version: str, fn: MigrationFn) -> None:
        if _parse_version(to_version) <= _parse_version(from_version):
            raise ValueError(f"Migration must advance version: {from_version} -> {to_version}")
        self._steps.append(MigrationStep(from_version, to_version, fn))

    def plan(self, current: str, target: str) -> list[MigrationStep]:
        cur_t = _parse_version(current)
        tgt_t = _parse_version(target)
        if cur_t == tgt_t:
            return []
        if cur_t > tgt_t:
            raise ConfigMigrationError(f"Refusing to downgrade config from {current} to {target}.")

        steps: list[MigrationStep] = []
        cursor = current
        while _parse_version(cursor) < tgt_t:
            matches = [s for s in self._steps if s.from_version == cursor]
            if not matches:
                raise ConfigMigrationError(f"No migration path from {cursor} to {target}.")
            step = matches[0]
            steps.append(step)
            cursor = step.to_version
        return steps

    def migrate_dict(
        self, raw: dict[str, Any], target_version: str
    ) -> tuple[dict[str, Any], list[str]]:
        current = str(raw.get("schema_version", ""))
        if not current:
            raise ConfigMigrationError("Missing schema_version in config.")
        steps = self.plan(current, target_version)
        if not steps:
            return copy.deepcopy(raw), []

        data = copy.deepcopy(raw)
        applied: list[str] = []
        for step in steps:
            data = step.fn(data)
            data["schema_version"] = step.to_version
            applied.append(f"{step.from_version}->{step.to_version}")
        return data, applied

    def migrate_file(
        self,
        config_path: Path,
        backup_dir: Path,
        target_version: str,
        *,
        dry_run: bool = False,
    ) -> tuple[dict[str, Any], list[str], Path | None]:
        raw_text = config_path.read_text(encoding="utf-8")
        loaded = yaml.safe_load(raw_text)
        if not isinstance(loaded, dict):
            raise ConfigMigrationError(f"{config_path}: expected a YAML mapping.")

        migrated, applied = self.migrate_dict(loaded, target_version)
        if not applied or dry_run:
            return migrated, applied, None

        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = utc_now().strftime("%Y%m%dT%H%M%SZ")
        backup_path = backup_dir / f"{stamp}-{config_path.name}"
        shutil.copy2(config_path, backup_path)

        tmp_path = config_path.with_name(f".{config_path.name}.tmp.{os.getpid()}")
        try:
            rendered = yaml.safe_dump(migrated, sort_keys=False, allow_unicode=True)
            with tmp_path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(rendered)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, config_path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

        return migrated, applied, backup_path


def _migrate_1_0_to_1_1(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate config schema 1.0 -> 1.1 without discarding unknown keys."""
    storage = raw.setdefault("storage", {})
    if isinstance(storage, dict):
        storage.setdefault("retain_raw_data", True)
    safety = raw.setdefault("safety", {})
    if isinstance(safety, dict):
        safety.setdefault("max_parallel_benchmarks", 1)
    raw.setdefault(
        "benchmarking",
        {
            "warmup_iterations": 5,
            "measurement_iterations": 30,
            "minimum_samples": 20,
            "timeout_seconds": 300,
            "save_raw_samples": True,
            "extra_env_vars": [],
            "reliability": {"max_cv_warning": 0.25},
        },
    )
    return raw


def _migrate_1_1_to_1_2(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate config schema 1.1 -> 1.2 without discarding unknown keys."""
    raw.setdefault(
        "profiling",
        {
            "default_mode": "auto",
            "timeout_seconds": 600,
            "preserve_original_output": True,
        },
    )
    return raw


def _migrate_1_2_to_1_3(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate config schema 1.2 -> 1.3 without discarding unknown keys."""
    raw.setdefault(
        "analysis",
        {
            "confidence_level": 0.95,
            "minimum_samples": 20,
            "flag_high_variance": True,
        },
    )
    raw.setdefault(
        "regression",
        {
            "default_policy": "warning",
            "compare_environment": True,
            "require_correctness_tests": True,
        },
    )
    return raw


def _migrate_1_3_to_1_4(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate config schema 1.3 -> 1.4 without discarding unknown keys."""
    raw.setdefault(
        "optimisation",
        {
            "execution_mode": "guided",
            "require_baseline": True,
            "require_correctness_tests": True,
            "auto_revert_failed_changes": False,
        },
    )
    return raw


def _migrate_1_4_to_1_5(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate config schema 1.4 -> 1.5 without discarding unknown keys."""
    storage = raw.setdefault("storage", {})
    if isinstance(storage, dict):
        storage.setdefault("sqlite_index", False)
        storage.setdefault(
            "retention",
            {
                "raw_data_days": 90,
                "reports_days": 90,
                "profiles_days": 90,
                "cache_days": 30,
            },
        )
    raw.setdefault(
        "reporting",
        {
            "formats": ["markdown", "json"],
            "output_directory": ".caliper/reports",
        },
    )
    return raw


def _migrate_1_5_to_1_6(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate config schema 1.5 -> 1.6 without discarding unknown keys."""
    raw.setdefault(
        "mcp",
        {
            "allow_run": False,
            "allow_profile": False,
            "max_output_bytes": 65536,
            "tool_timeout_seconds": 120,
        },
    )
    return raw


def _migrate_1_6_to_1_7(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate config schema 1.6 -> 1.7 without discarding unknown keys."""
    safety = raw.setdefault("safety", {})
    if isinstance(safety, dict):
        safety.setdefault("load_test_allowed_hosts", [])
        safety.setdefault("load_test_max_duration_seconds", 60)
        safety.setdefault("load_test_max_virtual_users", 50)
        safety.setdefault("load_test_max_request_rate", 500)
    return raw


DEFAULT_MIGRATIONS = MigrationRegistry()
DEFAULT_MIGRATIONS.register("1.0", "1.1", _migrate_1_0_to_1_1)
DEFAULT_MIGRATIONS.register("1.1", "1.2", _migrate_1_1_to_1_2)
DEFAULT_MIGRATIONS.register("1.2", "1.3", _migrate_1_2_to_1_3)
DEFAULT_MIGRATIONS.register("1.3", "1.4", _migrate_1_3_to_1_4)
DEFAULT_MIGRATIONS.register("1.4", "1.5", _migrate_1_4_to_1_5)
DEFAULT_MIGRATIONS.register("1.5", "1.6", _migrate_1_5_to_1_6)
DEFAULT_MIGRATIONS.register("1.6", "1.7", _migrate_1_6_to_1_7)
