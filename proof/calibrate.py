"""Measure fixture startup overhead (30 spin=0 runs, no Caliper) and derive proof/oracles.yaml."""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from proof.fixtures import build_fixture, list_fixtures, resolve_argv
from proof.redact import find_redaction_leaks

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ORACLES = ROOT / "proof" / "oracles.yaml"


def _norm_os() -> str:
    sys_name = platform.system().lower()
    if sys_name.startswith("linux"):
        return "linux"
    if sys_name.startswith("win"):
        return "windows"
    if sys_name.startswith("darwin"):
        return "macos"
    return sys_name


def _percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * p
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    frac = rank - lo
    return ordered[lo] + (ordered[hi] - ordered[lo]) * frac


def measure_startup_overhead(
    fixture_dir: Path,
    manifest: dict[str, Any],
    *,
    samples: int = 30,
) -> dict[str, Any]:
    build_fixture(fixture_dir, manifest)
    argv = resolve_argv(list(manifest["run"]["argv"]), fixture_dir)
    env = dict(os.environ)
    env["CALIPER_PROOF_MODE"] = "spin"
    env["CALIPER_PROOF_SPIN_MS"] = "0"
    env.pop("CALIPER_PROOF_COUNTER_FILE", None)

    # One unmeasured warm invocation for OS page-cache/runtime sanity
    warm = subprocess.run(argv, cwd=fixture_dir, env=env, capture_output=True, timeout=60)
    if warm.returncode != 0:
        raise RuntimeError(
            f"Fixture {manifest['id']} failed warm startup check: {warm.stderr.decode()}"
        )

    raw_ms: list[float] = []
    for _ in range(samples):
        t0 = time.perf_counter_ns()
        proc = subprocess.run(argv, cwd=fixture_dir, env=env, capture_output=True, timeout=60)
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        if proc.returncode != 0:
            raise RuntimeError(
                f"Fixture {manifest['id']} exited {proc.returncode}: {proc.stderr.decode()}"
            )
        raw_ms.append(round(elapsed_ms, 3))

    median_ms = round(statistics.median(raw_ms), 3)
    p95_ms = round(_percentile(raw_ms, 0.95), 3)
    p99_ms = round(_percentile(raw_ms, 0.99), 3)
    spin_fast = max(100, math.ceil(10.0 * p95_ms))
    spin_slow = 3 * spin_fast
    return {
        "fixture_id": manifest["id"],
        "language": manifest["language"],
        "samples_ms": raw_ms,
        "startup_overhead_ms": {
            "median": median_ms,
            "p95": p95_ms,
            "p99": p99_ms,
        },
        "spin_ms_fast": spin_fast,
        "spin_ms_slow": spin_slow,
        "tolerance_rule": {
            "lower_ms": "spin_ms",
            "upper_ms": "spin_ms + p99_overhead_ms + 0.25 * spin_ms",
            "derived_fast_upper_ms": round(spin_fast + p99_ms + 0.25 * spin_fast, 3),
            "derived_slow_upper_ms": round(spin_slow + p99_ms + 0.25 * spin_slow, 3),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Calibrate proof fixture startup overhead.")
    parser.add_argument("--languages", default="python,javascript,typescript,go,rust")
    parser.add_argument("--samples", type=int, default=30)
    parser.add_argument("--raw-output", type=Path, required=True)
    parser.add_argument("--oracles-output", type=Path, default=DEFAULT_ORACLES)
    args = parser.parse_args(argv)

    langs = [x.strip() for x in args.languages.split(",") if x.strip()]
    os_name = _norm_os()
    fixtures = [
        (d, m)
        for d, m in list_fixtures(kind="runnable", languages=langs)
        if not str(m["id"]).endswith("-debug")
    ]
    if not fixtures:
        sys.stderr.write(f"No runnable fixtures found for languages={langs}\n")
        return 1

    results: dict[str, dict[str, Any]] = {}
    for fdir, manifest in fixtures:
        sys.stdout.write(f"Calibrating {manifest['id']} ({args.samples} runs)...\n")
        sys.stdout.flush()
        results[manifest["language"]] = measure_startup_overhead(
            fdir, manifest, samples=args.samples
        )

    raw_payload = {
        "schema_version": "1.0",
        "os": os_name,
        "arch": platform.machine(),
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "samples_per_fixture": args.samples,
        "note": "Measured with NO Caliper involved (CALIPER_PROOF_MODE=spin, SPIN_MS=0).",
        "results": results,
    }
    raw_text = json.dumps(raw_payload, indent=2) + "\n"
    leaks = find_redaction_leaks(raw_text)
    if leaks:
        sys.stderr.write(f"Refusing to write raw calibration with leaks: {leaks}\n")
        return 1
    args.raw_output.parent.mkdir(parents=True, exist_ok=True)
    args.raw_output.write_text(raw_text, encoding="utf-8")

    # Merge into oracles.yaml (preserving other OS entries and existing languages)
    existing: dict[str, Any] = {
        "schema_version": "1.0",
        "derivation": {
            "samples_per_cell": args.samples,
            "spin_ms_fast_formula": "max(100, ceil(10 * p95_overhead_ms))",
            "spin_ms_slow_formula": "3 * spin_ms_fast",
            "tolerance_lower_formula": "spin_ms",
            "tolerance_upper_formula": "spin_ms + p99_overhead_ms + 0.25 * spin_ms",
            "justification": (
                "Derived from raw 30-run startup measurements with no Caliper involved (D-54). "
                "Do not tune after observing product runs."
            ),
        },
        "platforms": {},
    }
    if args.oracles_output.is_file():
        loaded = yaml.safe_load(args.oracles_output.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            existing["platforms"] = dict(loaded.get("platforms", {}))

    prev_plat = existing["platforms"].get(os_name, {})
    plat_entries: dict[str, Any] = dict(prev_plat.get("fixtures", {}))
    for lang, data in results.items():
        plat_entries[lang] = {
            "fixture_id": data["fixture_id"],
            "startup_overhead_ms": data["startup_overhead_ms"],
            "spin_ms_fast": data["spin_ms_fast"],
            "spin_ms_slow": data["spin_ms_slow"],
            "derived_fast_upper_ms": data["tolerance_rule"]["derived_fast_upper_ms"],
            "derived_slow_upper_ms": data["tolerance_rule"]["derived_slow_upper_ms"],
        }
    raw_resolved = args.raw_output.resolve()
    raw_rel = (
        raw_resolved.relative_to(ROOT.resolve()).as_posix()
        if raw_resolved.is_relative_to(ROOT.resolve())
        else args.raw_output.name
    )
    prev_raw = prev_plat.get("raw_data_files") or (
        [prev_plat["raw_data_file"]] if prev_plat.get("raw_data_file") else []
    )
    raw_files = list(dict.fromkeys([*prev_raw, raw_rel]))
    existing["platforms"][os_name] = {
        "measured": True,
        "raw_data_file": raw_files[-1],
        "raw_data_files": raw_files,
        "fixtures": dict(sorted(plat_entries.items())),
    }
    for other_os in ("windows", "macos"):
        if other_os not in existing["platforms"]:
            existing["platforms"][other_os] = {
                "measured": False,
                "reason": "NOT RUN (CI only per D-50; pending proof-matrix.yml dispatch).",
                "fixtures": {},
            }

    oracles_text = yaml.safe_dump(existing, sort_keys=False)
    args.oracles_output.parent.mkdir(parents=True, exist_ok=True)
    args.oracles_output.write_text(oracles_text, encoding="utf-8")
    sys.stdout.write(f"Wrote {args.raw_output} and {args.oracles_output}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
