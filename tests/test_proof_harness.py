"""Unit tests for the X0 proof harness (isolation, redaction, plugin, aggregator, lint, canary)."""

from __future__ import annotations

import json
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest
import yaml

from proof.aggregate import AggregateError, aggregate_results
from proof.lint import lint_proof_suite
from proof.plan import DEFAULT_MATRIX, generate_cells, load_matrix
from proof.redact import find_redaction_leaks, redact_text
from proof.schema_validate import SchemaValidationError, load_schema, validate_instance

ROOT = Path(__file__).resolve().parent.parent


def _valid_record(
    *,
    cell_id: str = "ubuntu-x64--python--py3.12",
    test_id: str = "tests/proof/canary/test_provisioning_canary.py::test_runner_os_arch_and_python",
    status: str = "pass",
    status_reason: str | None = None,
    product_sha: str = "aaa1111",
    suite_sha: str = "bbb2222",
) -> dict[str, object]:
    return {
        "test_id": test_id,
        "cell_id": cell_id,
        "area": "canary",
        "requirements": ["F10"],
        "os": "linux",
        "arch": "x64",
        "runner_label": "ubuntu-24.04",
        "runner_image_version": "20261220.1.0",
        "language": "python",
        "python": "3.12.16",
        "tool_versions": {"python": "3.12.16"},
        "status": status,
        "status_reason": status_reason,
        "attempts": 1,
        "duration_seconds": 0.12,
        "evidence": [{"command": "python --version", "exit_code": 0, "output_excerpt": "3.12.16"}],
        "run": "12345",
        "job": "canary",
        "attempt": 1,
        "product_sha": product_sha,
        "suite_sha": suite_sha,
        "product_version": "2.0.0rc1",
    }


def _write_cell_bundle(path: Path, cell_id: str, records: list[dict[str, object]]) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "cell_id": cell_id,
                "runner_image_version": "20261220.1.0",
                "run": "12345",
                "records": records,
            }
        ),
        encoding="utf-8",
    )


def test_matrix_loads_and_generates_unique_cells() -> None:
    matrix = load_matrix(DEFAULT_MATRIX)
    cells = generate_cells(matrix)
    ids = [c["cell_id"] for c in cells]
    assert len(ids) == len(set(ids))
    assert len(cells) == 35
    gating = [c for c in cells if c["role"] == "gating"]
    assert len(gating) == 30


def test_redact_text_scrubs_hostile_inputs_and_caps_size() -> None:
    hostile = (
        "user=alice path=/home/alice/project win=C:\\Users\\Alice Smith\\repo "
        "mac=/Users/alice/work tok=ghp_1234567890abcdefghijklmnop "
        "pat=github_pat_1234567890_abcdefghijklmnop aws=AKIAIOSFODNN7EXAMPLE "
        "hdr='Bearer supersecretbearertoken123' MY_API_KEY=secretval999 "
        "email=alice.dev@example.com secret=MY_SUPER_SECRET_42 " + ("X" * 5000)
    )
    redacted = redact_text(hostile, max_chars=600, extra_secrets=["MY_SUPER_SECRET_42"])
    assert "ghp_" not in redacted
    assert "github_pat_" not in redacted
    assert "AKIAIOSFODNN7EXAMPLE" not in redacted
    assert "supersecretbearertoken123" not in redacted
    assert "secretval999" not in redacted
    assert "MY_SUPER_SECRET_42" not in redacted
    assert "alice.dev@example.com" not in redacted
    assert "/home/alice" not in redacted
    assert "/Users/alice" not in redacted
    assert "C:\\Users\\Alice" not in redacted
    assert "[...truncated" in redacted
    assert find_redaction_leaks(redacted) == []


def test_result_schema_requires_reason_for_non_pass_statuses() -> None:
    schema = load_schema(ROOT / "proof" / "schema" / "result.schema.json")
    validate_instance(_valid_record(status="pass"), schema)
    validate_instance(_valid_record(status="skipped", status_reason="approved reason"), schema)
    with pytest.raises(SchemaValidationError):
        validate_instance(_valid_record(status="skipped", status_reason=None), schema)
    with pytest.raises(SchemaValidationError):
        validate_instance(_valid_record(status="expected-unsupported", status_reason=""), schema)


