"""Helpers for loading, validating, resolving, and building proof fixtures (no Caliper imports)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from proof.schema_validate import load_schema, validate_instance

ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = ROOT / "fixtures" / "proof"
FIXTURE_SCHEMA_PATH = ROOT / "proof" / "schema" / "fixture.schema.json"


def load_fixture(fixture_dir: Path) -> dict[str, Any]:
    manifest = fixture_dir / "fixture.yaml"
    data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    validate_instance(data, load_schema(FIXTURE_SCHEMA_PATH), str(manifest))
    if not isinstance(data, dict):
        raise ValueError(f"Fixture manifest must be a mapping: {manifest}")
    return data


def list_fixtures(
    *,
    kind: str | None = None,
    languages: list[str] | None = None,
    fixtures_dir: Path = FIXTURES_DIR,
) -> list[tuple[Path, dict[str, Any]]]:
    items: list[tuple[Path, dict[str, Any]]] = []
    if not fixtures_dir.is_dir():
        return items
    for manifest in sorted(fixtures_dir.glob("*/fixture.yaml")):
        data = load_fixture(manifest.parent)
        if kind and data["kind"] != kind:
            continue
        if languages and data["language"] not in languages:
            continue
        items.append((manifest.parent, data))
    return items


def resolve_argv(
    argv: list[str], fixture_dir: Path, *, is_windows: bool | None = None
) -> list[str]:
    """Expand `{python}` and `{exe}` placeholders and resolve relative binary paths safely."""
    win = (sys.platform == "win32") if is_windows is None else is_windows
    exe_suffix = ".exe" if win else ""
    out: list[str] = []
    for idx, token in enumerate(argv):
        expanded = token.replace("{python}", sys.executable).replace("{exe}", exe_suffix)
        if idx == 0:
            candidate = fixture_dir / expanded
            if candidate.is_file():
                expanded = str(candidate)
            elif expanded not in (sys.executable,):
                found = shutil.which(expanded)
                if found:
                    expanded = found
        out.append(expanded)
    return out


def build_fixture(fixture_dir: Path, manifest: dict[str, Any]) -> None:
    """Run declared argv build commands inside `fixture_dir` (never via shell strings)."""
    for cmd_tpl in manifest.get("build", []):
        argv = resolve_argv(list(cmd_tpl), fixture_dir)
        proc = subprocess.run(argv, cwd=fixture_dir, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Build failed for {manifest['id']} ({argv}):\n{proc.stdout}\n{proc.stderr}"
            )
