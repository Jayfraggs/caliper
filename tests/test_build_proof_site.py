"""Unit tests for the redesigned static proof site builder (scripts/build_proof_site.py)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

from proof.gate import scan_external_resources, scan_privacy


def _load_builder() -> Any:
    path = Path(__file__).resolve().parents[1] / "scripts" / "build_proof_site.py"
    spec = importlib.util.spec_from_file_location("build_proof_site", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_dataset(directory: Path, records: list[dict[str, object]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    ds_bytes = json.dumps({"records": records}, indent=2).encode("utf-8")
    (directory / "dataset.json").write_bytes(ds_bytes)
    manifest = {
        "schema_version": "1.0",
        "files": {"dataset.json": hashlib.sha256(ds_bytes).hexdigest()},
    }
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_build_proof_site_deterministic_clean_and_has_assets(tmp_path: Path) -> None:
    mod = _load_builder()
    before = tmp_path / "before"
    after = tmp_path / "after"
    _write_dataset(
        before,
        [
            {
                "cell_id": "ubuntu-x64--python--py3.12",
                "area": "scenario",
                "test_id": "test_a",
                "status": "fail",
                "requirements": ["F1"],
                "os": "linux",
                "language": "python",
                "product_sha": "aaa1111" + "0" * 33,
                "suite_sha": "sss9999" + "0" * 33,
                "product_version": "2.0.0rc1",
            }
        ],
    )
    _write_dataset(
        after / "run-1",
        [
            {
                "cell_id": "ubuntu-x64--python--py3.12",
                "area": "scenario",
                "test_id": "test_a",
                "status": "pass",
                "requirements": ["F1"],
                "os": "linux",
                "language": "python",
                "product_sha": "bbb2222" + "0" * 33,
                "suite_sha": "sss9999" + "0" * 33,
                "product_version": "2.0.0rc1",
            }
        ],
    )
    comp = after / "comparison.json"
    comp.write_text(
        json.dumps(
            {
                "counts": {"red->green": 1},
                "red_to_green_count": 1,
                "green_to_red_count": 0,
                "suite_sha_identical": True,
            }
        ),
        encoding="utf-8",
    )

    out1 = tmp_path / "site1"
    out2 = tmp_path / "site2"
    f1 = mod.build_site(
        before_dir=before, after_dir=after, comparison_path=comp, out_dir=out1, preview=False
    )
    f2 = mod.build_site(
        before_dir=before, after_dir=after, comparison_path=comp, out_dir=out2, preview=False
    )

    assert len(f1) == 12
    assert [p.name for p in f1] == [p.name for p in f2]
    assert (out1 / "assets" / "caliper.jpeg").is_file()

    for p1, p2 in zip(f1, f2, strict=True):
        txt1 = p1.read_text(encoding="utf-8")
        assert txt1 == p2.read_text(encoding="utf-8")
        assert "PREVIEW: gate not passed" not in txt1
        assert not scan_external_resources(txt1, p1.name)
        assert not scan_privacy(txt1, p1.name)

    meth = (out1 / "methodology.html").read_text(encoding="utf-8").lower()
    assert "not proven" in meth
    prov = (out1 / "provenance.html").read_text(encoding="utf-8")
    assert "aaa1111" in prov and "bbb2222" in prov
