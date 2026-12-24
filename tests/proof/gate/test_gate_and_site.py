"""Unit tests for the X12 publish gate (13 rules) and static proof site generator."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from proof.gate import evaluate_gate, scan_external_resources, scan_privacy
from proof.site.build import build_site


def _write_dataset(directory: Path, records: list[dict[str, object]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    ds_bytes = json.dumps({"records": records}, indent=2).encode("utf-8")
    (directory / "dataset.json").write_bytes(ds_bytes)
    manifest = {
        "schema_version": "1.0",
        "files": {"dataset.json": hashlib.sha256(ds_bytes).hexdigest()},
    }
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _make_clean_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    before = tmp_path / "before"
    after = tmp_path / "after"
    site = tmp_path / "site"
    _write_dataset(
        before,
        [
            {
                "cell_id": "ubuntu-x64--python--py3.12",
                "area": "scenario",
                "test_id": "test_a",
                "status": "fail",
                "requirements": ["F1"],
                "os": "ubuntu",
                "product_sha": "aaa1111",
                "suite_sha": "sss9999",
            }
        ],
    )
    for i in (1, 2, 3):
        _write_dataset(
            after / f"run-{i}",
            [
                {
                    "cell_id": "ubuntu-x64--python--py3.12",
                    "area": "scenario",
                    "test_id": "test_a",
                    "status": "pass",
                    "attempts": 1,
                    "requirements": ["F1"],
                    "os": "ubuntu",
                    "product_sha": "bbb2222",
                    "suite_sha": "sss9999",
                }
            ],
        )
    site.mkdir(parents=True, exist_ok=True)
    (site / "methodology.html").write_text(
        "<html><body><p>Not proven: external agents</p></body></html>", encoding="utf-8"
    )
    return before, after, site


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_passes_clean_fixture(tmp_path: Path) -> None:
    before, after, site = _make_clean_fixture(tmp_path)
    res = evaluate_gate(
        repo_root=tmp_path,
        before_dir=before,
        after_root=after,
        site_dir=site,
        sabotage_all_caught=True,
        stats_all_met=True,
        surface_all_covered=True,
        allow_skip_freshness=True,
    )
    # Only Rule 10 (GitHub API) is un-run in offline unit test.
    assert [f.rule for f in res.failures] == [10]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_rule_1_integrity_hash_mismatch(tmp_path: Path) -> None:
    before, after, site = _make_clean_fixture(tmp_path)
    (after / "run-1" / "dataset.json").write_text('{"records": []}', encoding="utf-8")
    res = evaluate_gate(repo_root=tmp_path, before_dir=before, after_root=after, site_dir=site)
    assert 1 in [f.rule for f in res.failures]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_rule_3_zero_red_and_rule_4_repetition(tmp_path: Path) -> None:
    before, after, site = _make_clean_fixture(tmp_path)
    _write_dataset(
        after / "run-2",
        [
            {
                "cell_id": "ubuntu-x64--python--py3.12",
                "area": "scenario",
                "test_id": "test_a",
                "status": "fail",
                "attempts": 2,
                "requirements": ["F1"],
                "os": "ubuntu",
                "product_sha": "ccc3333",
                "suite_sha": "sss9999",
            }
        ],
    )
    res = evaluate_gate(repo_root=tmp_path, before_dir=before, after_root=after, site_dir=site)
    rules = {f.rule for f in res.failures}
    assert {3, 4, 5}.issubset(rules)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_rule_9_green_to_red(tmp_path: Path) -> None:
    before, after, site = _make_clean_fixture(tmp_path)
    _write_dataset(
        before,
        [
            {
                "cell_id": "ubuntu-x64--python--py3.12",
                "area": "scenario",
                "test_id": "test_a",
                "status": "pass",
                "requirements": ["F1"],
                "os": "ubuntu",
                "product_sha": "aaa1111",
                "suite_sha": "sss9999",
            }
        ],
    )
    _write_dataset(
        after / "run-3",
        [
            {
                "cell_id": "ubuntu-x64--python--py3.12",
                "area": "scenario",
                "test_id": "test_a",
                "status": "fail",
                "requirements": ["F1"],
                "os": "ubuntu",
                "product_sha": "bbb2222",
                "suite_sha": "sss9999",
            }
        ],
    )
    res = evaluate_gate(repo_root=tmp_path, before_dir=before, after_root=after, site_dir=site)
    assert 9 in [f.rule for f in res.failures]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S9")
def test_privacy_and_external_resource_scanners() -> None:
    assert scan_privacy("path /home/alice/secret", "test.html")
    assert scan_privacy("email bob@company.com", "test.html")
    assert scan_privacy("token ghp_" + "a" * 30, "test.html")
    assert not scan_privacy("path <HOME>/proj proof@example.invalid", "test.html")
    assert scan_external_resources('<script src="https://cdn.example/x.js"></script>', "a.html")
    assert not scan_external_resources(
        '<a href="https://github.com/Jayfraggs/caliper">run</a>', "a.html"
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_site_build_deterministic_and_clean(tmp_path: Path) -> None:
    before, after, _ = _make_clean_fixture(tmp_path)
    comp = after / "comparison.json"
    comp.write_text(
        json.dumps({"counts": {"red->green": 1}, "red_to_green_count": 1, "green_to_red_count": 0}),
        encoding="utf-8",
    )
    out1 = tmp_path / "site1"
    out2 = tmp_path / "site2"
    f1 = build_site(
        before_dir=before, after_dir=after, comparison_path=comp, out_dir=out1, preview=True
    )
    f2 = build_site(
        before_dir=before, after_dir=after, comparison_path=comp, out_dir=out2, preview=True
    )
    assert len(f1) == 12
    assert [p.name for p in f1] == [p.name for p in f2]
    for p1, p2 in zip(f1, f2, strict=True):
        txt1 = p1.read_text(encoding="utf-8")
        assert txt1 == p2.read_text(encoding="utf-8")
        assert "PREVIEW: gate not passed" in txt1
        assert not scan_external_resources(txt1, p1.name)
        assert not scan_privacy(txt1, p1.name)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_rejects_missing_test_tooling_expected_unsupported(tmp_path: Path) -> None:
    before, after, site = _make_clean_fixture(tmp_path)
    _write_dataset(
        after / "run-1",
        [
            {
                "cell_id": "ubuntu-x64--python--py3.12",
                "area": "conformance",
                "test_id": "tests/proof/conformance/test_sj_packaging.py::test_wheel",
                "status": "expected-unsupported",
                "status_reason": "build: missing_dependency — Python build module not installed",
                "requirements": ["Q6"],
                "os": "ubuntu",
                "product_sha": "bbb2222",
                "suite_sha": "sss9999",
            }
        ],
    )
    res = evaluate_gate(repo_root=tmp_path, before_dir=before, after_root=after, site_dir=site)
    assert 3 in [f.rule for f in res.failures]
    r3_msg = next(f.message for f in res.failures if f.rule == 3)
    assert "missing test tooling" in r3_msg


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_rule_7_recomputes_from_sabotage_results(tmp_path: Path) -> None:
    before, after, site = _make_clean_fixture(tmp_path)
    (after / "sabotage.json").write_text(
        json.dumps(
            {
                "product_sha": "bbb2222",
                "total": 42,
                "caught": 42,
                "all_caught": True,
                "results": [{"id": f"SAB-{i:03d}", "status": "caught"} for i in range(1, 40)]
                + [{"id": "SAB-040", "status": "survived"}],
            }
        ),
        encoding="utf-8",
    )
    res = evaluate_gate(
        repo_root=tmp_path,
        before_dir=before,
        after_root=after,
        site_dir=site,
        allow_skip_freshness=True,
    )
    assert 7 in [f.rule for f in res.failures]
    r7_msg = next(f.message for f in res.failures if f.rule == 7)
    assert "39/40" in r7_msg


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_rule_8_requires_full_mode(tmp_path: Path) -> None:
    before, after, site = _make_clean_fixture(tmp_path)
    (after / "stats.json").write_text(
        json.dumps({"ok": True, "mode": "pilot", "criteria_sha256": "abc"}),
        encoding="utf-8",
    )
    res = evaluate_gate(
        repo_root=tmp_path,
        before_dir=before,
        after_root=after,
        site_dir=site,
        allow_skip_freshness=True,
    )
    assert 8 in [f.rule for f in res.failures]
    r8_msg = next(f.message for f in res.failures if f.rule == 8)
    assert "pilot" in r8_msg


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_gate_rules_11_and_13_fail_closed_by_default(tmp_path: Path) -> None:
    before, after, _ = _make_clean_fixture(tmp_path)
    res = evaluate_gate(repo_root=tmp_path, before_dir=before, after_root=after, site_dir=None)
    rules = {f.rule for f in res.failures}
    assert {10, 11, 13}.issubset(rules)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S9")
def test_privacy_scanner_catches_windows_single_backslash_and_bare_home() -> None:
    assert scan_privacy(r"path C:\Users\bob\secret", "test.json")
    assert scan_privacy("path /home/alice", "test.json")
    assert not scan_privacy(r"path C:\Users\<USER>\proj", "test.json")
