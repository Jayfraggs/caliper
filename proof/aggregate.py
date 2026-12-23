"""Aggregate per-job proof result files into dataset, matrix, requirements, meta, and manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from proof.plan import DEFAULT_MATRIX, load_matrix, matrix_sha256
from proof.redact import find_redaction_leaks
from proof.schema_validate import load_schema, validate_instance

ROOT = Path(__file__).resolve().parent.parent
RESULT_SCHEMA_PATH = ROOT / "proof" / "schema" / "result.schema.json"
DATASET_SCHEMA_PATH = ROOT / "proof" / "schema" / "dataset.schema.json"
REQUIREMENTS_PATH = ROOT / "proof" / "requirements.yaml"


class AggregateError(ValueError):
    """Raised when proof aggregation detects invalid, duplicate, missing, or leaked data."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def aggregate_results(
    *,
    input_dir: Path,
    output_dir: Path,
    matrix_path: Path = DEFAULT_MATRIX,
    planned_cells_path: Path | None = None,
    label: str = "local",
    require_complete: bool = True,
) -> dict[str, Any]:
    """Merge per-cell JSON files without altering any record, validate, and write dataset bundle."""
    result_schema = load_schema(RESULT_SCHEMA_PATH)
    dataset_schema = load_schema(DATASET_SCHEMA_PATH)
    _ = load_matrix(matrix_path)
    req_raw = yaml.safe_load(REQUIREMENTS_PATH.read_text(encoding="utf-8"))
    all_req_ids = [str(r["id"]) for r in req_raw["requirements"]]

    files = sorted(p for p in input_dir.rglob("*.json") if p.is_file())
    if not files:
        raise AggregateError(f"No result JSON files found under {input_dir}")

    planned_ids: set[str] = set()
    if planned_cells_path:
        plan_obj = json.loads(planned_cells_path.read_text(encoding="utf-8"))
        planned_list = plan_obj["cells"] if isinstance(plan_obj, dict) else plan_obj
        planned_ids = {str(c["cell_id"]) for c in planned_list}

    seen_cells: set[str] = set()
    seen_record_keys: set[tuple[str, str]] = set()
    records: list[dict[str, Any]] = []
    product_shas: set[str] = set()
    suite_shas: set[str] = set()
    runner_images: dict[str, str] = {}
    tool_versions_by_cell: dict[str, dict[str, str]] = {}
    run_ids: set[str] = set()

    for path in files:
        if planned_cells_path and path.resolve() == planned_cells_path.resolve():
            continue
        raw_text = path.read_text(encoding="utf-8")
        bundle = json.loads(raw_text)
        if not isinstance(bundle, dict) or "records" not in bundle:
            raise AggregateError(f"{path}: expected object with 'records' list")
        cell_id = str(bundle.get("cell_id", ""))
        if not cell_id:
            raise AggregateError(f"{path}: missing cell_id")
        if cell_id in seen_cells:
            raise AggregateError(f"Duplicate cell_id {cell_id!r} found in {path}")
        seen_cells.add(cell_id)
        runner_images[cell_id] = str(bundle.get("runner_image_version", "unknown"))
        if bundle.get("run"):
            run_ids.add(str(bundle["run"]))
        cell_tools: dict[str, str] = {}

        for idx, rec in enumerate(bundle["records"]):
            validate_instance(rec, result_schema, f"{path.name}.records[{idx}]")
            if rec["cell_id"] != cell_id:
                raise AggregateError(
                    f"{path}: record cell_id {rec['cell_id']!r} != bundle cell_id {cell_id!r}"
                )
            key = (rec["cell_id"], rec["test_id"])
            if key in seen_record_keys:
                raise AggregateError(f"Duplicate record for cell={key[0]!r}, test={key[1]!r}")
            seen_record_keys.add(key)
            records.append(rec)
            product_shas.add(str(rec["product_sha"]))
            suite_shas.add(str(rec["suite_sha"]))
            cell_tools.update({str(k): str(v) for k, v in rec.get("tool_versions", {}).items()})
        tool_versions_by_cell[cell_id] = cell_tools

    if require_complete and planned_ids:
        missing = sorted(planned_ids - seen_cells)
        if missing:
            raise AggregateError(f"Missing planned cells ({len(missing)}): {missing}")

    if len(product_shas) > 1:
        raise AggregateError(f"Mixed product SHAs in single dataset: {sorted(product_shas)}")
    if len(suite_shas) > 1:
        raise AggregateError(f"Mixed suite SHAs in single dataset: {sorted(suite_shas)}")

    product_sha = next(iter(product_shas), "unknown")
    suite_sha = next(iter(suite_shas), "unknown")

    # Build matrix.json (cell summaries)
    by_cell: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        by_cell.setdefault(rec["cell_id"], []).append(rec)

    cell_summaries: list[dict[str, Any]] = []
    for cid in sorted(by_cell):
        recs = by_cell[cid]
        counts = Counter(r["status"] for r in recs)
        first = recs[0]
        cell_summaries.append(
            {
                "cell_id": cid,
                "os": first["os"],
                "arch": first["arch"],
                "runner_label": first["runner_label"],
                "runner_image_version": first["runner_image_version"],
                "language": first["language"],
                "python": first["python"],
                "total": len(recs),
                "counts": dict(sorted(counts.items())),
                "tool_versions": tool_versions_by_cell.get(cid, {}),
                "passed": counts.get("fail", 0) == 0 and counts.get("error", 0) == 0,
            }
        )

    # Build requirements.json (per requirement x OS)
    req_summary: dict[str, dict[str, Any]] = {}
    for req_id in all_req_ids:
        per_os: dict[str, dict[str, Any]] = {}
        for os_name in ("linux", "windows", "macos"):
            matching = [r for r in records if req_id in r["requirements"] and r["os"] == os_name]
            statuses = {r["status"] for r in matching}
            proven = bool(matching) and all(s in ("pass", "expected-unsupported") for s in statuses)
            per_os[os_name] = {
                "proven": proven,
                "test_ids": sorted({r["test_id"] for r in matching}),
                "statuses": sorted(statuses),
            }
        req_summary[req_id] = per_os

    dataset_obj = {
        "schema_version": "1.0",
        "label": label,
        "product_sha": product_sha,
        "suite_sha": suite_sha,
        "records": records,
    }
    validate_instance(dataset_obj, dataset_schema, "dataset.json")

    meta_obj = {
        "schema_version": "1.0",
        "label": label,
        "product_sha": product_sha,
        "suite_sha": suite_sha,
        "matrix_sha256": matrix_sha256(matrix_path),
        "run_ids": sorted(run_ids),
        "cell_count": len(cell_summaries),
        "record_count": len(records),
        "runner_images": runner_images,
        "tool_versions_by_cell": tool_versions_by_cell,
        "status_totals": dict(sorted(Counter(r["status"] for r in records).items())),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    artifacts = {
        "dataset.json": dataset_obj,
        "matrix.json": {"schema_version": "1.0", "cells": cell_summaries},
        "requirements.json": {"schema_version": "1.0", "requirements": req_summary},
        "meta.json": meta_obj,
    }

    manifest_files: dict[str, str] = {}
    for fname, obj in artifacts.items():
        encoded = (json.dumps(obj, indent=2) + "\n").encode("utf-8")
        leaks = find_redaction_leaks(encoded.decode("utf-8"))
        if leaks:
            raise AggregateError(f"Redaction scan failed for {fname}: {leaks}")
        (output_dir / fname).write_bytes(encoded)
        manifest_files[fname] = _sha256_bytes(encoded)

    manifest_obj = {"schema_version": "1.0", "files": manifest_files}
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest_obj, indent=2) + "\n", encoding="utf-8"
    )
    return meta_obj


