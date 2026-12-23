"""Produce/consume helper for X4 Group G-6 3x3 cross-OS store portability."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from proof.cli_runner import run_caliper


def produce(out_dir: Path, label: str) -> None:
    """Create a fresh Caliper project with 2 runs, a baseline, and a comparison."""
    out_dir = out_dir.resolve()
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    r_init = run_caliper(["--project", str(out_dir), "init", "--json"], cwd=out_dir)
    if r_init.exit_code != 0:
        raise RuntimeError(f"init failed: {r_init.combined}")
    r_new = run_caliper(
        [
            "--project",
            str(out_dir),
            "benchmark",
            "new",
            "--name",
            "port-smoke",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=out_dir,
    )
    if r_new.exit_code != 0:
        raise RuntimeError(f"benchmark new failed: {r_new.combined}")

    run_ids: list[str] = []
    for _ in range(2):
        rr = run_caliper(
            [
                "--project",
                str(out_dir),
                "benchmark",
                "run",
                "--name",
                "port-smoke",
                "--warmup",
                "0",
                "--iterations",
                "20",
                "--json",
            ],
            cwd=out_dir,
        )
        if rr.exit_code != 0 or rr.data is None:
            raise RuntimeError(f"benchmark run failed: {rr.combined}")
        run_ids.append(str(rr.data["results"][0]["run"]["id"]))

    rb = run_caliper(
        ["--project", str(out_dir), "baseline", "create", run_ids[0], "--label", label, "--json"],
        cwd=out_dir,
    )
    if rb.exit_code != 0:
        raise RuntimeError(f"baseline create failed: {rb.combined}")
    rc = run_caliper(
        [
            "--project",
            str(out_dir),
            "compare",
            "--baseline",
            run_ids[0],
            "--candidate",
            run_ids[1],
            "--json",
        ],
        cwd=out_dir,
    )
    if rc.exit_code != 0:
        raise RuntimeError(f"compare failed: {rc.combined}")

    meta = {"label": label, "platform": sys.platform, "run_ids": run_ids}
    (out_dir / "portability-meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def consume(store_dir: Path, other_dir: Path | None = None) -> dict[str, object]:
    """Validate, query history, generate report, and optionally compare across OS stores."""
    store_dir = store_dir.resolve()
    other_dir = other_dir.resolve() if other_dir is not None else None
    r_val = run_caliper(["--project", str(store_dir), "validate", "--json"], cwd=store_dir)
    if r_val.exit_code != 0:
        raise RuntimeError(f"validate failed on {store_dir}: {r_val.combined}")
    r_hist = run_caliper(["--project", str(store_dir), "history", "runs", "--json"], cwd=store_dir)
    if r_hist.exit_code != 0:
        raise RuntimeError(f"history runs failed on {store_dir}: {r_hist.combined}")
    r_rep = run_caliper(
        ["--project", str(store_dir), "report", "--kind", "summary", "--json"], cwd=store_dir
    )
    if r_rep.exit_code != 0:
        raise RuntimeError(f"report failed on {store_dir}: {r_rep.combined}")

    result: dict[str, object] = {"store": store_dir.name, "validate": "pass", "cross_os": None}
    if other_dir is not None:
        m_a = json.loads((store_dir / "portability-meta.json").read_text(encoding="utf-8"))
        m_b = json.loads((other_dir / "portability-meta.json").read_text(encoding="utf-8"))
        # Merge other store's summary/raw/env records into a temp copy inside store_dir
        merged = store_dir.parent / f"merged-{store_dir.name}-{other_dir.name}"
        if merged.exists():
            shutil.rmtree(merged)
        shutil.copytree(store_dir, merged)
        for sub in ("environments", "benchmarks/summaries", "benchmarks/raw"):
            src = other_dir / ".caliper" / sub
            dst = merged / ".caliper" / sub
            if src.exists():
                shutil.copytree(src, dst, dirs_exist_ok=True)
        r_cmp = run_caliper(
            [
                "--project",
                str(merged),
                "compare",
                "--baseline",
                m_a["run_ids"][0],
                "--candidate",
                m_b["run_ids"][0],
                "--policy",
                "fail",
                "--json",
            ],
            cwd=merged,
        )
        if r_cmp.data is None:
            raise RuntimeError(f"cross-OS compare failed: {r_cmp.combined}")
        verdict = r_cmp.data["results"][0]["verdict"]
        comp = r_cmp.data["results"][0].get("environment_comparability")
        result["cross_os"] = {"verdict": verdict, "comparability": comp, "exit": r_cmp.exit_code}
        if verdict == "FAIL":
            raise AssertionError(f"Cross-OS compare must NEVER yield FAIL: {r_cmp.data}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="X4 G-6 cross-OS portability helper")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_prod = sub.add_parser("produce")
    p_prod.add_argument("--out", type=Path, required=True)
    p_prod.add_argument("--label", required=True)
    p_cons = sub.add_parser("consume")
    p_cons.add_argument("--store", type=Path, required=True)
    p_cons.add_argument("--other", type=Path, default=None)
    args = parser.parse_args()
    if args.cmd == "produce":
        produce(args.out, args.label)
        return 0
    res = consume(args.store, args.other)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
