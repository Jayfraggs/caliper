"""Clean-copy defect injector and runner for Proof Pack X8 (D-64).

Never modifies the committed repository checkout. Always copies the product to a
temporary directory, verifies each mutation anchor exists EXACTLY ONCE, and
distinguishes `caught` (real test failure) from `survived`, `anchor_error`, and `build_error`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG = ROOT / "proof" / "sabotage" / "defects.yaml"


class AnchorError(ValueError):
    """Raised when a sabotage mutation anchor is missing or ambiguous."""


def load_catalog(path: Path = DEFAULT_CATALOG) -> list[dict[str, Any]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("defects"), list):
        raise ValueError(f"Invalid sabotage catalog: {path}")
    return data["defects"]


def apply_mutation(repo_copy: Path, defect: dict[str, Any]) -> str:
    """Apply the first matching exact anchor mutation inside `repo_copy` (never in place)."""
    mut = defect["mutation"]
    rel = str(mut["file"])
    target = repo_copy / rel
    if not target.is_file():
        raise AnchorError(f"{defect['id']}: target file not found in copy: {rel}")
    text = target.read_text(encoding="utf-8")
    variants = mut.get("variants") or []
    for i, var in enumerate(variants):
        find = str(var["find"])
        replace = str(var["replace"])
        count = text.count(find)
        if count == 1:
            target.write_text(text.replace(find, replace, 1), encoding="utf-8")
            return f"variant[{i}] applied to {rel}"
        if count > 1:
            raise AnchorError(
                f"{defect['id']}: ambiguous anchor in {rel} (matched {count} times): {find!r}"
            )
    raise AnchorError(f"{defect['id']}: no mutation variant matched in {rel}")


def _copy_product(src_root: Path, dst_root: Path) -> None:
    def _ignore(_dir: str, names: list[str]) -> set[str]:
        skip = {".git", ".venv", "__pycache__", "dist", "build", "handoff", ".caliper", "_site"}
        return {n for n in names if n in skip}

    shutil.copytree(src_root, dst_root, ignore=_ignore)


def run_defect(defect: dict[str, Any], *, src_root: Path = ROOT) -> dict[str, Any]:
    """Run one sabotage defect in an isolated temp copy and clean venv."""
    did = str(defect["id"])
    result: dict[str, Any] = {
        "id": did,
        "title": str(defect.get("title", "")),
        "requirements": list(defect.get("requirements", [])),
        "status": "unknown",
        "detail": "",
    }
    with tempfile.TemporaryDirectory(prefix=f"sabotage-{did}-") as td:
        tmp = Path(td)
        copy_dir = tmp / "product"
        _copy_product(src_root, copy_dir)
        try:
            note = apply_mutation(copy_dir, defect)
        except AnchorError as exc:
            result["status"] = "anchor_error"
            result["detail"] = str(exc)
            return result

        # Build isolated venv and install mutated product in editable/copy mode via PYTHONPATH
        # so the subprocess CLI invokes the exact mutated source tree without mutating src_root.
        vdir = tmp / "venv"
        venv.create(vdir, with_pip=True, system_site_packages=True)
        py = vdir / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        ins = subprocess.run(
            [
                str(py),
                "-m",
                "pip",
                "install",
                "--quiet",
                "--no-deps",
                "--force-reinstall",
                str(copy_dir),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if ins.returncode != 0:
            result["status"] = "build_error"
            result["detail"] = (ins.stderr or ins.stdout)[-400:]
            return result

        # Verify pytest & yaml are available in the isolated venv before running.
        chk = subprocess.run(
            [str(py), "-c", "import pytest, yaml"],
            capture_output=True,
            text=True,
            check=False,
        )
        if chk.returncode != 0:
            result["status"] = "build_error"
            result["detail"] = f"{note}; venv missing pytest/pyyaml: {chk.stderr[-200:]}"
            return result

        expect_tests = list((defect.get("expect_red") or {}).get("tests", []))
        extra_args = list(defect.get("extra_pytest_args") or [])
        try:
            proc = subprocess.run(
                [
                    str(py),
                    "-m",
                    "pytest",
                    "-c",
                    str(src_root / "pyproject.toml"),
                    "-p",
                    "proof.plugin",
                    "-m",
                    "proof",
                    *extra_args,
                    *expect_tests,
                ],
                cwd=src_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                check=False,
            )
            combined = proc.stdout + proc.stderr
            has_real_fail = bool(
                re.search(r"\b(?:FAILED|ERROR)\b|\d+\s+failed|\d+\s+error", combined)
            )
            if proc.returncode == 1 and has_real_fail:
                result["status"] = "caught"
                result["detail"] = f"{note}; pytest exit=1 (expected test failure)"
            elif proc.returncode == 0:
                result["status"] = "survived"
                result["detail"] = f"{note}; all selected tests passed (SUITE HOLE)"
            else:
                result["status"] = "build_error"
                result["detail"] = f"{note}; pytest exit={proc.returncode}: {combined[-300:]}"
        except subprocess.TimeoutExpired:
            result["status"] = "timeout"
            result["detail"] = f"{note}; pytest timed out after 120s"
    return result


def _git_head() -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description="X8 suite sabotage runner (D-64)")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--id", action="append", dest="ids", default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--check-anchors-only", action="store_true")
    args = parser.parse_args()

    defects = load_catalog(args.catalog)
    host_os = (
        "windows" if sys.platform == "win32" else ("macos" if sys.platform == "darwin" else "linux")
    )
    defects = [
        d
        for d in defects
        if not d.get("os_scope") or host_os in [str(x).lower() for x in d["os_scope"]]
    ]
    if args.ids:
        wanted = set(args.ids)
        defects = [d for d in defects if d["id"] in wanted]

    if args.check_anchors_only:
        with tempfile.TemporaryDirectory(prefix="sabotage-anchor-") as td:
            for d in defects:
                single_dir = Path(td) / f"d-{d['id']}"
                _copy_product(ROOT, single_dir)
                note = apply_mutation(single_dir, d)
                print(f"OK  {d['id']}: {note}")
        return 0

    results = [run_defect(d) for d in defects]
    total = len(results)
    caught = sum(1 for r in results if r["status"] == "caught")
    survived = sum(1 for r in results if r["status"] == "survived")
    head = _git_head()
    payload = {
        "schema_version": "1.0",
        "os": sys.platform,
        "run_id": os.environ.get("GITHUB_RUN_ID", ""),
        "product_sha": head,
        "suite_sha": head,
        "total": total,
        "caught": caught,
        "survived": survived,
        "all_caught": total > 0 and caught == total,
        "results": results,
    }
    rendered = json.dumps(payload, indent=2)
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0 if payload["all_caught"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
