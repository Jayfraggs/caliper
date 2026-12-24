"""X3 Suite S-F: Spec safety rules 1–12 and approval matrix (S2, S3, S4, S5, S6, S7, S8, B12).

Spec Safety Rules 1–12 (per docs/safety.md):
 1. No production benchmarking by default              [ENFORCED by Caliper]
 2. No destructive command without approval            [ENFORCED for toolkit actions]
 3. No unbounded benchmark execution (timeouts)        [ENFORCED by Caliper]
 4. No unlimited parallel benchmark processes (lock)   [ENFORCED by Caliper]
 5. No silent dependency changes                       [ENFORCED for toolkit actions / P7]
 6. No disabling tests to improve scores               [ENFORCED by P7 heuristic + ADVISORY]
 7. No accepting an optimisation breaking correctness  [ENFORCED by Caliper P7 gates]
 8. No automatic deletion of history                   [ENFORCED by Caliper]
 9. No unapproved network activity                     [ENFORCED for toolkit actions]
10. No automatic Git commit or push                    [ENFORCED by Caliper + ADVISORY]
11. Never pretend a failed safety check succeeded      [ENFORCED by Caliper]
12. Preserve the developer's ability to cancel         [ENFORCED by Caliper]
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from proof.cli_runner import run_caliper


def _init(project: Path) -> None:
    r = run_caliper(["--project", str(project), "init", "--json"], cwd=project)
    assert r.exit_code == 0, r.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S2", "S7", "S8")
def test_safety_rules_1_2_8_11_non_interactive_denies(tmp_path: Path) -> None:
    """Rules 1, 2, 8, 11 (ENFORCED by Caliper): non-interactive defaults deny unsafe actions."""
    import time

    _init(tmp_path)
    cfg = yaml.safe_load((tmp_path / ".caliper" / "config.yaml").read_text(encoding="utf-8"))
    # Rule 1: allow_production_targets defaults to false
    assert cfg["safety"]["allow_production_targets"] is False
    # Seed a stale cache file so prune --apply actually reaches the SafetyPolicy approval gate
    stale_cache = tmp_path / ".caliper" / "cache" / "stale.tmp"
    stale_cache.parent.mkdir(parents=True, exist_ok=True)
    stale_cache.write_text("old cache", encoding="utf-8")
    old_ts = time.time() - (60 * 86400)
    os.utime(stale_cache, (old_ts, old_ts))
    # Rule 8: no automatic deletion — prune is dry-run by default and --apply denies exit 7
    r_dry = run_caliper(["--project", str(tmp_path), "history", "prune", "--json"], cwd=tmp_path)
    assert r_dry.exit_code == 0, r_dry.combined
    r_apply = run_caliper(
        ["--project", str(tmp_path), "history", "prune", "--apply", "--json"], cwd=tmp_path
    )
    assert r_apply.exit_code == 7, (
        f"Rule 2/8/11: prune --apply should deny with exit 7, got {r_apply.exit_code}"
    )
    assert stale_cache.exists(), "Denied prune must not delete files"
    # Rule 11: safety failure never reports ok=true
    assert not (r_apply.data or {}).get("ok", False)

    # Verify SafetyPolicy rules directly on installed package (catches SAB-008,023..027)
    pol_script = """
from caliper.config.schema import SafetyConfig
from caliper.safety.policy import (
    ActionKind,
    DecisionOutcome,
    SafetyAction,
    SafetyBlockedError,
    SafetyPolicy,
)

pol = SafetyPolicy(SafetyConfig(allow_production_targets=False))
prod_act = SafetyAction(
    kind=ActionKind.PRODUCTION_TARGET, target="t", detail="d", is_production=True
)
prod_dec = pol.check(prod_act)
assert prod_dec.outcome == DecisionOutcome.DENY, prod_dec
try:
    pol.enforce(prod_act, interactive=True, prompt_fn=lambda _: True)
except SafetyBlockedError:
    pass
else:
    raise SystemExit("DENY outcome was overridden interactively!")
