"""Pytest plugin emitting schema-valid proof result records (dev-only, D-51/D-53/D-60)."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

from proof.helpers import reset_test_state, snapshot_test_state
from proof.redact import redact_text
from proof.schema_validate import load_schema, validate_instance

ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS_PATH = ROOT / "proof" / "requirements.yaml"
RESULT_SCHEMA_PATH = ROOT / "proof" / "schema" / "result.schema.json"

VALID_AREAS = (
    "scenario",
    "conformance",
    "platform",
    "chaos",
    "stats",
    "corpus",
    "canary",
    "sabotage",
)


def load_requirement_ids(path: Path = REQUIREMENTS_PATH) -> set[str]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "requirements" not in raw:
        raise ValueError(f"Invalid requirements registry: {path}")
    return {str(row["id"]) for row in raw["requirements"]}


def normalize_os(raw: str | None = None) -> str:
    val = (raw or platform.system()).strip().lower()
    if val.startswith(("linux", "ubuntu")):
        return "linux"
    if val.startswith(("win", "cygwin", "msys")):
        return "windows"
    if val.startswith(("darwin", "mac")):
        return "macos"
    return val


def normalize_arch(raw: str | None = None) -> str:
    val = (raw or platform.machine()).strip().lower()
    if val in ("x86_64", "amd64", "x64"):
        return "x64"
    if val in ("aarch64", "arm64"):
        return "arm64"
    return val


def _git_sha(path: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except OSError:
        pass
    return "unknown"


def _installed_caliper_version() -> str:
    try:
        import importlib.metadata

        return importlib.metadata.version("caliper-perf")
    except Exception:
        return "unknown"


def _infer_area(nodeid: str) -> str:
    parts = nodeid.replace("\\", "/").split("/")
    for area in VALID_AREAS:
        if area in parts:
            return area
    return "conformance"


def _marker_args(item: pytest.Item, name: str) -> list[str]:
    values: list[str] = []
    for mark in item.iter_markers(name=name):
        for arg in mark.args:
            values.append(str(arg))
    return values


def _skip_reason(report: pytest.TestReport) -> str:
    if isinstance(report.longrepr, tuple) and len(report.longrepr) >= 3:
        return str(report.longrepr[2]).removeprefix("Skipped: ").strip() or "skipped"
    return "skipped"


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("proof", "Caliper proof suite options")
    group.addoption("--proof-output", default=None, help="Path to write JSON result bundle.")
    group.addoption("--proof-cell", default="local--python", help="Cell ID from proof/matrix.yaml.")
    group.addoption("--proof-runner-label", default="local", help="Runner label.")
    group.addoption("--proof-os", default=None, help="Declared OS family (linux|windows|macos).")
    group.addoption("--proof-arch", default=None, help="Declared architecture (x64|arm64).")
    group.addoption("--proof-language", default="none", help="Declared fixture language.")
    group.addoption("--proof-python", default=None, help="Declared Python major.minor version.")
    group.addoption("--proof-product-sha", default=None, help="Product commit SHA under test.")
    group.addoption("--proof-suite-sha", default=None, help="Proof suite commit SHA.")
    group.addoption("--proof-expected-version", default=None, help="Expected caliper version.")
    group.addoption(
        "--proof-allow-editable",
        action="store_true",
        help="Allow editable install in canary (local dev only).",
    )
    group.addoption(
        "--proof-retry-timing",
        type=int,
        default=0,
        help="Retries allowed for timing_sensitive tests (max 1).",
    )
    group.addoption(
        "--proof-tool-versions", default=None, help="JSON map of pre-recorded tool versions."
    )
    group.addoption("--proof-matrix", default=None, help="Override path to proof/matrix.yaml.")


class ProofRecorder:
    def __init__(self, config: pytest.Config) -> None:
        self.config = config
        self.output_path = (
            Path(config.getoption("--proof-output")) if config.getoption("--proof-output") else None
        )
        self.cell_id = str(config.getoption("--proof-cell"))
        self.runner_label = str(config.getoption("--proof-runner-label"))
        self.runner_image_version = (
            os.environ.get("ImageVersion")  # noqa: SIM112
            or os.environ.get("RUNNER_IMAGE_VERSION")
            or "unknown"
        )
        self.os_name = normalize_os(config.getoption("--proof-os"))
        self.arch = normalize_arch(config.getoption("--proof-arch"))
        self.language = str(config.getoption("--proof-language"))
        self.python_version = (
            f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        )
        self.product_sha = str(config.getoption("--proof-product-sha") or _git_sha(ROOT))
        self.suite_sha = str(config.getoption("--proof-suite-sha") or _git_sha(ROOT))
        self.product_version = _installed_caliper_version()
        self.run_id = os.environ.get("GITHUB_RUN_ID")
        self.job_id = os.environ.get("GITHUB_JOB")
        self.attempt = int(os.environ.get("GITHUB_RUN_ATTEMPT") or "1")
        self.retry_timing = min(max(int(config.getoption("--proof-retry-timing") or 0), 0), 1)
        raw_tools = config.getoption("--proof-tool-versions")
        self.base_tool_versions: dict[str, str] = json.loads(raw_tools) if raw_tools else {}
        self.records: list[dict[str, Any]] = []
        self.schema = load_schema(RESULT_SCHEMA_PATH)
        self.valid_reqs = load_requirement_ids()

    def build_record(
        self,
        item: pytest.Item,
        *,
        status: str,
        status_reason: str | None,
        attempts: int,
        duration_seconds: float,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        reqs = _marker_args(item, "requirement")
        langs = _marker_args(item, "language")
        lang = langs[0] if langs else self.language
        tool_versions = dict(self.base_tool_versions)
        tool_versions.update(state["tool_versions"])
        record: dict[str, Any] = {
            "test_id": item.nodeid,
            "cell_id": self.cell_id,
            "area": _infer_area(item.nodeid),
            "requirements": reqs,
            "os": self.os_name,
            "arch": self.arch,
            "runner_label": self.runner_label,
            "runner_image_version": self.runner_image_version,
            "language": lang,
            "python": self.python_version,
            "tool_versions": tool_versions,
            "status": status,
            "status_reason": redact_text(status_reason, max_chars=500) if status_reason else None,
            "attempts": attempts,
            "duration_seconds": round(max(duration_seconds, 0.0), 4),
            "evidence": state["evidence"],
            "run": self.run_id,
            "job": self.job_id,
            "attempt": self.attempt,
            "product_sha": self.product_sha,
            "suite_sha": self.suite_sha,
            "product_version": self.product_version,
        }
        validate_instance(record, self.schema)
        return record

    def write(self) -> None:
        if not self.output_path:
            return
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": "1.0",
            "cell_id": self.cell_id,
            "runner_label": self.runner_label,
            "runner_image_version": self.runner_image_version,
            "os": self.os_name,
            "arch": self.arch,
            "language": self.language,
            "python": self.python_version,
            "product_sha": self.product_sha,
            "suite_sha": self.suite_sha,
            "product_version": self.product_version,
            "run": self.run_id,
            "job": self.job_id,
            "attempt": self.attempt,
            "records": self.records,
        }
        self.output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


_RECORDER_KEY: pytest.StashKey[ProofRecorder] = pytest.StashKey()


def pytest_configure(config: pytest.Config) -> None:
    if config.getoption("--proof-output", default=None) or any(
        "proof" in str(arg) for arg in config.args
    ):
        config.stash[_RECORDER_KEY] = ProofRecorder(config)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    recorder = config.stash.get(_RECORDER_KEY, None)
    if recorder is None:
        return
    unknown: list[str] = []
    for item in items:
        if not item.get_closest_marker("proof"):
            continue
        for req_id in _marker_args(item, "requirement"):
            if req_id not in recorder.valid_reqs:
                unknown.append(f"{item.nodeid}: unknown requirement ID {req_id!r}")
    if unknown:
        raise pytest.UsageError("Invalid @pytest.mark.requirement IDs:\n  " + "\n  ".join(unknown))


def pytest_runtest_protocol(item: pytest.Item, nextitem: pytest.Item | None) -> bool | None:
    recorder = item.config.stash.get(_RECORDER_KEY, None)
    if recorder is None or not item.get_closest_marker("proof"):
        return None

    from _pytest.runner import call_and_report

    is_timing = item.get_closest_marker("timing_sensitive") is not None
    max_attempts = 1 + (recorder.retry_timing if is_timing else 0)
    total_duration = 0.0
    attempts = 0
    final_status = "error"
    final_reason: str | None = None
    final_state: dict[str, Any] = {"evidence": [], "tool_versions": {}}

    reset_test_state()
    t0 = time.monotonic()
    item.ihook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    setup_rep = call_and_report(item, "setup", log=True)
    call_rep = None
    if setup_rep.passed:
        while attempts < max_attempts:
            attempts += 1
            if attempts > 1:
                reset_test_state()
            is_last_attempt = attempts == max_attempts
            call_rep = call_and_report(item, "call", log=False)
            state = snapshot_test_state()
            final_state = state
            if call_rep.failed:
                final_status = "fail"
                final_reason = redact_text(str(call_rep.longrepr), max_chars=500)
            elif state["status_override"]:
                final_status = str(state["status_override"])
                final_reason = str(state["status_reason"]) if state["status_reason"] else None
            elif call_rep.skipped:
                final_status = "skipped"
                final_reason = _skip_reason(call_rep)
            else:
                final_status = "pass"
                final_reason = None
            if final_status not in ("fail", "error") or is_last_attempt:
                item.ihook.pytest_runtest_logreport(report=call_rep)
                break
    elif setup_rep.failed:
        attempts = 1
        final_status = "error"
        final_reason = redact_text(str(setup_rep.longrepr), max_chars=500)
        final_state = snapshot_test_state()
    elif setup_rep.skipped:
        attempts = 1
        final_state = snapshot_test_state()
        if final_state["status_override"]:
            final_status = str(final_state["status_override"])
            final_reason = (
                str(final_state["status_reason"]) if final_state["status_reason"] else None
            )
        else:
            final_status = "skipped"
            final_reason = _skip_reason(setup_rep)

    teardown_rep = call_and_report(item, "teardown", log=True, nextitem=nextitem)
    item.ihook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
    if teardown_rep.failed and final_status == "pass":
        final_status = "error"
        final_reason = redact_text(str(teardown_rep.longrepr), max_chars=500)
    total_duration = time.monotonic() - t0

    rec = recorder.build_record(
        item,
        status=final_status,
        status_reason=final_reason,
        attempts=attempts,
        duration_seconds=total_duration,
        state=final_state,
    )
    recorder.records.append(rec)
    return True


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    recorder = session.config.stash.get(_RECORDER_KEY, None)
    if recorder is not None:
        recorder.write()
