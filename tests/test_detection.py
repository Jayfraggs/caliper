"""Tests for project intelligence, 8 ecosystems, traps, canary, and CLI inspect."""

from __future__ import annotations

import json
import sys
from pathlib import Path, PureWindowsPath

import pytest
from typer.testing import CliRunner

from caliper.cli import INSPECT_JSON_SCHEMA, app
from caliper.detection import (
    DeclaredVsObserved,
    FileIndex,
    inspect_project,
)
from caliper.detection.detectors import FindingCollector
from caliper.detection.models import Confidence, Evidence, FindingCategory

FIXTURES = Path(__file__).resolve().parent / "fixtures"
runner = CliRunner()


@pytest.mark.parametrize(
    ("fixture_name", "expected_eco"),
    [
        ("python_proj", "python"),
        ("rust_proj", "rust"),
        ("js_proj", "javascript"),
        ("ts_proj", "typescript"),
        ("java_proj", "java"),
        ("cpp_proj", "c/c++"),
        ("go_proj", "go"),
        ("dotnet_proj", "dotnet"),
    ],
)
def test_all_eight_ecosystems_detected_with_evidence(fixture_name: str, expected_eco: str) -> None:
    report = inspect_project(FIXTURES / fixture_name)
    assert report.roots
    root = report.roots[0]
    assert expected_eco in root.ecosystems
    assert root.findings
    for finding in root.findings:
        assert finding.evidence, f"Finding {finding.name} missing evidence"


def test_generic_fallback_and_empty_project(tmp_path: Path) -> None:
    rep_generic = inspect_project(FIXTURES / "generic_proj")
    assert rep_generic.roots[0].ecosystems == []
    assert rep_generic.roots[0].note is not None
    assert ".csv" in rep_generic.roots[0].file_census

    rep_empty = inspect_project(tmp_path)
    assert rep_empty.roots[0].ecosystems == []
    assert rep_empty.roots[0].file_census == {}


def test_monorepo_discovers_multiple_roots() -> None:
    report = inspect_project(FIXTURES / "monorepo")
    root_paths = [r.root for r in report.roots]
    assert "." in root_paths
    assert "crates/core" in root_paths
    assert "web" in root_paths


def test_ambiguous_conflicts_and_dedup() -> None:
    report = inspect_project(FIXTURES / "ambiguous")
    root = report.roots[0]
    assert "javascript" in root.ecosystems
    assert "python" in root.ecosystems
    assert any(c.category == "package_manager" for c in root.conflicts)

    # Dedup keyed on (category, name, version): engines.node vs .nvmrc stay distinct
    js_rep = inspect_project(FIXTURES / "js_proj")
    node_runtimes = [
        f
        for f in js_rep.roots[0].findings
        if f.category == FindingCategory.RUNTIME and f.name == "node"
    ]
    assert len(node_runtimes) == 2

    # Same (category, name, version) merges evidence
    col = FindingCollector()
    col.add(
        FindingCategory.TEST_FRAMEWORK,
        "pytest",
        confidence=Confidence.MEDIUM,
        evidence=[Evidence(path="a.toml", ref="k1")],
    )
    col.add(
        FindingCategory.TEST_FRAMEWORK,
        "pytest",
        confidence=Confidence.HIGH,
        evidence=[Evidence(path="b.txt", ref="k2")],
    )
    assert len(col.findings) == 1
    assert len(col.findings[0].evidence) == 2
    assert col.findings[0].confidence == Confidence.HIGH


def test_no_code_execution_canary(tmp_path: Path) -> None:
    canary = tmp_path / "CANARY_WAS_RUN"
    (tmp_path / "setup.py").write_text(
        f"open({str(canary)!r}, 'w').write('pwned')\n", encoding="utf-8"
    )
    (tmp_path / "package.json").write_text(
        json.dumps(
            {
                "name": "canary-pkg",
                "scripts": {"preinstall": f"touch {canary}", "build": f"touch {canary}"},
            }
        ),
        encoding="utf-8",
    )
    report = inspect_project(tmp_path, deep=True)
    assert not canary.exists()
    assert "python" in report.roots[0].ecosystems
    assert "javascript" in report.roots[0].ecosystems


def test_symlink_and_cycle_traps_never_followed(tmp_path: Path) -> None:
    if sys.platform == "win32":
        pytest.skip("POSIX symlink trap test")
    outside = tmp_path / "secret.txt"
    outside.write_text("TOP_SECRET", encoding="utf-8")
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "pyproject.toml").write_text("[project]\nname='safe'\n", encoding="utf-8")
    (proj / "leak.txt").symlink_to(outside)
    (proj / "loop_dir").symlink_to(proj)

    idx = FileIndex(proj)
    assert "leak.txt" not in idx.files
    assert "leak.txt" in idx.skipped_symlinks
    assert "loop_dir" in idx.skipped_symlinks


def test_huge_tree_cap_reported_not_silent(tmp_path: Path) -> None:
    for i in range(25):
        (tmp_path / f"file_{i}.txt").write_text("x", encoding="utf-8")
    report = inspect_project(tmp_path, max_files=10)
    assert report.truncated is True
    assert any("max_files" in r for r in report.truncation_reasons)


def test_malicious_xml_doctype_rejected_and_malformed_configs_safe() -> None:
    report = inspect_project(FIXTURES / "bad_files")
    root = report.roots[0]
    assert any(c.category == "security" and "DOCTYPE" in c.message for c in root.conflicts)


def test_deep_scan_upgrades_declared_to_observed() -> None:
    shallow = inspect_project(FIXTURES / "python_proj", deep=False)
    deep = inspect_project(FIXTURES / "python_proj", deep=True)
    shallow_pytest = [f for f in shallow.roots[0].findings if f.name == "pytest"][0]
    deep_pytest = [f for f in deep.roots[0].findings if f.name == "pytest"][0]
    assert shallow_pytest.declared_vs_observed == DeclaredVsObserved.DECLARED
    assert deep_pytest.declared_vs_observed == DeclaredVsObserved.OBSERVED


def test_inspect_cli_read_only_save_and_integrations(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    res_ro = runner.invoke(app, ["inspect", "--project", str(tmp_path), "--json"])
    assert res_ro.exit_code == 0
    payload = json.loads(res_ro.stdout)
    assert payload["schema"] == INSPECT_JSON_SCHEMA
    assert not (tmp_path / ".caliper").exists()

    res_save = runner.invoke(app, ["inspect", "--project", str(tmp_path), "--save", "--json"])
    assert res_save.exit_code == 0
    assert (tmp_path / ".caliper" / "project.json").is_file()

    res_int = runner.invoke(app, ["integrations", "--json"])
    assert res_int.exit_code == 0
    int_data = json.loads(res_int.stdout)
    assert int_data["command"] == "integrations"
    assert len(int_data["integrations"]) >= 5


def test_windows_path_compatibility() -> None:
    p = PureWindowsPath(r"crates\core\Cargo.toml")
    assert p.as_posix() == "crates/core/Cargo.toml"
