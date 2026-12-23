"""Generate requirement × OS × language coverage map from a proof dataset or test tree."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from proof.lint import lint_proof_suite

ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS_PATH = ROOT / "proof" / "requirements.yaml"


def build_coverage_map_from_dataset(dataset_path: Path) -> dict[str, Any]:
    reqs_raw = yaml.safe_load(REQUIREMENTS_PATH.read_text(encoding="utf-8"))
    all_reqs = [str(r["id"]) for r in reqs_raw["requirements"]]
    ds = json.loads(dataset_path.read_text(encoding="utf-8"))
    records = ds.get("records", [])

    coverage: dict[str, dict[str, Any]] = {}
    holes: list[str] = []
    for req_id in all_reqs:
        matching = [r for r in records if req_id in r.get("requirements", [])]
        by_os: dict[str, dict[str, list[str]]] = {}
        for r in matching:
            if r["status"] not in ("pass", "expected-unsupported"):
                continue
            os_name = r["os"]
            lang = r["language"]
            by_os.setdefault(os_name, {}).setdefault(lang, []).append(r["test_id"])
        coverage[req_id] = {"by_os_lang": by_os, "covered": bool(by_os)}
        if not by_os:
            holes.append(req_id)
    return {"schema_version": "1.0", "coverage": coverage, "holes": holes}


def build_coverage_map_static() -> dict[str, Any]:
    res = lint_proof_suite()
    return {
        "schema_version": "1.0",
        "mode": "static",
        "test_count": res["test_count"],
        "covered": res["covered_requirements"],
        "holes": res["uncovered_requirements"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build requirement coverage map and print holes.")
    parser.add_argument("--dataset", type=Path, default=None, help="Optional dataset.json path.")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON output path.")
    args = parser.parse_args(argv)

    data = (
        build_coverage_map_from_dataset(args.dataset)
        if args.dataset
        else build_coverage_map_static()
    )
    text = json.dumps(data, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    else:
        holes = data["holes"]
        sys.stdout.write(f"Coverage holes ({len(holes)}): {', '.join(holes) or 'none'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