def format_summary_markdown(matrix_json: dict[str, Any]) -> str:
    lines = [
        "### Proof Matrix Summary",
        "",
        "| Cell | OS | Pass | Fail | Err | Skip | Status |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for c in matrix_json["cells"]:
        cnt = c["counts"]
        status = "PASS" if c["passed"] else "FAIL"
        lines.append(
            f"| `{c['cell_id']}` | `{c['os']}` | {cnt.get('pass', 0)} | {cnt.get('fail', 0)} "
            f"| {cnt.get('error', 0)} | {cnt.get('skipped', 0)} | **{status}** |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Aggregate proof result JSON files into a dataset."
    )
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    parser.add_argument("--planned-cells", type=Path, default=None)
    parser.add_argument("--label", default="local")
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--summary-file", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        meta = aggregate_results(
            input_dir=args.input,
            output_dir=args.output,
            matrix_path=args.matrix,
            planned_cells_path=args.planned_cells,
            label=args.label,
            require_complete=not args.allow_incomplete,
        )
    except AggregateError as exc:
        sys.stderr.write(f"aggregate error: {exc}\n")
        return 1

    matrix_obj = json.loads((args.output / "matrix.json").read_text(encoding="utf-8"))
    summary_md = format_summary_markdown(matrix_obj)
    if args.summary_file:
        args.summary_file.write_text(summary_md, encoding="utf-8")
    sys.stdout.write(summary_md)
    any_fail = meta["status_totals"].get("fail", 0) > 0 or meta["status_totals"].get("error", 0) > 0
    return 1 if any_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
