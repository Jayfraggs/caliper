"""X4 Group G-4: Locales (Turkish dotless-i, decimal separators) and timezones/DST (F10)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F10")
@pytest.mark.parametrize(
    "tz_name",
    ["UTC", "Asia/Kolkata", "America/New_York"],
)
def test_timestamps_are_utc_across_timezones(tmp_path: Path, tz_name: str) -> None:
    proj = tmp_path / f"tz_{tz_name.replace('/', '_')}"
    proj.mkdir()
    env = {"TZ": tz_name}
    assert run_caliper(["--project", str(proj), "init", "--json"], cwd=proj, env=env).exit_code == 0
    r_new = run_caliper(
        [
            "--project",
            str(proj),
            "benchmark",
            "new",
            "--name",
            "tz-smoke",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=proj,
        env=env,
    )
    assert r_new.exit_code == 0, r_new.combined
    r_run = run_caliper(
        [
            "--project",
            str(proj),
            "benchmark",
            "run",
            "--name",
            "tz-smoke",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
        cwd=proj,
        env=env,
    )
    assert r_run.exit_code == 0, r_run.combined
    assert r_run.data is not None
    run = r_run.data["results"][0]["run"]
    for key in ("started_at", "ended_at"):
        ts = str(run[key])
        assert ts.endswith("Z") or ts.endswith("+00:00"), f"TZ={tz_name} {key} not UTC: {ts!r}"
    # JSON numbers must remain valid dot-decimal JSON
    raw = json.loads(r_run.stdout)
    med = raw["results"][0]["run"]["summaries"]["duration_ms"]["median"]
    assert isinstance(med, (int, float))


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F10")
def test_turkish_and_comma_decimal_locale_env_safe(tmp_path: Path) -> None:
    for loc in ("tr_TR.UTF-8", "de_DE.UTF-8"):
        proj = tmp_path / f"loc_{loc.replace('.', '_')}"
        proj.mkdir()
        env = {"LC_ALL": loc, "LANG": loc}
        r_init = run_caliper(["--project", str(proj), "init", "--json"], cwd=proj, env=env)
        assert r_init.exit_code == 0, f"locale {loc} init failed: {r_init.combined}"
        r_ins = run_caliper(["--project", str(proj), "inspect", "--json"], cwd=proj, env=env)
        assert r_ins.exit_code == 0, f"locale {loc} inspect failed: {r_ins.combined}"
        assert r_ins.data is not None
        r_doc = run_caliper(["--project", str(proj), "doctor", "--json"], cwd=proj, env=env)
        assert r_doc.exit_code == 0, f"locale {loc} doctor failed: {r_doc.combined}"
        assert r_doc.data is not None
