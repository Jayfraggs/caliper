"""Load, validate, and expand `proof/matrix.yaml` into concrete CI cells."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from proof.schema_validate import load_schema, validate_instance

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MATRIX = ROOT / "proof" / "matrix.yaml"
MATRIX_SCHEMA = ROOT / "proof" / "schema" / "matrix.schema.json"


def load_matrix(path: Path = DEFAULT_MATRIX) -> dict[str, Any]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    schema = load_schema(MATRIX_SCHEMA)
    validate_instance(raw, schema)
    if not isinstance(raw, dict):
        raise ValueError("Matrix must be a mapping.")
    # Cross-check references
    runner_ids = {r["id"] for r in raw["runners"]}
    for lang_name, lang in raw["languages"].items():
        for entry in lang.get("allowed_absent", []):
            unknown = set(entry["runners"]) - runner_ids
            if unknown:
                raise ValueError(
                    f"languages.{lang_name}.allowed_absent references unknown runners: "
                    f"{sorted(unknown)}"
                )
    return raw


def matrix_sha256(path: Path = DEFAULT_MATRIX) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_cells(
    matrix: dict[str, Any],
    *,
    areas: list[str] | None = None,
    languages: list[str] | None = None,
    roles: list[str] | None = None,
    os_filter: list[str] | None = None,
    include_canaries: bool = True,
) -> list[dict[str, Any]]:
    """Expand matrix runners, languages, and Python versions into deterministic cells."""
    all_areas = list(matrix["areas"].keys())
    selected_areas = areas if areas else all_areas
    unknown_areas = set(selected_areas) - set(all_areas)
    if unknown_areas:
        raise ValueError(f"Unknown areas: {sorted(unknown_areas)}")

    default_py = str(matrix["default_python"])
    all_langs = list(matrix["languages"].keys())
    selected_langs = languages if languages else all_langs
    unknown_langs = set(selected_langs) - set(all_langs)
    if unknown_langs:
        raise ValueError(f"Unknown languages: {sorted(unknown_langs)}")

    cells: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _add(cell: dict[str, Any]) -> None:
        cid = cell["cell_id"]
        if cid in seen_ids:
            raise ValueError(f"Duplicate cell_id generated: {cid}")
        seen_ids.add(cid)
        cells.append(cell)

    for runner in matrix["runners"]:
        role = runner["role"]
        if role == "canary" and not include_canaries:
            continue
        if roles and role not in roles:
            continue
        if os_filter and runner["os"] not in os_filter:
            continue

        if role == "gating":
            for lang in selected_langs:
                cell_areas = _areas_for_cell(
                    matrix,
                    selected_areas,
                    lang=lang,
                    is_default_py=True,
                    is_first_runner=(runner["id"] == "ubuntu-x64"),
                )
                if not cell_areas:
                    continue
                _add(
                    {
                        "cell_id": f"{runner['id']}--{lang}--py{default_py}",
                        "runner_id": runner["id"],
                        "runner_label": runner["label"],
                        "os": runner["os"],
                        "arch": runner["arch"],
                        "role": role,
                        "language": lang,
                        "python": default_py,
                        "areas": cell_areas,
                    }
                )
            # Additional Python versions run on the python cell
            if "python" in selected_langs:
                for pyver in matrix["python_versions"]:
                    if str(pyver) == default_py:
                        continue
                    cell_areas = [a for a in selected_areas if a in ("canary", "platform")]
                    if not cell_areas:
                        continue
                    _add(
                        {
                            "cell_id": f"{runner['id']}--python--py{pyver}",
                            "runner_id": runner["id"],
                            "runner_label": runner["label"],
                            "os": runner["os"],
                            "arch": runner["arch"],
                            "role": role,
                            "language": "python",
                            "python": str(pyver),
                            "areas": cell_areas,
                        }
                    )
        else:
            # Canary runners verify python provisioning + canary areas only
            if "python" not in selected_langs:
                continue
            cell_areas = [a for a in selected_areas if a == "canary"]
            if not cell_areas:
                continue
            _add(
                {
                    "cell_id": f"{runner['id']}--python--py{default_py}",
                    "runner_id": runner["id"],
                    "runner_label": runner["label"],
                    "os": runner["os"],
                    "arch": runner["arch"],
                    "role": role,
                    "language": "python",
                    "python": default_py,
                    "areas": cell_areas,
                }
            )
    return cells


def _areas_for_cell(
    matrix: dict[str, Any],
    selected_areas: list[str],
    *,
    lang: str,
    is_default_py: bool,
    is_first_runner: bool,
) -> list[str]:
    result: list[str] = []
    for area_name in selected_areas:
        scope = matrix["areas"][area_name]["scope"]
        include = (
            scope == "per_cell"
            or (scope == "per_os" and lang == "python" and is_default_py)
            or (scope == "once" and lang == "python" and is_default_py and is_first_runner)
            or (scope == "canary_only" and area_name == "canary")
        )
        if include:
            result.append(area_name)
    return result


def format_cells_markdown(cells: list[dict[str, Any]]) -> str:
    lines = [
        "| Cell ID | Runner | OS/Arch | Lang | Python | Role | Areas |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for c in cells:
        lines.append(
            f"| `{c['cell_id']}` | `{c['runner_label']}` | `{c['os']}/{c['arch']}` "
            f"| `{c['language']}` | `{c['python']}` | `{c['role']}` | `{','.join(c['areas'])}` |"
        )
    lines.append("")
    lines.append(f"Total planned cells: **{len(cells)}**")
    return "\n".join(lines)


def _csv(val: str | None) -> list[str] | None:
    if not val:
        return None
    items = [item.strip() for item in val.split(",") if item.strip()]
    return items or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate proof/matrix.yaml and emit planned cells."
    )
    parser.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    parser.add_argument("--areas", default=None, help="Comma-separated areas (default: all).")
    parser.add_argument("--languages", default=None, help="Comma-separated languages.")
    parser.add_argument("--roles", default=None, help="Comma-separated roles (gating,canary).")
    parser.add_argument("--os", dest="os_filter", default=None, help="Comma-separated OS names.")
    parser.add_argument("--no-canaries", action="store_true")
    parser.add_argument(
        "--format", choices=("json", "markdown", "github-output"), default="markdown"
    )
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    matrix = load_matrix(args.matrix)
    cells = generate_cells(
        matrix,
        areas=_csv(args.areas),
        languages=_csv(args.languages),
        roles=_csv(args.roles),
        os_filter=_csv(args.os_filter),
        include_canaries=not args.no_canaries,
    )

    if args.format == "json":
        text = (
            json.dumps({"cells": cells, "matrix_sha256": matrix_sha256(args.matrix)}, indent=2)
            + "\n"
        )
    elif args.format == "github-output":
        payload = json.dumps({"include": cells}, separators=(",", ":"))
        text = f"matrix={payload}\ncell_count={len(cells)}\n"
    else:
        text = format_cells_markdown(cells) + "\n"

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
