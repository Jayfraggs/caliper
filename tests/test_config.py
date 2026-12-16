"""Tests for configuration loading, strict validation, and migrations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from caliper.config import (
    CaliperConfig,
    ConfigError,
    ConfigMigrationError,
    MigrationRegistry,
    load_config,
    render_config_yaml,
)


def test_valid_default_config_round_trip(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(render_config_yaml(CaliperConfig()), encoding="utf-8")
    loaded = load_config(cfg_path)
    assert loaded.schema_version == "1.2"
    assert loaded.safety.autonomy == "guarded"


def test_unknown_key_fails_with_file_and_key_path(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "schema_version: '1.2'\nsafety:\n  autonomy: guarded\n  typo_key: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError) as exc:
        load_config(cfg_path)
    msg = str(exc.value)
    assert str(cfg_path) in msg
    assert "safety.typo_key" in msg


def test_non_guarded_autonomy_rejected(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "schema_version: '1.2'\nsafety:\n  autonomy: full\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="safety.autonomy"):
        load_config(cfg_path)


def test_newer_schema_version_rejected(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text("schema_version: '9.9'\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="newer than supported"):
        load_config(cfg_path)


def test_synthetic_migration_preserves_unknown_fields_and_creates_backup(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    backup_dir = tmp_path / "backups"
    original = {
        "schema_version": "1.0",
        "project": {"name": "demo"},
        "custom_extra": {"keep": 42},
    }
    cfg_path.write_text(yaml.safe_dump(original), encoding="utf-8")

    reg = MigrationRegistry()

    def m_1_0_to_1_1(d: dict[str, Any]) -> dict[str, Any]:
        d["benchmarking"] = {"warmup_iterations": 5}
        return d

    def m_1_1_to_1_2(d: dict[str, Any]) -> dict[str, Any]:
        d["profiling"] = {"default_mode": "auto"}
        return d

    reg.register("1.0", "1.1", m_1_0_to_1_1)
    reg.register("1.1", "1.2", m_1_1_to_1_2)

    # Dry run leaves file untouched and creates no backup
    migrated_dry, applied_dry, bkp_dry = reg.migrate_file(cfg_path, backup_dir, "1.2", dry_run=True)
    assert applied_dry == ["1.0->1.1", "1.1->1.2"]
    assert bkp_dry is None
    assert yaml.safe_load(cfg_path.read_text(encoding="utf-8"))["schema_version"] == "1.0"
    assert not backup_dir.exists()

    # Real run backs up and preserves unknown fields
    migrated, applied, bkp = reg.migrate_file(cfg_path, backup_dir, "1.2")
    assert applied == ["1.0->1.1", "1.1->1.2"]
    assert bkp is not None and bkp.is_file()
    assert migrated["custom_extra"] == {"keep": 42}
    assert migrated["profiling"] == {"default_mode": "auto"}

    # Idempotent re-run
    _, applied_again, bkp_again = reg.migrate_file(cfg_path, backup_dir, "1.2")
    assert applied_again == []
    assert bkp_again is None

    # Downgrade refused
    with pytest.raises(ConfigMigrationError, match="downgrade"):
        reg.migrate_file(cfg_path, backup_dir, "1.0")


def test_migration_failure_midway_leaves_original_untouched(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    backup_dir = tmp_path / "backups"
    raw_text = "schema_version: '1.0'\nproject:\n  name: demo\n"
    cfg_path.write_text(raw_text, encoding="utf-8")

    reg = MigrationRegistry()
    reg.register("1.0", "1.1", lambda d: {**d, "step1": True})

    def _fail(_: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("mid-migration failure")

    reg.register("1.1", "1.2", _fail)

    with pytest.raises(RuntimeError, match="mid-migration failure"):
        reg.migrate_file(cfg_path, backup_dir, "1.2")

    assert cfg_path.read_text(encoding="utf-8") == raw_text
    assert not backup_dir.exists()
