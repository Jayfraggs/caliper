"""X3 Suite S-I: Skill package validation, compatibility ordering, and LOG.md honesty (F15, Q7)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper

ROOT = Path(__file__).resolve().parents[3]
SKILL_DIR = ROOT / "skills" / "caliper"
VALIDATOR = SKILL_DIR / "tests" / "validate_package.py"
VERIFICATION_LOG = ROOT / "docs" / "verification" / "LOG.md"

_QUOTED_CMD_RE = re.compile(r"`caliper\s+([a-z][a-z0-9-]*)")


def _parse_pep440_key(ver: str) -> tuple[tuple[int, ...], int, int]:
    """Minimal PEP 440 pre-release ordering key for compatibility check (a < b < rc < final)."""
    m = re.match(r"^(\d+\.\d+\.\d+)(?:(a|b|rc)(\d+))?$", ver.strip())
    assert m, f"Unsupported version format: {ver!r}"
    nums = tuple(int(x) for x in m.group(1).split("."))
    tag = m.group(2)
    tag_num = int(m.group(3)) if m.group(3) else 0
    order = {"a": 0, "b": 1, "rc": 2, None: 3}[tag]
    return (nums, order, tag_num)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F15")
def test_skill_package_validator_passes() -> None:
    proc = subprocess.run(
        [sys.executable, "-B", str(VALIDATOR), str(SKILL_DIR)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"Skill validator failed:\n{proc.stdout}\n{proc.stderr}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F15", "Q7")
def test_skill_quoted_commands_exist_and_manual_fallback_present(tmp_path: Path) -> None:
    h = run_caliper(["--help"], cwd=tmp_path, parse_json=False)
    assert h.exit_code == 0
    clean_stdout = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", h.stdout)
    known = set(re.findall(r"^\s*[│|]\s+([a-z][a-z0-9-]*)\s{2,}", clean_stdout, re.MULTILINE))
    in_plain = False
    for line in clean_stdout.splitlines():
        if line.strip() == "Commands:":
            in_plain = True
            continue
        if in_plain and line and not line.startswith(" "):
            in_plain = False
            continue
        if in_plain:
            m = re.match(r"^\s{2,}([a-z][a-z0-9-]*)(?:\s{2,}|$)", line)
            if m:
                known.add(m.group(1))
    assert known

    workflow_files = sorted((SKILL_DIR / "workflows").glob("*.md"))
    assert workflow_files, "Missing skill workflow markdown files"
    seen_cmds: set[str] = set()
    for wf in workflow_files:
        for cmd in _QUOTED_CMD_RE.findall(wf.read_text(encoding="utf-8")):
            seen_cmds.add(cmd)
            assert cmd in known, f"{wf.name} references unknown CLI command `caliper {cmd}`"
    assert seen_cmds, "No quoted caliper commands found in skills/caliper/workflows/"

    compat = (SKILL_DIR / "compatibility.md").read_text(encoding="utf-8").lower()
    assert "manual" in compat, "compatibility.md must describe manual-mode fallback"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q7")
def test_prerelease_ordering_and_verification_log_honesty() -> None:
    assert _parse_pep440_key("2.0.0a1") < _parse_pep440_key("2.0.0b1")
    assert _parse_pep440_key("2.0.0b1") < _parse_pep440_key("2.0.0rc1")
    assert _parse_pep440_key("2.0.0rc1") < _parse_pep440_key("2.0.0")

    # No adapter may be marked Verified in LOG.md without non-empty transcript/evidence text
    assert VERIFICATION_LOG.is_file()
    for line in VERIFICATION_LOG.read_text(encoding="utf-8").splitlines():
        if line.startswith("|") and "verified" in line.lower() and "awaiting" not in line.lower():
            cols = [c.strip() for c in line.strip("|").split("|")]
            if len(cols) >= 5 and cols[3].strip("` ").lower() == "verified":
                assert len(cols[4]) >= 15, f"Verified row lacks evidence in LOG.md: {line!r}"
