"""X3 Suite S-A: CLI surface conformance against docs/cli-reference.md (F3, F14)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper

ROOT = Path(__file__).resolve().parents[3]
CLI_REF = ROOT / "docs" / "cli-reference.md"

_SEMVER_RE = re.compile(
    r"caliper\s+v?(\d+\.\d+\.\d+(?:(?:a|b|rc)\d+|-[0-9A-Za-z.-]+)?)", re.IGNORECASE
)
_CMD_SECTION_RE = re.compile(r"^###\s+`caliper\s+([a-z][a-z0-9-]*)`", re.MULTILINE)
_COMPOUND_CMD_RE = re.compile(
    r"^###\s+`caliper\s+([a-z]+)`\s*&\s*`caliper\s+([a-z]+)", re.MULTILINE
)
_HELP_CMD_RE = re.compile(r"^\s*[│|]\s+([a-z][a-z0-9-]*)\s{2,}", re.MULTILINE)


def _documented_top_level_commands() -> set[str]:
    text = CLI_REF.read_text(encoding="utf-8")
    cmds = set(_CMD_SECTION_RE.findall(text))
    for a, b in _COMPOUND_CMD_RE.findall(text):
        cmds.add(a)
        cmds.add(b)
    return cmds


_HELP_PLAIN_CMD_RE = re.compile(r"^\s{2,}([a-z][a-z0-9-]*)(?:\s{2,}|$)")
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _help_commands(stdout: str) -> set[str]:
    cmds: set[str] = set()
    in_rich = False
    in_plain = False
    for line in _ANSI_RE.sub("", stdout).splitlines():
        if "Commands" in line and any(ch in line for ch in ("╭", "─", "+", "\ufffd")):
            in_rich = True
            in_plain = False
            continue
        if in_rich and ("╰" in line or "───" in line or line.strip().startswith(("+", "└"))):
            in_rich = False
            continue
        if line.strip() == "Commands:":
            in_plain = True
            in_rich = False
            continue
        if in_plain and line and not line.startswith(" "):
            in_plain = False
            continue
        if in_rich:
            m = _HELP_CMD_RE.match(line)
            if m:
                cmds.add(m.group(1))
        elif in_plain:
            m = _HELP_PLAIN_CMD_RE.match(line)
            if m:
                cmds.add(m.group(1))
    return cmds


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3", "F14")
def test_cli_top_level_matches_docs(tmp_path: Path) -> None:
    res = run_caliper(["--help"], cwd=tmp_path, parse_json=False)
    assert res.exit_code == 0, res.combined
    live = _help_commands(res.stdout)
    docs = _documented_top_level_commands()
    assert live == docs, (
        f"Mismatch: in_help_only={sorted(live - docs)} in_docs_only={sorted(docs - live)}"
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3", "F14")
def test_all_commands_help_exit_zero_and_unknown_option_exit_two(tmp_path: Path) -> None:
    top = run_caliper(["--help"], cwd=tmp_path, parse_json=False)
    assert top.exit_code == 0
    cmds = sorted(_help_commands(top.stdout))
    assert cmds, "No commands parsed from caliper --help"
    for cmd in cmds:
        h = run_caliper([cmd, "--help"], cwd=tmp_path, parse_json=False)
        assert h.exit_code == 0, f"`caliper {cmd} --help` failed: {h.combined}"
        subcmds = _help_commands(h.stdout)
        for sub in sorted(subcmds):
            sh = run_caliper([cmd, sub, "--help"], cwd=tmp_path, parse_json=False)
            assert sh.exit_code == 0, f"`caliper {cmd} {sub} --help` failed: {sh.combined}"
    bad = run_caliper(["--definitely-not-a-caliper-option"], cwd=tmp_path, parse_json=False)
    assert bad.exit_code == 2, (
        f"Expected exit 2 for unknown option, got {bad.exit_code}: {bad.combined}"
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3")
def test_cli_version_format(tmp_path: Path) -> None:
    res = run_caliper(["--version"], cwd=tmp_path, parse_json=False)
    assert res.exit_code == 0, res.combined
    assert _SEMVER_RE.search(res.stdout), f"Unexpected --version output: {res.stdout!r}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3", "F14")
def test_json_envelope_schema_names(tmp_path: Path) -> None:
    init_res = run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path)
    assert init_res.exit_code == 0, init_res.combined
    assert init_res.data is not None and init_res.data.get("schema", "").startswith("caliper.")

    checks = [
        (["--project", str(tmp_path), "doctor", "--json"], "caliper."),
        (["--project", str(tmp_path), "inspect", "--json"], "caliper.inspect/1"),
        (["--project", str(tmp_path), "integrations", "--json"], "caliper."),
        (["--project", str(tmp_path), "status", "--json"], "caliper.status/1"),
        (["--project", str(tmp_path), "history", "runs", "--json"], "caliper.history/1"),
        (["--project", str(tmp_path), "skill", "list", "--json"], "caliper."),
        (["--project", str(tmp_path), "validate", "--json"], "caliper."),
    ]
    for argv, expected_prefix in checks:
        r = run_caliper(argv, cwd=tmp_path)
        assert r.data is not None, f"Non-JSON output for {argv}: {r.stdout!r}"
        schema = str(r.data.get("schema", ""))
        assert schema.startswith(expected_prefix), (
            f"{argv}: schema={schema!r}, expected prefix {expected_prefix!r}"
        )
