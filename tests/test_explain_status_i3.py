"""Tests for I3: deterministic `caliper explain` and read-only `caliper status`."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from typer.testing import CliRunner

from caliper.cli import app
from caliper.cli.explain_status import (
    EXPLAIN_SCHEMA,
    STATUS_SCHEMA,
    explain_exit_code,
    explain_regression_dict,
    explain_run_dict,
)

runner = CliRunner()
_FORBIDDEN = ("proves", "definitely", "guaranteed")


def test_explain_verdicts_statuses_and_exit_codes_forbid_overclaims() -> None:
    for verdict in ("PASS", "WARNING", "FAIL", "INCONCLUSIVE", "BLOCKED"):
        out = explain_regression_dict(
            {
                "comparison_id": "cmp-demo",
                "verdict": verdict,
                "metric": "duration_ms",
                "change_interval": {"point_pct": 9.0, "lower_pct": 7.1, "upper_pct": 10.8},
                "environment_status": "different",
                "baseline_sample_count": 12,
                "candidate_sample_count": 12,
                "reasons": ["Threshold check triggered."],
            }
        )
        assert out["schema"] == EXPLAIN_SCHEMA
        assert "cmp-demo" in out["sources"]
        blob = json.dumps(out).lower()
        for word in _FORBIDDEN:
            assert word not in blob

    for status in (
        "completed",
        "insufficient_samples",
        "timed_out",
        "interrupted",
        "correctness_failed",
        "failed",
    ):
        rout = explain_run_dict({"id": "run-1", "definition_name": "demo", "status": status})
        assert rout["schema"] == EXPLAIN_SCHEMA
        blob = json.dumps(rout).lower()
        for word in _FORBIDDEN:
            assert word not in blob

    for code in range(10):
        eout = explain_exit_code(code)
        assert eout["schema"] == EXPLAIN_SCHEMA
        blob = json.dumps(eout).lower()
        for word in _FORBIDDEN:
            assert word not in blob


def test_cli_explain_and_status_attention_list(tmp_path: Path) -> None:
    cal = tmp_path / ".caliper"
    (cal / "benchmarks" / "runs").mkdir(parents=True)
    (cal / "baselines" / "demo").mkdir(parents=True)
    (cal / "regressions").mkdir(parents=True)

    (cal / "benchmarks" / "runs" / "run-bad.json").write_text(
        json.dumps({"id": "run-bad", "definition_name": "demo", "status": "failed"}),
        encoding="utf-8",
    )
    old_ts = (datetime.now(UTC) - timedelta(days=45)).isoformat()
    (cal / "baselines" / "demo" / "base-old.json").write_text(
        json.dumps({"id": "base-old", "benchmark_name": "demo", "created_at": old_ts}),
        encoding="utf-8",
    )
    (cal / "regressions" / "cmp-1.json").write_text(
        json.dumps(
            {
                "comparison_id": "cmp-1",
                "metric": "duration_ms",
                "verdict": "FAIL",
                "change_interval": {"point_pct": 12.0, "lower_pct": 8.0, "upper_pct": 15.0},
                "environment_status": "identical",
                "baseline_sample_count": 25,
                "candidate_sample_count": 25,
                "reasons": ["Exceeded 10% fail budget."],
            }
        ),
        encoding="utf-8",
    )

    exp = runner.invoke(app, ["--project", str(tmp_path), "explain", "cmp-1", "--json"])
    assert exp.exit_code == 0, exp.output
    assert json.loads(exp.stdout)["schema"] == EXPLAIN_SCHEMA

    exp_code = runner.invoke(app, ["--project", str(tmp_path), "explain", "--exit-code", "4"])
    assert exp_code.exit_code == 0
    assert "Regression detected" in exp_code.stdout

    st = runner.invoke(app, ["--project", str(tmp_path), "status", "--json"])
    assert st.exit_code == 0, st.output
    data = json.loads(st.stdout)
    assert data["schema"] == STATUS_SCHEMA
    kinds = {a["kind"] for a in data["attention"]}
    assert {"run_issue", "stale_baseline", "regression_verdict"}.issubset(kinds)

    strict = runner.invoke(app, ["--project", str(tmp_path), "status", "--strict"])
    assert strict.exit_code == 6
