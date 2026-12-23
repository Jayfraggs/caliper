"""Local Linux runner for the Caliper proof suite (`python -m proof.run --local`)."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from proof.aggregate import aggregate_results
from proof.plan import DEFAULT_MATRIX, generate_cells, load_matrix

ROOT = Path(__file__).resolve().parent.parent


def _csv(val: str | None) -> list[str] | None:
    if not val:
        return None
    return [item.strip() for item in val.split(",") if item.strip()] or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Linux-capable proof subset locally.")
    parser.add_argument("--local", action="store_true", help="Run locally on Linux.")
    parser.add_argument(
        "--areas", default="canary", help="Comma-separated areas (default: canary)."
    )
    parser.add_argument("--languages", default=None, help="Comma-separated languages.")
    parser.add_argument(
        "--output-dir", type=Path, default=None, help="Output directory for results."
    )
    parser.add_argument(
        "--allow-editable", action="store_true", help="Allow editable install in canary."
    )
    args = parser.parse_args(argv)

    if not args.local:
        sys.stderr.write("Pass --local to execute the Linux subset locally.\n")
        return 2

    matrix = load_matrix(DEFAULT_MATRIX)
    areas = _csv(args.areas) or ["canary"]
    languages = _csv(args.languages) or ["python"]
    py_mm = f"{sys.version_info.major}.{sys.version_info.minor}"

    cells = generate_cells(
        matrix,
        areas=areas,
        languages=languages,
        roles=["gating"],
        os_filter=["linux"],
        include_canaries=False,
    )
    # Match current interpreter minor version only
    matching = [c for c in cells if c["python"] == py_mm]
    if not matching:
        matching = [
            {
                "cell_id": f"local-linux--{lang}--py{py_mm}",
                "runner_label": "local-linux",
                "os": "linux",
                "arch": "x64",
                "language": lang,
                "python": py_mm,
                "areas": areas,
            }
            for lang in languages
        ]

    cleanup_dir: Path | None = None
    out_dir = args.output_dir
    if out_dir is None:
        cleanup_dir = Path(tempfile.mkdtemp(prefix="caliper-proof-local-"))
        out_dir = cleanup_dir
    raw_dir = out_dir / "cells"
    agg_dir = out_dir / "dataset"
    raw_dir.mkdir(parents=True, exist_ok=True)

    exit_code = 0
    try:
        for cell in matching:
            cell_file = raw_dir / f"{cell['cell_id']}.json"
            test_paths = [str(ROOT / "tests" / "proof" / a) for a in cell["areas"]]
            cmd = [
                sys.executable,
                "-m",
                "pytest",
                "-p",
                "proof.plugin",
                "-m",
                "proof",
                "--proof-output",
                str(cell_file),
                "--proof-cell",
                cell["cell_id"],
                "--proof-runner-label",
                cell["runner_label"],
                "--proof-os",
                cell["os"],
                "--proof-arch",
                cell["arch"],
                "--proof-language",
                cell["language"],
                "--proof-python",
                cell["python"],
            ]
            if args.allow_editable:
                cmd.append("--proof-allow-editable")
            cmd.extend(test_paths)
            proc = subprocess.run(cmd, cwd=ROOT, check=False)
            if proc.returncode != 0:
                exit_code = proc.returncode

        aggregate_results(
            input_dir=raw_dir,
            output_dir=agg_dir,
            label="local-linux",
            require_complete=False,
        )
        sys.stdout.write(f"Local proof results written to: {agg_dir}\n")
    finally:
        if cleanup_dir and exit_code == 0 and args.output_dir is None:
            shutil.rmtree(cleanup_dir, ignore_errors=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
