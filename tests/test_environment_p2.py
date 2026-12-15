"""Tests for extended environment and graceful git inspection (P2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from caliper.environment import capture_full_environment, inspect_git


def test_capture_full_environment_reports_null_with_reason(tmp_path: Path) -> None:
    env = capture_full_environment(tmp_path)
    assert env["os_name"] in {"linux", "windows", "macos"}
    assert env["power_thermal_state"] is None
    assert "power_thermal_state" in env["missing_reasons"]
    assert isinstance(env["runtimes"], dict)


def test_inspect_git_outside_repo_and_when_git_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outside = inspect_git(tmp_path)
    assert outside["is_repo"] is False

    monkeypatch.setattr("caliper.environment.git_info.find_executable", lambda _name: None)
    no_git = inspect_git(tmp_path)
    assert no_git["available"] is False
    assert no_git["is_repo"] is False
