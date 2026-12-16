"""Architecture layering, docs consistency, and skill validator tests."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

from typer.testing import CliRunner

from caliper.cli import app
from caliper.config import CaliperConfig
from caliper.models import ExitCode

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src" / "caliper"

LAYER_ORDER: dict[str, int] = {
    "models": 0,
    "utils": 0,
    "config": 1,
    "storage": 1,
    "safety": 2,
    "integrations": 2,
    "execution": 3,
    "environment": 4,
    "detection": 5,
    "benchmarking": 6,
    "profiling": 6,
    "analysis": 7,
    "comparison": 7,
    "regression": 7,
    "experiments": 8,
    "history": 8,
    "reporting": 8,
    "cli": 9,
}


def _package_for_path(py_file: Path) -> str:
    rel = py_file.relative_to(SRC_ROOT)
    if len(rel.parts) == 1:
        return rel.stem  # e.g., cli.py -> "cli", __init__.py -> "__init__"
    return rel.parts[0]


def test_import_layering_strictly_downward() -> None:
    """Every internal `caliper.<pkg>` import must target a strictly lower layer."""
    violations: list[str] = []
    for py_file in sorted(SRC_ROOT.rglob("*.py")):
        src_pkg = _package_for_path(py_file)
        if src_pkg in {"__init__", "__main__"}:
            continue
        assert src_pkg in LAYER_ORDER, f"Unregistered package {src_pkg} in {py_file}"
        src_layer = LAYER_ORDER[src_pkg]

        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            targets: list[str] = []
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                targets = [node.module]
            for mod in targets:
                if not mod.startswith("caliper."):
                    continue
                parts = mod.split(".")
                tgt_pkg = parts[1]
                if tgt_pkg not in LAYER_ORDER or tgt_pkg == src_pkg:
                    continue
                tgt_layer = LAYER_ORDER[tgt_pkg]
                if tgt_layer >= src_layer:
                    violations.append(
                        f"{py_file.relative_to(REPO_ROOT)}: {src_pkg}(L{src_layer}) "
                        f"imports {tgt_pkg}(L{tgt_layer})"
                    )
    assert violations == []


def test_exit_codes_documented_in_cli_reference() -> None:
    doc = (REPO_ROOT / "docs" / "cli-reference.md").read_text(encoding="utf-8")
    documented_codes = {int(m.group(1)) for m in re.finditer(r"^\|\s*`(\d+)`\s*\|", doc, re.M)}
    registered_codes = {int(c) for c in ExitCode}
    assert documented_codes == registered_codes


def test_cli_commands_documented_in_cli_reference() -> None:
    doc = (REPO_ROOT / "docs" / "cli-reference.md").read_text(encoding="utf-8")
    res = CliRunner().invoke(app, ["--help"])
    assert res.exit_code == 0
    for cmd in (
        "init",
        "validate",
        "doctor",
        "inspect",
        "integrations",
        "benchmark",
        "baseline",
        "profile",
    ):
        assert f"`caliper {cmd}`" in doc
        assert cmd in res.stdout
    for opt in (
        "--version",
        "--project",
        "--root",
        "--verbose",
        "--quiet",
        "--json",
        "--dry-run",
        "--force",
        "--deep",
        "--save",
        "--suite",
        "--iterations",
        "--warmup",
        "--replace",
        "--tool",
        "--mode",
        "--list-tools",
    ):
        assert opt in doc


def test_config_keys_documented_in_configuration_doc() -> None:
    doc = (REPO_ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    cfg = CaliperConfig().model_dump()
    for top_key, val in cfg.items():
        assert f"`{top_key}`" in doc
        if isinstance(val, dict):
            for sub_key in val:
                assert f"`{top_key}.{sub_key}`" in doc


def test_skill_package_validator_passes() -> None:
    validator = REPO_ROOT / "skills" / "caliper" / "tests" / "validate_package.py"
    proc = subprocess.run(
        [sys.executable, "-B", str(validator)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
