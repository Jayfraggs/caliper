"""X5 C-1: Signals and cancellation (SIGINT, SIGTERM, SIGKILL / Windows CTRL_BREAK) (B12, S9)."""

from __future__ import annotations

import contextlib
import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from proof.chaos_invariants import (
    check_no_false_completed_runs,
    check_protected_unchanged,
    check_validate_clean_or_documented,
    snapshot_protected_store,
)
from proof.cli_runner import find_caliper_exe, run_caliper

SEED = 20261223


def _setup_project(project: Path) -> None:
    r = run_caliper(["--project", str(project), "init", "--json"], cwd=project)
    assert r.exit_code == 0, r.combined
    r_new = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "new",
            "--name",
            "sig-spin",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "import time; time.sleep(0.08)",
            "--json",
        ],
        cwd=project,
    )
    assert r_new.exit_code == 0, r_new.combined
    # Create one known-good baseline run so we can assert it is untouched by later kills
    r_base = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "run",
            "--name",
            "sig-spin",
            "--warmup",
            "0",
            "--iterations",
            "2",
            "--save-baseline",
            "--json",
        ],
        cwd=project,
    )
    assert r_base.exit_code in (0, 6), r_base.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("B12", "S9")
def test_c1_seeded_signal_interruptions_preserve_invariants(tmp_path: Path) -> None:
    """Send seeded signals during benchmark runs; assert invariants after every kill.

    Windows uses CREATE_NEW_PROCESS_GROUP + CTRL_BREAK_EVENT / terminate fallback.
    """
    _setup_project(tmp_path)
    before = snapshot_protected_store(tmp_path)
    exe = find_caliper_exe()
    rng = random.Random(SEED)
    default_trials = 15 if sys.platform == "win32" else 20
    trials = int(os.environ.get("CALIPER_CHAOS_TRIALS", str(default_trials)))

    for trial in range(trials):
        delay = rng.uniform(0.05, 0.45)
        kwargs: dict[str, object] = {
            "cwd": tmp_path,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "env": dict(os.environ, NO_COLOR="1"),
        }
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
        proc = subprocess.Popen(
            [
                exe,
                "--project",
                str(tmp_path),
                "benchmark",
                "run",
                "--name",
                "sig-spin",
                "--warmup",
                "2",
                "--iterations",
                "20",
                "--json",
            ],
            **kwargs,  # type: ignore[arg-type]
        )
        time.sleep(delay)
        if proc.poll() is None:
            if sys.platform == "win32":
                sig_name = rng.choice(["CTRL_BREAK", "TERMINATE"])
                if sig_name == "CTRL_BREAK":
                    try:
                        proc.send_signal(signal.CTRL_BREAK_EVENT)  # type: ignore[attr-defined]
                    except OSError:
                        proc.terminate()
                else:
                    proc.terminate()
            else:
                sig = rng.choice([signal.SIGINT, signal.SIGTERM, signal.SIGKILL])
                sig_name = sig.name
                with contextlib.suppress(ProcessLookupError):
                    proc.send_signal(sig)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        else:
            sig_name = "EXITED_EARLY"

        errs = check_protected_unchanged(tmp_path, before)
        errs.extend(check_no_false_completed_runs(tmp_path))
        assert not errs, f"trial={trial} seed={SEED} delay={delay:.3f} sig={sig_name}: {errs}"

    # Final store validation must pass or report cleanly with no traceback and lock released
    v_errs = check_validate_clean_or_documented(tmp_path)
    assert not v_errs, f"Post-signal validate violations (seed={SEED}): {v_errs}"
    # Confirm lock is not left stuck: a short run must not fail with exit 9
    after = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "sig-spin",
            "--warmup",
            "0",
            "--iterations",
            "2",
            "--json",
        ],
        cwd=tmp_path,
        timeout=30,
    )
    assert after.exit_code != 9, (
        f"Run lock stuck after signal chaos (seed={SEED}): {after.combined}"
    )
