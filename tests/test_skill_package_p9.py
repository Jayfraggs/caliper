"""Tests for P9: skill package validation, CLI command existence, compatibility, and installer."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from typer.testing import CliRunner

from caliper.cli import app

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_ROOT = REPO_ROOT / "skills" / "caliper"
runner = CliRunner()


def _is_compatible_doctor_payload(payload: dict[str, object]) -> tuple[bool, str]:
    """Mirror the compatibility detection logic documented in skills/caliper/compatibility.md."""
    ver = payload.get("toolkit_version")
    cfg_schema = payload.get("config_schema")
    if not isinstance(ver, str):
        return False, "missing toolkit_version (pre-2.0.0rc1)"
    if cfg_schema != "1.5":
        return False, f"incompatible config_schema={cfg_schema!r}, expected '1.5'"
    if not ver.startswith("2."):
        return False, f"incompatible toolkit_version={ver!r}, expected >=2.0.0rc1,<3.0.0"
    return True, f"compatible ({ver}, config={cfg_schema})"


def test_skill_package_validator_passes() -> None:
    res = subprocess.run(
        [sys.executable, "-B", str(SKILL_ROOT / "tests" / "validate_package.py")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stdout + res.stderr


def test_skill_cli_commands_exist_in_help_tree() -> None:
    """Every `caliper <cmd>` invocation in skills/caliper/**/*.md must exist in live CLI."""
    help_res = runner.invoke(app, ["--help"])
    assert help_res.exit_code == 0
    top_commands = set(re.findall(r"^\s*│\s+([a-z][a-z0-9-]+)\s+", help_res.stdout, re.M))
    # Fallback regex if box drawing varies
    for cmd in (
        "init",
        "inspect",
        "integrations",
        "benchmark",
        "baseline",
        "profile",
        "compare",
        "regression",
        "optimise",
        "history",
        "report",
        "validate",
        "doctor",
    ):
        assert cmd in help_res.stdout
        top_commands.add(cmd)

    cmd_re = re.compile(r"`caliper\s+([a-z][a-z0-9-]+)(?:\s+([a-z][a-z0-9-]+))?")
    sub_help_cache: dict[str, str] = {}

    for md_file in SKILL_ROOT.rglob("*.md"):
        text = md_file.read_text(encoding="utf-8")
        for m in cmd_re.finditer(text):
            cmd = m.group(1)
            sub = m.group(2)
            assert cmd in top_commands, (
                f"{md_file.relative_to(REPO_ROOT)}: unknown command `caliper {cmd}`"
            )
            if sub and cmd in ("benchmark", "baseline", "optimise", "history"):
                if cmd not in sub_help_cache:
                    sr = runner.invoke(app, [cmd, "--help"])
                    assert sr.exit_code == 0
                    sub_help_cache[cmd] = sr.stdout
                assert sub in sub_help_cache[cmd], (
                    f"{md_file.relative_to(REPO_ROOT)}: unknown subcommand `caliper {cmd} {sub}`"
                )


def test_doctor_json_compatibility_detection() -> None:
    res = runner.invoke(app, ["doctor", "--json"])
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    ok, _ = _is_compatible_doctor_payload(payload)
    assert ok is True

    # Simulated old (pre-2.0.0rc1) and future (3.0.0) payloads
    assert _is_compatible_doctor_payload({"schema": "caliper.cli/1", "ok": True})[0] is False
    assert (
        _is_compatible_doctor_payload({"toolkit_version": "3.0.0", "config_schema": "1.5"})[0]
        is False
    )
    assert (
        _is_compatible_doctor_payload({"toolkit_version": "2.0.0rc1", "config_schema": "1.4"})[0]
        is False
    )


def test_install_skill_script_copy_and_link(tmp_path: Path) -> None:
    dest_copy = tmp_path / "copy" / "caliper"
    res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "install_skill.py"), str(dest_copy)],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    assert (dest_copy / "SKILL.md").is_file()

    # Refuses overwrite without --force
    res2 = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "install_skill.py"), str(dest_copy)],
        capture_output=True,
        text=True,
    )
    assert res2.returncode != 0

    dest_link = tmp_path / "link" / "caliper"
    res3 = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "install_skill.py"), "--link", str(dest_link)],
        capture_output=True,
        text=True,
    )
    assert res3.returncode == 0, res3.stderr
    assert dest_link.is_symlink()
