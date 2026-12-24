"""X3 Suite S-C: Configuration validation and schema migrations (F4, F5, Q5)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

from proof.cli_runner import run_caliper

ROOT = Path(__file__).resolve().parents[3]
CONFIG_FIXTURES = ROOT / "fixtures" / "proof" / "configs"


def _init(project: Path) -> Path:
    r = run_caliper(["--project", str(project), "init", "--json"], cwd=project)
    assert r.exit_code == 0, r.combined
    return project / ".caliper" / "config.yaml"


def _write_config(cfg_path: Path, data: dict[str, Any]) -> None:
    cfg_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F4")
def test_init_refuses_overwrite_and_force_creates_backup(tmp_path: Path) -> None:
    cfg = _init(tmp_path)
    original = cfg.read_text(encoding="utf-8")
    r_dup = run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path)
    assert r_dup.exit_code == 2, (
        f"Expected exit 2 on duplicate init: {r_dup.exit_code} {r_dup.combined}"
    )
    assert cfg.read_text(encoding="utf-8") == original

    r_force = run_caliper(["--project", str(tmp_path), "init", "--force", "--json"], cwd=tmp_path)
    assert r_force.exit_code == 0, r_force.combined
    backups = list((tmp_path / ".caliper" / "backups").glob("*config.yaml"))
    assert backups, "Expected backup of existing config.yaml under .caliper/backups/"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F5")
@pytest.mark.parametrize(
    ("section", "key", "bad_value"),
    [
        ("project", "detection", "magic"),
        ("platform", "target", "solaris"),
        ("storage", "backend", "postgres"),
        ("benchmarking", "warmup_iterations", -1),
        ("benchmarking", "measurement_iterations", 0),
        ("benchmarking", "minimum_samples", 0),
        ("benchmarking", "timeout_seconds", 0),
        ("profiling", "default_mode", "flame"),
        ("profiling", "preserve_original_output", False),
        ("analysis", "confidence_level", 1.5),
        ("analysis", "minimum_samples", 1),
        ("regression", "default_policy", "ignore"),
        ("optimisation", "execution_mode", "autonomous"),
        ("optimisation", "auto_revert_failed_changes", True),
        ("safety", "autonomy", "yolo"),
        ("safety", "default_timeout_seconds", 0),
        ("safety", "max_parallel_benchmarks", 0),
        ("safety", "load_test_max_duration_seconds", 0),
        ("safety", "load_test_max_virtual_users", 0),
        ("safety", "load_test_max_request_rate", 0),
    ],
)
def test_invalid_config_values_rejected_exit_2(
    tmp_path: Path, section: str, key: str, bad_value: Any
) -> None:
    cfg_path = _init(tmp_path)
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    data.setdefault(section, {})[key] = bad_value
    _write_config(cfg_path, data)
    res = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert res.exit_code == 2, f"{section}.{key}={bad_value!r}: got {res.exit_code}: {res.combined}"
    assert key in res.combined or section in res.combined, (
        f"Error message did not name {section}.{key}: {res.combined}"
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F5")
def test_unknown_key_missing_file_and_future_schema_rejected(tmp_path: Path) -> None:
    # Unknown key in current schema_version
    cfg_path = _init(tmp_path)
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    data["unexpected_top_level_key"] = True
    _write_config(cfg_path, data)
    r_unk = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_unk.exit_code == 2, f"Unknown key exit={r_unk.exit_code}: {r_unk.combined}"
    assert "unexpected_top_level_key" in r_unk.combined

    # Future / downgrade schema_version (catches SAB-035)
    data.pop("unexpected_top_level_key")
    data["schema_version"] = "9.9"
    _write_config(cfg_path, data)
    r_fut = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_fut.exit_code == 2 and "newer than supported" in r_fut.combined, (
        f"Future schema exit={r_fut.exit_code}: {r_fut.combined}"
    )

    # Empty config file (catches SAB-037)
    cfg_path.write_text("", encoding="utf-8")
    r_empty = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_empty.exit_code == 2 and "empty" in r_empty.combined.lower(), (
        f"Empty config exit={r_empty.exit_code}: {r_empty.combined}"
    )

    # Missing config file
    cfg_path.unlink()
    r_miss = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_miss.exit_code == 2, f"Missing config exit={r_miss.exit_code}: {r_miss.combined}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q5")
@pytest.mark.parametrize("version", ["1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6"])
def test_historical_config_schema_migration_with_backup(tmp_path: Path, version: str) -> None:
    _init(tmp_path)
    cfg_path = tmp_path / ".caliper" / "config.yaml"
    src = CONFIG_FIXTURES / f"v{version.replace('.', '_')}.yaml"
    assert src.is_file(), f"Missing archived config fixture {src}"
    shutil.copy2(src, cfg_path)
    orig_text = cfg_path.read_text(encoding="utf-8")

    # validate stays strictly read-only (decision X3-2)
    r_val_before = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_val_before.exit_code == 2, (
        f"Expected validate exit 2 on legacy config {version}, got {r_val_before.exit_code}"
    )
    assert cfg_path.read_text(encoding="utf-8") == orig_text, "validate mutated config.yaml!"
    assert not list((tmp_path / ".caliper" / "backups").glob("*config.yaml"))

    # migrate --dry-run reports steps without modifying file
    r_dry = run_caliper(
        ["--project", str(tmp_path), "migrate", "--dry-run", "--json"], cwd=tmp_path
    )
    assert r_dry.exit_code == 0 and r_dry.data is not None, r_dry.combined
    assert r_dry.data.get("applied"), f"No migration steps planned for {version}"
    assert cfg_path.read_text(encoding="utf-8") == orig_text

    # explicit migrate upgrades to 1.7 with backup and preserves custom marker
    r_mig = run_caliper(["--project", str(tmp_path), "migrate", "--json"], cwd=tmp_path)
    assert r_mig.exit_code == 0, f"Migrating config {version} failed: {r_mig.combined}"
    migrated = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert str(migrated.get("schema_version")) == "1.7"
    assert migrated.get("x_custom_legacy_marker") == f"keep-me-{version}"
    backups = list((tmp_path / ".caliper" / "backups").glob("*config.yaml"))
    assert backups, f"No backup created when migrating config {version}"

    # Idempotent second migrate
    r_mig2 = run_caliper(["--project", str(tmp_path), "migrate", "--json"], cwd=tmp_path)
    assert r_mig2.exit_code == 0 and r_mig2.data is not None, r_mig2.combined
    assert r_mig2.data.get("applied") == []

    # Fixture carries x_custom_legacy_marker (rejected by strict schema); drop it to validate
    migrated.pop("x_custom_legacy_marker", None)
    _write_config(cfg_path, migrated)
    r_val_after = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_val_after.exit_code == 0, r_val_after.combined
