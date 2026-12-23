"""X5 C-5: Hostile and extreme inputs (seeded fuzz corpus + output flood) (F5, F11, Q4)."""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

from proof.chaos_invariants import check_exit_code_documented, check_no_traceback
from proof.cli_runner import run_caliper

SEED = 424242


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F5", "Q4")
def test_c5_seeded_fuzz_config_and_definitions_never_traceback(tmp_path: Path) -> None:
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0
    cfg = tmp_path / ".caliper" / "config.yaml"
    rng = random.Random(SEED)
    samples = [
        "",
        "null",
        "[]",
        "12345",
        "schema_version: []\n",
        "schema_version: '1.7'\nsafety: 'not-a-dict'\n",
        "schema_version: '1.7'\n" + ("a: 1\n" * 50),
        "schema_version: '0.0'\nfoo: bar\n",
        "::::\t\t[[[{{",
    ]
    # Add 10 seeded random ASCII/YAML-hostile mutations
    alphabet = "abc123:-\n[]{}\"'\\ \t#&*!"
    for _ in range(10):
        samples.append("".join(rng.choice(alphabet) for _ in range(rng.randint(5, 120))))

    for i, payload in enumerate(samples):
        cfg.write_text(payload, encoding="utf-8")
        r = run_caliper(
            ["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path, timeout=20
        )
        assert not check_exit_code_documented(r.exit_code), (
            f"seed={SEED} sample={i}: undocumented exit {r.exit_code}"
        )
        assert not check_no_traceback(r.combined), (
            f"seed={SEED} sample={i}: traceback on config={payload!r}\n{r.combined}"
        )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F5", "F11")
def test_c5_hostile_cli_args_and_large_output_cap(tmp_path: Path) -> None:
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0
    # Hostile option values: very long, dash-prefixed, unicode confusable
    for bad_name in ("-leading-dash", "x" * 200, "a\nb", "ℓatin"):
        r = run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "new",
                "--name",
                bad_name,
                "--command",
                sys.executable,
                "--command",
                "-c",
                "--command",
                "pass",
                "--json",
            ],
            cwd=tmp_path,
            timeout=20,
        )
        assert not check_no_traceback(r.combined), f"Traceback for name={bad_name!r}:\n{r.combined}"

    # Output flood: 5 MB of stdout must not hang or blow memory
    assert (
        run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "new",
                "--name",
                "flood",
                "--command",
                sys.executable,
                "--command",
                "-c",
                "--command",
                "import sys; sys.stdout.write('A' * (5 * 1024 * 1024))",
                "--json",
            ],
            cwd=tmp_path,
        ).exit_code
        == 0
    )
    rf = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "flood",
            "--warmup",
            "0",
            "--iterations",
            "2",
            "--json",
        ],
        cwd=tmp_path,
        timeout=30,
    )
    assert not check_exit_code_documented(rf.exit_code), rf.combined
    assert not check_no_traceback(rf.combined), rf.combined