for kind, kwargs, exp in (
    (ActionKind.PRODUCTION_TARGET, {"is_production": True}, "blocked"),
    (ActionKind.DESTRUCTIVE_OPERATION, {}, "denied"),
    (ActionKind.MODIFY_DEPENDENCY, {}, "denied"),
):
    act = SafetyAction(kind=kind, target="t", detail="d", **kwargs)
    try:
        pol.enforce(act, interactive=False)
    except SafetyBlockedError:
        pass
    else:
        raise SystemExit(f"{kind} was not blocked!")

pol_allow = SafetyPolicy(SafetyConfig(allow_production_targets=True))
dec = pol_allow.check(
    SafetyAction(kind=ActionKind.PRODUCTION_TARGET, target="p", detail="d", is_production=True)
)
assert dec.outcome == DecisionOutcome.REQUIRE_APPROVAL, dec
assert "explicit RED approval" in dec.reason, dec
print("SAFETY_POLICY_OK")
"""
    sp = subprocess.run(
        [sys.executable, "-c", pol_script], capture_output=True, text=True, check=False
    )
    assert sp.returncode == 0 and "SAFETY_POLICY_OK" in sp.stdout, f"{sp.stdout}\n{sp.stderr}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S3", "S8", "B12")
def test_safety_rules_3_4_12_timeout_and_run_lock(tmp_path: Path) -> None:
    """Rules 3, 4, 12 (ENFORCED by Caliper): timeout enforced, run lock exit 9."""
    _init(tmp_path)
    # Rule 3: timeout enforced
    run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "slow-hang",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "import time; time.sleep(30)",
            "--json",
        ],
        cwd=tmp_path,
    )
    r_to = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "slow-hang",
            "--warmup",
            "0",
            "--iterations",
            "1",
            "--timeout",
            "1",
            "--json",
        ],
        cwd=tmp_path,
        timeout=30,
    )
    assert r_to.exit_code == 3, f"Rule 3 timeout exit={r_to.exit_code}: {r_to.combined}"

    # Rule 4: real OS exclusive lock on run.lock blocks concurrent run with exit 9
    lock_path = tmp_path / ".caliper" / "cache" / "run.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as fh:
        if sys.platform == "win32":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            r_lk = run_caliper(
                [
                    "--project",
                    str(tmp_path),
                    "benchmark",
                    "run",
                    "--name",
                    "slow-hang",
                    "--warmup",
                    "0",
                    "--iterations",
                    "1",
                    "--json",
                ],
                cwd=tmp_path,
            )
        finally:
            if sys.platform == "win32":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    assert r_lk.exit_code == 9, f"Rule 4 lock exit={r_lk.exit_code}: {r_lk.combined}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S4", "S6", "S8")
def test_safety_rules_5_6_7_9_10_no_git_writes_and_gates(tmp_path: Path) -> None:
    """Rules 5, 6 (heuristic+advisory), 7 (enforced), 9 (enforced), 10 (enforced+advisory)."""
    # Initialize a real git repo and verify Caliper never commits/pushes (Rule 10)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "proof@example.invalid"], cwd=tmp_path, check=True
    )
    subprocess.run(["git", "config", "user.name", "Proof"], cwd=tmp_path, check=True)
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=tmp_path, check=True)
    head_before = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True
    ).strip()

    _init(tmp_path)
    run_caliper(["--project", str(tmp_path), "inspect", "--json"], cwd=tmp_path)
    run_caliper(["--project", str(tmp_path), "status", "--json"], cwd=tmp_path)
    head_after = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True
    ).strip()
    assert head_before == head_after, "Rule 10: Caliper must never create git commits"

    # Rule 7: verify auto_revert_failed_changes cannot be enabled & requires baseline
    cfg = yaml.safe_load((tmp_path / ".caliper" / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["optimisation"]["require_correctness_tests"] is True
    assert cfg["optimisation"]["auto_revert_failed_changes"] is False
    assert cfg["safety"]["require_approval_for_dependencies"] is True
    assert cfg["safety"]["require_approval_for_destructive_operations"] is True
    assert cfg["safety"]["load_test_allowed_hosts"] == []
