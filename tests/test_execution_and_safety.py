"""Tests for CommandRunner (L2) and SafetyPolicy (L1)."""

from __future__ import annotations

import ast
import os
import signal
import sys
import threading
import time
from pathlib import Path

import pytest

from caliper.config import SafetyConfig
from caliper.execution import (
    CommandRunner,
    ExecutionClassification,
    ExecutionValidationError,
    find_executable,
    redact_argv,
)
from caliper.safety import (
    ActionKind,
    DecisionOutcome,
    RiskTier,
    SafetyAction,
    SafetyBlockedError,
    SafetyPolicy,
)
from caliper.storage import JsonStorage

SRC_ROOT = Path(__file__).resolve().parent.parent / "src" / "caliper"


def test_only_execution_runner_imports_subprocess() -> None:
    """Enforce that subprocess is only imported in execution/runner.py."""
    offenders: list[str] = []
    for py_file in sorted(SRC_ROOT.rglob("*.py")):
        rel = py_file.relative_to(SRC_ROOT).as_posix()
        if rel == "execution/runner.py":
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Import) and any(a.name == "subprocess" for a in node.names)
            ) or (isinstance(node, ast.ImportFrom) and node.module == "subprocess"):
                offenders.append(rel)
    assert offenders == []


def test_no_shell_metacharacters_passed_literally(tmp_path: Path) -> None:
    runner = CommandRunner(tmp_path)
    payload = "hello; echo pwned & | $(whoami)"
    res = runner.run([sys.executable, "-c", "import sys; print(sys.argv[1])", payload])
    assert res.classification == ExecutionClassification.OK
    assert res.stdout.strip() == payload


