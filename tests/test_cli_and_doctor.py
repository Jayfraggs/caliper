"""Tests for the Caliper CLI and doctor diagnostics."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from typer.testing import CliRunner

from caliper import __version__
from caliper.cli import CLI_JSON_SCHEMA, app
from caliper.models import ExitCode

runner = CliRunner()


def test_cli_version_and_help() -> None:
    res_ver = runner.invoke(app, ["--version"])
    assert res_ver.exit_code == 0
    assert __version__ in res_ver.stdout

    res_help = runner.invoke(app, ["--help"])
    assert res_help.exit_code == 0
    for cmd in ("init", "validate", "doctor"):
        assert cmd in res_help.stdout


def test_cli_init_dry_run_force_and_validate(tmp_path: Path) -> None:
    # Dry-run creates nothing
    res_dry = runner.invoke(app, ["--project", str(tmp_path), "init", "--dry-run", "--json"])
    assert res_dry.exit_code == 0
    data_dry = json.loads(res_dry.stdout)
    assert data_dry["schema"] == CLI_JSON_SCHEMA
    assert data_dry["dry_run"] is True
    assert not (tmp_path / ".caliper").exists()

    # Real init
    res_init = runner.invoke(app, ["--project", str(tmp_path), "init", "--json"])
    assert res_init.exit_code == 0
    assert (tmp_path / ".caliper" / "config.yaml").is_file()
    assert (tmp_path / ".caliper" / "project.json").is_file()
    assert (tmp_path / ".caliper" / ".gitignore").is_file()

    # Re-init without --force fails with exit code 2
    res_dup = runner.invoke(app, ["--project", str(tmp_path), "init"])
    assert res_dup.exit_code == int(ExitCode.INVALID_ARGS_OR_CONFIG)

    # Re-init with --force backs up and succeeds
    res_force = runner.invoke(app, ["--project", str(tmp_path), "init", "--force", "--json"])
    assert res_force.exit_code == 0
    assert json.loads(res_force.stdout)["backup"] is not None

    # Validate passes
    res_val = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert res_val.exit_code == 0
    assert json.loads(res_val.stdout)["ok"] is True

    # Corrupt data -> exit code 5
    (tmp_path / ".caliper" / "project.json").write_text("{broken", encoding="utf-8")
    res_bad_data = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert res_bad_data.exit_code == int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE)

    # Corrupt config -> exit code 2
    (tmp_path / ".caliper" / "config.yaml").write_text(
        "schema_version: '1.0'\nbad: 1\n", encoding="utf-8"
    )
    res_bad_cfg = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert res_bad_cfg.exit_code == int(ExitCode.INVALID_ARGS_OR_CONFIG)


def test_cli_doctor_json(tmp_path: Path) -> None:
    res = runner.invoke(app, ["--project", str(tmp_path), "doctor", "--json"])
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    assert payload["schema"] == CLI_JSON_SCHEMA
    assert payload["ok"] is True
    assert payload["environment"]["python_version"]


def test_console_script_subprocess(tmp_path: Path) -> None:
    exe = shutil.which("caliper")
    cmd = [exe, "--version"] if exe else [sys.executable, "-m", "caliper", "--version"]
    proc = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True, check=False)
    assert proc.returncode == 0
    assert __version__ in proc.stdout
