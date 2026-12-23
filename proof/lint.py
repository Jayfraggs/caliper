"""Static hygiene checks for the proof suite (`python -m proof.lint`)."""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TESTS_DIR = ROOT / "tests" / "proof"
DEFAULT_REQUIREMENTS = ROOT / "proof" / "requirements.yaml"
DEFAULT_ALLOWLIST = ROOT / "proof" / "internal-import-allowlist.yaml"


def _load_valid_reqs(path: Path) -> set[str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {str(r["id"]) for r in data["requirements"]}


def _load_import_allowlist(path: Path) -> set[tuple[str, str]]:
    if not path.is_file():
        return set()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = data.get("allowlist", [])
    return {(str(e["file"]).replace("\\", "/"), str(e["module"])) for e in entries}


def _marker_info(func: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for dec in func.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if not isinstance(target, ast.Attribute):
            continue
        if (
            isinstance(target.value, ast.Attribute)
            and target.value.attr == "mark"
            and isinstance(target.value.value, ast.Name)
            and target.value.value.id == "pytest"
        ):
            args: list[str] = []
            if isinstance(dec, ast.Call):
                for arg in dec.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        args.append(arg.value)
            found.setdefault(target.attr, []).extend(args)
    return found


def lint_proof_suite(
    *,
    tests_dir: Path = DEFAULT_TESTS_DIR,
    requirements_path: Path = DEFAULT_REQUIREMENTS,
    allowlist_path: Path = DEFAULT_ALLOWLIST,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Lint all test files under `tests_dir` and report errors plus uncovered requirements."""
    valid_reqs = _load_valid_reqs(requirements_path)
    allowlist = _load_import_allowlist(allowlist_path)
    errors: list[str] = []
    covered_reqs: set[str] = set()
    test_count = 0

    for path in sorted(tests_dir.rglob("*.py")):
        if path.name in ("conftest.py", "__init__.py"):
            continue
        try:
            rel = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = path.as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)

        # Check imports of caliper internals (D-51)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    is_caliper = alias.name == "caliper" or alias.name.startswith("caliper.")
                    if is_caliper and (rel, alias.name) not in allowlist:
                        errors.append(
                            f"{rel}:{node.lineno}: disallowed internal import {alias.name!r} "
                            "(not in internal-import-allowlist.yaml)"
                        )
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                is_caliper = mod == "caliper" or mod.startswith("caliper.")
                if is_caliper and (rel, mod) not in allowlist:
                    errors.append(
                        f"{rel}:{node.lineno}: disallowed internal import from {mod!r} "
                        "(not in internal-import-allowlist.yaml)"
                    )
            elif isinstance(node, ast.Call):
                func = node.func
                if (
                    isinstance(func, ast.Attribute)
                    and func.attr == "skip"
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "pytest"
                ):
                    errors.append(
                        f"{rel}:{node.lineno}: bare pytest.skip() is forbidden in proof tests"
                        " (D-53)"
                    )

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith("test_"):
                continue
            test_count += 1
            markers = _marker_info(node)
            if "proof" not in markers:
                errors.append(f"{rel}:{node.lineno}: {node.name} missing @pytest.mark.proof")
            reqs = markers.get("requirement", [])
            if not reqs:
                errors.append(
                    f"{rel}:{node.lineno}: {node.name} missing @pytest.mark.requirement(...)"
                )
            for req_id in reqs:
                if req_id not in valid_reqs:
                    errors.append(
                        f"{rel}:{node.lineno}: {node.name} references unknown requirement"
                        f" {req_id!r}"
                    )
                else:
                    covered_reqs.add(req_id)
            if "os_scope" not in markers and "language" not in markers:
                errors.append(
                    f"{rel}:{node.lineno}: {node.name} missing scope marker"
                    " (@os_scope or @language)"
                )

    uncovered = sorted(valid_reqs - covered_reqs)

    # Validate fixture manifests under fixtures/proof/
    fixtures_dir = root / "fixtures" / "proof"
    fixture_count = 0
    if fixtures_dir.is_dir():
        from proof.schema_validate import SchemaValidationError, load_schema, validate_instance

        fixture_schema_path = root / "proof" / "schema" / "fixture.schema.json"
        if fixture_schema_path.is_file():
            fixture_schema = load_schema(fixture_schema_path)
            for manifest in sorted(fixtures_dir.glob("*/fixture.yaml")):
                fixture_count += 1
                try:
                    raw_fx = yaml.safe_load(manifest.read_text(encoding="utf-8"))
                    validate_instance(raw_fx, fixture_schema, manifest.as_posix())
                except (SchemaValidationError, yaml.YAMLError) as exc:
                    rel_m = manifest.resolve().relative_to(root.resolve()).as_posix()
                    errors.append(f"{rel_m}: invalid fixture manifest: {exc}")

    return {
        "errors": errors,
        "test_count": test_count,
        "fixture_count": fixture_count,
        "covered_requirements": sorted(covered_reqs),
        "uncovered_requirements": uncovered,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint proof suite tests for hygiene and coverage.")
    parser.add_argument("--tests-dir", type=Path, default=DEFAULT_TESTS_DIR)
    parser.add_argument("--requirements", type=Path, default=DEFAULT_REQUIREMENTS)
    parser.add_argument("--allowlist", type=Path, default=DEFAULT_ALLOWLIST)
    args = parser.parse_args(argv)

    result = lint_proof_suite(
        tests_dir=args.tests_dir,
        requirements_path=args.requirements,
        allowlist_path=args.allowlist,
    )
    sys.stdout.write(
        f"Proof tests checked: {result['test_count']} | "
        f"Fixtures validated: {result['fixture_count']} | "
        f"Covered requirements: {len(result['covered_requirements'])} | "
        f"Uncovered: {len(result['uncovered_requirements'])}\n"
    )
    if result["uncovered_requirements"]:
        sys.stdout.write(
            "Uncovered requirements (must be empty by X8): "
            + ", ".join(result["uncovered_requirements"])
            + "\n"
        )
    if result["errors"]:
        for err in result["errors"]:
            sys.stderr.write(f"ERROR: {err}\n")
        return 1
    sys.stdout.write("proof.lint: OK\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