def test_cwd_outside_project_root_rejected(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    outside = tmp_path / "outside"
    proj.mkdir()
    outside.mkdir()
    runner = CommandRunner(proj)
    with pytest.raises(ExecutionValidationError, match="outside project root"):
        runner.run([sys.executable, "-c", "print(1)"], cwd=outside)


@pytest.mark.platform
def test_find_executable_does_not_resolve_symlink(tmp_path: Path) -> None:
    if sys.platform == "win32":
        pytest.skip("POSIX symlink test")
    real_bin = tmp_path / "real_python"
    real_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    real_bin.chmod(0o755)
    venv_dir = tmp_path / "venv" / "bin"
    venv_dir.mkdir(parents=True)
    venv_link = venv_dir / "python"
    venv_link.symlink_to(real_bin)

    found = find_executable(venv_link)
    assert found == venv_link
    assert found != real_bin


def _process_alive(pid: int) -> bool:
    """Return True if *pid* exists and is not a zombie process."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat_path = Path(f"/proc/{pid}/stat")
    if stat_path.is_file():
        try:
            text = stat_path.read_text(encoding="utf-8", errors="ignore")
            rparen = text.rfind(")")
            if rparen != -1:
                state = text[rparen + 2 : rparen + 3]
                if state == "Z":
                    return False
        except OSError:
            return False
    return True


def test_timeout_kills_process_tree(tmp_path: Path) -> None:
    if sys.platform == "win32":
        pytest.skip("POSIX killpg verification; Windows uses taskkill /T /F")
    pid_file = tmp_path / "grandchild.pid"
    script = (
        "import subprocess, sys, time; "
        f"p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
        f"open({str(pid_file)!r}, 'w').write(str(p.pid)); "
        "time.sleep(30)"
    )
    runner = CommandRunner(tmp_path)
    res = runner.run([sys.executable, "-c", script], timeout_seconds=0.4)
    assert res.classification == ExecutionClassification.TIMED_OUT
    assert pid_file.is_file()
    gc_pid = int(pid_file.read_text(encoding="utf-8").strip())
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline and _process_alive(gc_pid):
        time.sleep(0.05)
    assert not _process_alive(gc_pid), f"Grandchild PID {gc_pid} is still alive"


def test_cancellation_keyboard_interrupt_cleans_up_child(tmp_path: Path) -> None:
    if sys.platform == "win32":
        pytest.skip("POSIX SIGINT simulation")
    runner = CommandRunner(tmp_path)
    main_pid = os.getpid()

    def _send_sigint() -> None:
        time.sleep(0.25)
        os.kill(main_pid, signal.SIGINT)

    t = threading.Thread(target=_send_sigint, daemon=True)
    t.start()
    res = runner.run([sys.executable, "-c", "import time; time.sleep(10)"], timeout_seconds=5.0)
    t.join(timeout=1.0)
    assert res.classification == ExecutionClassification.CANCELLED


def test_output_truncation_env_keys_and_redaction(tmp_path: Path) -> None:
    runner = CommandRunner(tmp_path, max_output_bytes=32)
    res = runner.run(
        [sys.executable, "-c", "import os; print('A' * 100); print(os.environ['CALIPER_TEST'])"],
        env_overrides={"CALIPER_TEST": "val"},
    )
    assert res.stdout_truncated is True
    assert res.stdout_bytes > 32
    assert res.env_keys_set == ("CALIPER_TEST",)
    assert redact_argv(["--token=secret123", "API_KEY=xyz"]) == [
        "--token=<REDACTED>",
        "API_KEY=<REDACTED>",
    ]


def test_safety_policy_tiers_and_approvals(tmp_path: Path) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    storage.ensure_layout()
    history_path = tmp_path / ".caliper" / "history" / "events.jsonl"
    policy = SafetyPolicy(SafetyConfig(), storage=storage, history_path=history_path)

    # Production is denied
    prod = SafetyAction(kind=ActionKind.PRODUCTION_TARGET, target="prod-db")
    assert policy.check(prod).outcome == DecisionOutcome.DENY
    with pytest.raises(SafetyBlockedError):
        policy.enforce(prod, interactive=False)

    # Dependency modification requires approval; non-interactive default denies
    dep = SafetyAction(kind=ActionKind.MODIFY_DEPENDENCY, target="pyproject.toml")
    dec = policy.check(dep)
    assert dec.outcome == DecisionOutcome.REQUIRE_APPROVAL
    assert dec.tier == RiskTier.AMBER
    with pytest.raises(SafetyBlockedError):
        policy.enforce(dep, interactive=False)

    # Explicit scope token approves and logs
    dep_approved = SafetyAction(
        kind=ActionKind.MODIFY_DEPENDENCY,
        target="pyproject.toml",
        approval_token="modify_dependency:pyproject.toml",
    )
    assert policy.enforce(dep_approved, interactive=False).outcome == DecisionOutcome.ALLOW

    # Interactive approval logs to history
    net = SafetyAction(kind=ActionKind.NETWORK_ACCESS, target="https://example.com")
    assert policy.enforce(net, interactive=True, prompt_fn=lambda _: True).outcome == (
        DecisionOutcome.ALLOW
    )

    records, warnings = storage.read_jsonl(history_path)
    assert warnings == []
    assert len(records) == 2
    assert all(r["event"] == "approval" for r in records)


@pytest.mark.parametrize(
    ("kind", "target", "interactive", "approved", "expected_allow"),
    [
        # GREEN always allowed within scope
        (ActionKind.RUN_COMMAND, "python3", False, False, True),
        (ActionKind.RUN_COMMAND, "python3", True, False, True),
        # AMBER requires explicit token or interactive confirmation
        (ActionKind.MODIFY_DEPENDENCY, "pyproject.toml", False, False, False),
        (ActionKind.MODIFY_DEPENDENCY, "pyproject.toml", False, True, True),
        (ActionKind.MODIFY_DEPENDENCY, "pyproject.toml", True, False, False),
        (ActionKind.MODIFY_DEPENDENCY, "pyproject.toml", True, True, True),
        # RED production target is denied by default
        (ActionKind.PRODUCTION_TARGET, "prod-db", False, False, False),
        (ActionKind.PRODUCTION_TARGET, "prod-db", True, True, False),
    ],
)
def test_safety_approval_matrix(
    tmp_path: Path,
    kind: ActionKind,
    target: str,
    interactive: bool,
    approved: bool,
    expected_allow: bool,
) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    storage.ensure_layout()
    policy = SafetyPolicy(
        SafetyConfig(),
        storage=storage,
        history_path=tmp_path / ".caliper" / "history" / "events.jsonl",
    )
    token = f"{kind.value}:{target}" if (not interactive and approved) else None
    action = SafetyAction(kind=kind, target=target, approval_token=token)
    if expected_allow:
        dec = policy.enforce(action, interactive=interactive, prompt_fn=lambda _: approved)
        assert dec.outcome == DecisionOutcome.ALLOW
    else:
        with pytest.raises(SafetyBlockedError):
            policy.enforce(action, interactive=interactive, prompt_fn=lambda _: approved)