def test_aggregate_merges_valid_and_rejects_malformed_duplicate_missing(tmp_path: Path) -> None:
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    in_dir.mkdir()
    _write_cell_bundle(in_dir / "c1.json", "cell-a", [_valid_record(cell_id="cell-a")])
    planned = tmp_path / "planned.json"
    planned.write_text(json.dumps({"cells": [{"cell_id": "cell-a"}]}), encoding="utf-8")

    meta = aggregate_results(
        input_dir=in_dir,
        output_dir=out_dir,
        planned_cells_path=planned,
        label="test-ds",
    )
    assert meta["record_count"] == 1
    for fname in ("dataset.json", "matrix.json", "requirements.json", "meta.json", "manifest.json"):
        assert (out_dir / fname).is_file()

    # Missing planned cell rejected
    planned.write_text(
        json.dumps({"cells": [{"cell_id": "cell-a"}, {"cell_id": "cell-b"}]}), encoding="utf-8"
    )
    with pytest.raises(AggregateError, match="Missing planned cells"):
        aggregate_results(input_dir=in_dir, output_dir=tmp_path / "o2", planned_cells_path=planned)

    # Duplicate cell rejected
    dup_dir = tmp_path / "dup"
    dup_dir.mkdir()
    _write_cell_bundle(dup_dir / "a.json", "cell-a", [_valid_record(cell_id="cell-a")])
    _write_cell_bundle(dup_dir / "b.json", "cell-a", [_valid_record(cell_id="cell-a")])
    with pytest.raises(AggregateError, match="Duplicate cell_id"):
        aggregate_results(input_dir=dup_dir, output_dir=tmp_path / "o3", require_complete=False)

    # Malformed record rejected
    bad_dir = tmp_path / "bad"
    bad_dir.mkdir()
    bad_rec = _valid_record(cell_id="cell-a")
    del bad_rec["product_sha"]
    _write_cell_bundle(bad_dir / "bad.json", "cell-a", [bad_rec])
    with pytest.raises(SchemaValidationError):
        aggregate_results(input_dir=bad_dir, output_dir=tmp_path / "o4", require_complete=False)

    # Unredacted leak rejected
    leak_dir = tmp_path / "leak"
    leak_dir.mkdir()
    leak_rec = _valid_record(cell_id="cell-a")
    leak_rec["evidence"] = [
        {"command": "echo", "exit_code": 0, "output_excerpt": "contact leak@example.com"}
    ]
    _write_cell_bundle(leak_dir / "leak.json", "cell-a", [leak_rec])
    with pytest.raises(AggregateError, match="Redaction scan failed"):
        aggregate_results(input_dir=leak_dir, output_dir=tmp_path / "o5", require_complete=False)


def test_lint_passes_real_suite_and_catches_violations(tmp_path: Path) -> None:
    res = lint_proof_suite()
    assert res["errors"] == []
    assert res["test_count"] >= 3

    bad_dir = tmp_path / "bad_proof"
    bad_dir.mkdir()
    (bad_dir / "test_bad.py").write_text(
        "import pytest\nimport caliper.cli\ndef test_missing_markers():\n    pytest.skip('nope')\n",
        encoding="utf-8",
    )
    bad = lint_proof_suite(tests_dir=bad_dir, root=tmp_path)
    joined = "\n".join(bad["errors"])
    assert "disallowed internal import" in joined
    assert "bare pytest.skip()" in joined
    assert "missing @pytest.mark.proof" in joined
    assert "missing @pytest.mark.requirement" in joined
    assert "missing scope marker" in joined


def test_canary_fails_on_missing_declared_tool_never_skips(tmp_path: Path) -> None:
    broken_matrix = load_matrix(DEFAULT_MATRIX)
    broken_matrix["languages"]["python"]["tools"].append(
        {
            "name": "definitely-missing-tool-x0",
            "command": ["definitely-missing-tool-x0", "--version"],
            "version_regex": "([0-9]+\\.[0-9]+)",
            "min_version": "1.0",
        }
    )
    broken_path = tmp_path / "broken-matrix.yaml"
    broken_path.write_text(yaml.safe_dump(broken_matrix), encoding="utf-8")
    out_json = tmp_path / "canary-out.json"

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "proof.plugin",
            "-m",
            "proof",
            "-k",
            "test_cell_tools_present_and_meet_minimum_versions",
            "--proof-output",
            str(out_json),
            "--proof-matrix",
            str(broken_path),
            "--proof-language",
            "python",
            "--proof-cell",
            "ubuntu-x64--python--py3.12",
            str(ROOT / "tests" / "proof" / "canary"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(payload["records"]) == 1
    assert payload["records"][0]["status"] == "fail"
    assert "definitely-missing-tool-x0" in payload["records"][0]["status_reason"]


def test_wheel_and_sdist_exclude_proof_suite(tmp_path: Path) -> None:
    pytest.importorskip("build")
    dist_dir = tmp_path / "dist"
    proc = subprocess.run(
        [sys.executable, "-m", "build", "--outdir", str(dist_dir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout

    wheels = list(dist_dir.glob("*.whl"))
    sdists = list(dist_dir.glob("*.tar.gz"))
    assert len(wheels) == 1
    assert len(sdists) == 1

    forbidden_prefixes = ("proof/", "tests/proof/", "fixtures/proof/", "docs/proof/")
    with zipfile.ZipFile(wheels[0]) as zf:
        bad = [n for n in zf.namelist() if n.startswith(forbidden_prefixes)]
        assert bad == [], f"Wheel unexpectedly contains proof files: {bad}"

    with tarfile.open(sdists[0], "r:gz") as tf:
        bad_sdist: list[str] = []
        for member in tf.getmembers():
            parts = member.name.split("/", 1)
            rel = parts[1] if len(parts) == 2 else parts[0]
            if (
                rel.startswith(forbidden_prefixes)
                or rel == ".github/workflows/proof-matrix.yml"
                or rel == "tests/test_proof_harness.py"
            ):
                bad_sdist.append(rel)
        assert bad_sdist == [], f"Sdist unexpectedly contains proof files: {bad_sdist}"
