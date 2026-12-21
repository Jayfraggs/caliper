"""Measure and optionally enforce deterministic wheel/sdist size budgets (G5)."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path


def measure_dist(dist_dir: Path) -> dict[str, int | str]:
    wheels = sorted(dist_dir.glob("*.whl"))
    sdists = sorted(dist_dir.glob("*.tar.gz"))
    if not wheels or not sdists:
        raise FileNotFoundError(f"Expected .whl and .tar.gz in {dist_dir}")
    whl = wheels[-1]
    sdist = sdists[-1]
    with zipfile.ZipFile(whl, "r") as zf:
        whl_files = len(zf.namelist())
    return {
        "wheel_name": whl.name,
        "wheel_bytes": whl.stat().st_size,
        "wheel_file_count": whl_files,
        "sdist_name": sdist.name,
        "sdist_bytes": sdist.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure/check Caliper wheel & sdist sizes.")
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--max-wheel-bytes", type=int, default=None)
    parser.add_argument("--max-wheel-files", type=int, default=None)
    parser.add_argument("--max-sdist-bytes", type=int, default=None)
    args = parser.parse_args()

    stats = measure_dist(args.dist)
    print(json.dumps(stats, indent=2))

    failures: list[str] = []
    if args.max_wheel_bytes is not None and int(stats["wheel_bytes"]) > args.max_wheel_bytes:
        failures.append(f"wheel_bytes {stats['wheel_bytes']} > max {args.max_wheel_bytes}")
    if args.max_wheel_files is not None and int(stats["wheel_file_count"]) > args.max_wheel_files:
        failures.append(
            f"wheel_file_count {stats['wheel_file_count']} > max {args.max_wheel_files}"
        )
    if args.max_sdist_bytes is not None and int(stats["sdist_bytes"]) > args.max_sdist_bytes:
        failures.append(f"sdist_bytes {stats['sdist_bytes']} > max {args.max_sdist_bytes}")

    if failures:
        for msg in failures:
            print(f"FAIL: {msg}", file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
