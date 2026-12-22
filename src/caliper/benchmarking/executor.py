"""Benchmark run lifecycle executor (L6, D-11, D-13)."""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from caliper.benchmarking.adapters import (
    AdapterRegistry,
    MetricSeries,
    parse_caliper_protocol_jsonl,
)
from caliper.benchmarking.definitions import resolve_sampling_plan
from caliper.benchmarking.models import (
    BenchmarkDefinition,
    BenchmarkRun,
    BenchmarkStatus,
    MetricDirection,
    MetricSummary,
    RawMetricSamples,
    ReliabilityFlag,
    SamplingPlan,
)
from caliper.benchmarking.reliability import ReliabilityContext, evaluate_reliability
from caliper.benchmarking.statistics import summarize_samples
from caliper.benchmarking.store import BenchmarkStore
from caliper.config import CaliperConfig
from caliper.environment import capture_environment_record
from caliper.execution import CommandRunner, ExecutionClassification, ExecutionResult
from caliper.models import CapabilityStatus, ExitCode
from caliper.safety import ActionKind, SafetyAction, SafetyPolicy
from caliper.storage import FileLock, JsonStorage, LockTimeoutError
from caliper.utils import generate_id, utc_now

_DESTRUCTIVE_RE = re.compile(
    r"(?i)(?:\brm\s+-rf\b|\bmkfs\b|\bdd\s+if=|\bdrop\s+table\b|\btruncate\s+table\b)"
)


class RunLockHeldError(Exception):
    """Raised when another Caliper benchmark run holds the run lock (exit 9)."""


class AdapterUnavailableError(Exception):
    """Raised when the definition's adapter tool is unavailable (exit 8)."""


def status_to_exit_code(status: BenchmarkStatus) -> ExitCode:
    if status == BenchmarkStatus.COMPLETED:
        return ExitCode.SUCCESS
    if status == BenchmarkStatus.CORRECTNESS_FAILED:
        return ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE
    if status == BenchmarkStatus.INSUFFICIENT_SAMPLES:
        return ExitCode.INCONCLUSIVE
    return ExitCode.EXECUTION_FAILURE


def _classify_command_action(
    argv: Sequence[str], approval_token: str | None = None
) -> SafetyAction:
    joined = " ".join(argv)
    if _DESTRUCTIVE_RE.search(joined):
        return SafetyAction(
            kind=ActionKind.DESTRUCTIVE_OPERATION,
            target=argv[0],
            detail=joined,
            reversible=False,
            approval_token=approval_token,
        )
    if any(tok.startswith(("http://", "https://")) for tok in argv) or argv[0] in {"curl", "wget"}:
        return SafetyAction(
            kind=ActionKind.NETWORK_ACCESS,
            target=argv[0],
            detail=joined,
            approval_token=approval_token,
        )
    return SafetyAction(
        kind=ActionKind.RUN_COMMAND,
        target=argv[0],
        detail=joined,
        approval_token=approval_token,
    )


def recover_interrupted_runs(storage: JsonStorage) -> list[str]:
    """Detect crashed in-progress run markers and finalize them as `interrupted`."""
    running_dir = storage.root / "cache" / "running"
    if not running_dir.is_dir():
        return []
    store = BenchmarkStore(storage)
    recovered: list[str] = []
    for marker in sorted(running_dir.glob("*.json")):
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            marker.unlink(missing_ok=True)
            continue
        run_id = str(data.get("id", marker.stem))
        if not store.summary_path(run_id).exists():
            run = BenchmarkRun(
                id=run_id,
                project_id=str(data.get("project_id", "proj-unknown")),
                definition_name=str(data.get("definition_name", "unknown")),
                definition_fingerprint=str(data.get("definition_fingerprint", "")),
                status=BenchmarkStatus.INTERRUPTED,
                sampling_plan=SamplingPlan.model_validate(data["sampling_plan"]),
                environment_id=str(data.get("environment_id", "env-unknown")),
                started_at=data["started_at"],
                ended_at=utc_now(),
                monotonic_duration_seconds=0.0,
                summaries={},
                reliability_flags=[
                    ReliabilityFlag(
                        code="incomplete_run",
                        severity="blocking",
                        message="Recovered from interrupted run marker after crash.",
                    )
                ],
                adapter_metadata={"recovered": True},
            )
            store.save_run(run, {}, retain_raw_data=False)
            recovered.append(run_id)
        marker.unlink(missing_ok=True)
    return recovered


class BenchmarkExecutor:
    """Executes benchmark definitions end-to-end through CommandRunner and BenchmarkStore."""

    def __init__(
        self,
        project_root: Path,
        config: CaliperConfig,
        *,
        registry: AdapterRegistry | None = None,
    ) -> None:
        self.project_root = project_root.resolve()
        self.config = config
        self.registry = registry or AdapterRegistry()
        self.caliper_dir = self.project_root / config.storage.directory
        self.storage = JsonStorage(self.caliper_dir)
        self.store = BenchmarkStore(self.storage)

    def _acquire_run_lock(self) -> FileLock:
        lock_path = self.caliper_dir / "cache" / "run.lock"
        lock = FileLock(lock_path, timeout_seconds=0.05, poll_interval=0.01)
        try:
            lock.acquire()
        except LockTimeoutError as exc:
            holder = "unknown"
            try:
                info = json.loads(lock_path.read_text(encoding="utf-8"))
                holder = str(info.get("pid", "unknown"))
            except (OSError, json.JSONDecodeError):
                pass
            raise RunLockHeldError(
                f"Another Caliper benchmark run holds {lock_path} (PID {holder})."
            ) from exc
        return lock

    def run_definition(
        self,
        definition: BenchmarkDefinition,
        *,
        project_id: str,
        cli_warmup: int | None = None,
        cli_iterations: int | None = None,
        cli_minimum_samples: int | None = None,
        cli_timeout: int | None = None,
        approval_token: str | None = None,
        calibration_group_id: str | None = None,
    ) -> BenchmarkRun:
        self.storage.ensure_layout()
        recover_interrupted_runs(self.storage)

        lock = self._acquire_run_lock()
        try:
            return self._run_locked(
                definition,
                project_id=project_id,
                cli_warmup=cli_warmup,
                cli_iterations=cli_iterations,
                cli_minimum_samples=cli_minimum_samples,
                cli_timeout=cli_timeout,
                approval_token=approval_token,
                calibration_group_id=calibration_group_id,
            )
        finally:
            lock.release()

    def _run_locked(
        self,
        definition: BenchmarkDefinition,
        *,
        project_id: str,
        cli_warmup: int | None,
        cli_iterations: int | None,
        cli_minimum_samples: int | None,
        cli_timeout: int | None,
        approval_token: str | None,
        calibration_group_id: str | None = None,
    ) -> BenchmarkRun:
        adapter = self.registry.get(definition.adapter.value)
        cap = adapter.detect()
        if cap.status != CapabilityStatus.AVAILABLE:
            raise AdapterUnavailableError(
                f"Adapter {adapter.name!r} is {cap.status.value}: {cap.reason}"
            )

        plan = resolve_sampling_plan(
            definition,
            self.config,
            cli_warmup=cli_warmup,
            cli_iterations=cli_iterations,
            cli_minimum_samples=cli_minimum_samples,
            adapter_honor_mode=adapter.sampling_honor_mode,
            adapter_note=adapter.warmup_note,
        )

        safety = SafetyPolicy(
            self.config.safety,
            storage=self.storage,
            history_path=self.caliper_dir / "history" / "events.jsonl",
        )
        cmd_action = _classify_command_action(definition.command, approval_token=approval_token)
        safety_decision = safety.enforce(cmd_action, interactive=False)
        if definition.correctness_command:
            corr_action = _classify_command_action(
                definition.correctness_command, approval_token=approval_token
            )
            safety.enforce(corr_action, interactive=False)

        timeout_sec = float(
            cli_timeout or definition.timeout_seconds or self.config.benchmarking.timeout_seconds
        )
        work_dir = (self.project_root / definition.working_dir).resolve()
        tool_versions = {adapter.name: cap.version} if cap.version else {}
        env_record = capture_environment_record(
            self.project_root,
            extra_env_vars=self.config.benchmarking.extra_env_vars,
            tool_versions=tool_versions,
        )
        load_before = env_record.load_average[0] if env_record.load_average else None

        run_id = generate_id("run")
        started_at = utc_now()
        t_start = time.monotonic()
        runner = CommandRunner(
            self.project_root,
            approval_policy=safety,
            default_timeout_seconds=timeout_sec,
        )

        # 1. Correctness command runs BEFORE measurement and blocks it (D-11)
        correctness_status: str | None = None
        if definition.correctness_command:
            corr_res = runner.run(
                definition.correctness_command,
                cwd=work_dir,
                timeout_seconds=timeout_sec,
                env_overrides=definition.env or None,
                approval_token=approval_token,
            )
            if corr_res.classification != ExecutionClassification.OK:
                correctness_status = "failed"
                ended_at = utc_now()
                run = BenchmarkRun(
                    id=run_id,
                    project_id=project_id,
                    definition_name=definition.name,
                    definition_fingerprint=definition.canonical_fingerprint(),
                    status=BenchmarkStatus.CORRECTNESS_FAILED,
                    sampling_plan=plan,
                    environment_id=env_record.id,
                    started_at=started_at,
                    ended_at=ended_at,
                    monotonic_duration_seconds=time.monotonic() - t_start,
                    correctness_status=correctness_status,
                    tool_versions=tool_versions,
                    reliability_flags=[
                        ReliabilityFlag(
                            code="correctness_failed",
                            severity="blocking",
                            message="Correctness check failed before measurement.",
                            evidence={"exit_code": corr_res.exit_code},
                        )
                    ],
                    adapter_metadata={
                        "safety_decision": safety_decision.tier.value,
                        "correctness_stderr": corr_res.stderr[:500],
                    },
                )
                self.store.save_run(
                    run,
                    {},
                    env=env_record,
                    retain_raw_data=self.config.storage.retain_raw_data,
                )
                return run
            correctness_status = "passed"

        # 2. Write in-progress marker for crash recovery
        running_dir = self.caliper_dir / "cache" / "running"
        running_dir.mkdir(parents=True, exist_ok=True)
        marker_path = running_dir / f"{run_id}.json"
        self.storage.write_json_atomic(
            marker_path,
            {
                "id": run_id,
                "project_id": project_id,
                "definition_name": definition.name,
                "definition_fingerprint": definition.canonical_fingerprint(),
                "sampling_plan": plan.model_dump(mode="json"),
                "environment_id": env_record.id,
                "started_at": started_at.isoformat(),
            },
        )

        artifact_dir = self.caliper_dir / "cache" / f"artifacts_{run_id}"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        invocation = adapter.build_invocation(definition, plan, work_dir, artifact_dir)
        for staged_path, content in invocation.staged_files.items():
            staged_path.parent.mkdir(parents=True, exist_ok=True)
            staged_path.write_text(content, encoding="utf-8", newline="\n")

        status = BenchmarkStatus.COMPLETED
        series_map: dict[str, MetricSeries] = {}
        adapter_meta: dict[str, Any] = {
            "safety_decision": safety_decision.tier.value,
            "adapter": adapter.name,
            "real_tool_verified": adapter.real_tool_verified,
        }
        warnings: list[str] = []

        try:
            if adapter.name == "size":
                from caliper.benchmarking.size_adapter import (
                    measure_artifact_glob,
                    measure_deterministic_double,
                )

                if definition.build_command:
                    bres = runner.run(
                        definition.build_command,
                        cwd=work_dir,
                        timeout_seconds=timeout_sec,
                        env_overrides=definition.env or None,
                        approval_token=approval_token,
                    )
                    if bres.classification == ExecutionClassification.TIMED_OUT:
                        status = BenchmarkStatus.TIMED_OUT
                    elif bres.classification == ExecutionClassification.CANCELLED:
                        status = BenchmarkStatus.INTERRUPTED
                    elif bres.classification != ExecutionClassification.OK:
                        status = BenchmarkStatus.FAILED
                        adapter_meta["stderr_tail"] = bres.stderr[-500:]
                if status == BenchmarkStatus.COMPLETED:
                    if not definition.artifacts:
                        status = BenchmarkStatus.FAILED
                        warnings.append("Size adapter requires at least one `artifacts` entry.")
                    else:
                        for art in definition.artifacts:
                            art_path = art.path
                            art_measure = list(art.measure)

                            def _measure_one(
                                _p: str = art_path,
                                _m: Sequence[str] = art_measure,
                            ) -> dict[str, float]:
                                return measure_artifact_glob(work_dir, _p, _m)

                            try:
                                art_series, det_flags = measure_deterministic_double(_measure_one)
                            except ValueError as exc:
                                status = BenchmarkStatus.FAILED
                                warnings.append(str(exc))
                                break
                            for m_key, vals in art_series.items():
                                unit = "count" if m_key == "file_count" else "B"
                                series_map[f"{art.name}.{m_key}"] = MetricSeries(
                                    unit=unit, samples=vals, clock="deterministic_size"
                                )
                            for df in det_flags:
                                warnings.append(f"{art.name}: {df}")
                                adapter_meta.setdefault("non_deterministic_flags", []).append(
                                    f"{art.name}: {df}"
                                )
            elif definition.load is not None:
                from caliper.benchmarking.load_lifecycle import (
                    LoadServerError,
                    ReadyProbe,
                    assert_server_alive,
                    managed_server,
                )
                from caliper.safety.load_test import enforce_load_test_launch

                enforce_load_test_launch(
                    safety,
                    target_url=definition.load.target_url,
                    duration_seconds=definition.load.duration_seconds,
                    virtual_users=definition.load.virtual_users,
                    request_rate=definition.load.rate,
                    interactive=False,
                    approval_token=approval_token,
                )

                def _run_load_once() -> ExecutionResult:
                    return runner.run(
                        invocation.argv,
                        cwd=work_dir,
                        timeout_seconds=timeout_sec,
                        env_overrides=invocation.env or None,
                        approval_token=approval_token,
                    )

                try:
                    if definition.load.server_command:
                        probe = ReadyProbe(
                            http_url=definition.load.ready_probe_url,
                            tcp_port=definition.load.ready_probe_tcp_port,
                            timeout_seconds=float(definition.load.startup_timeout_seconds),
                        )
                        with managed_server(
                            definition.load.server_command,
                            cwd=work_dir,
                            probe=probe,
                            env=definition.env or None,
                        ) as server_proc:
                            res = _run_load_once()
                            assert_server_alive(server_proc)
                    else:
                        res = _run_load_once()
                except LoadServerError as exc:
                    status = BenchmarkStatus.FAILED
                    adapter_meta["server_error_kind"] = exc.kind
                    warnings.append(f"Managed server failed ({exc.kind}): {exc}")
                else:
                    if res.classification == ExecutionClassification.TIMED_OUT:
                        status = BenchmarkStatus.TIMED_OUT
                    elif res.classification == ExecutionClassification.CANCELLED:
                        status = BenchmarkStatus.INTERRUPTED
                    elif res.classification != ExecutionClassification.OK:
                        status = BenchmarkStatus.FAILED
                        adapter_meta["stderr_tail"] = res.stderr[-500:]
                    else:
                        parsed = adapter.parse(res.stdout, res.stderr, invocation.output_files)
                        series_map = parsed.metrics
                        adapter_meta.update(parsed.metadata)
                        warnings.extend(parsed.warnings)
                        if not series_map:
                            status = BenchmarkStatus.FAILED
                            warnings.append("Adapter parsed zero metrics.")
            elif adapter.name == "generic" and invocation.repeats > 1:
                status, series_map, extra_meta = self._execute_generic_loop(
                    runner,
                    invocation,
                    plan,
                    work_dir,
                    timeout_sec,
                    approval_token,
                    process_metrics=definition.process_metrics,
                )
                adapter_meta.update(extra_meta)
            else:
                res = runner.run(
                    invocation.argv,
                    cwd=work_dir,
                    timeout_seconds=timeout_sec,
                    env_overrides=invocation.env or None,
                    approval_token=approval_token,
                )
                if res.classification == ExecutionClassification.TIMED_OUT:
                    status = BenchmarkStatus.TIMED_OUT
                elif res.classification == ExecutionClassification.CANCELLED:
                    status = BenchmarkStatus.INTERRUPTED
                elif res.classification != ExecutionClassification.OK:
                    status = BenchmarkStatus.FAILED
                    adapter_meta["stderr_tail"] = res.stderr[-500:]
                else:
                    parsed = adapter.parse(res.stdout, res.stderr, invocation.output_files)
                    series_map = parsed.metrics
                    adapter_meta.update(parsed.metadata)
                    warnings.extend(parsed.warnings)
                    if not series_map:
                        status = BenchmarkStatus.FAILED
                        warnings.append("Adapter parsed zero metrics.")
        finally:
            shutil.rmtree(artifact_dir, ignore_errors=True)

        # 3. Compute summaries and reliability flags (never drop samples)
        spec_dir = {m.name: m.direction for m in definition.metrics}
        spec_det = {m.name: m.deterministic for m in definition.metrics}
        adapter_dir_raw = adapter_meta.get("direction")
        adapter_default_dir = (
            MetricDirection.HIGHER_IS_BETTER
            if adapter_dir_raw == MetricDirection.HIGHER_IS_BETTER.value
            else MetricDirection.LOWER_IS_BETTER
        )
        is_size_adapter = adapter.name == "size"
        summaries: dict[str, MetricSummary] = {}
        raw_records: dict[str, RawMetricSamples] = {}
        metric_refs: dict[str, str] = {}
        all_flags: list[ReliabilityFlag] = []

        load_after: float | None = None
        load_observable = hasattr(os, "getloadavg")
        if load_observable:
            try:
                load_after = round(os.getloadavg()[0], 3)
            except OSError:
                load_observable = False

        for metric_name, series in series_map.items():
            direction = spec_dir.get(metric_name, adapter_default_dir)
            is_det_metric = is_size_adapter or spec_det.get(metric_name, False)
            summary = summarize_samples(
                metric_name,
                series.unit,
                series.samples,
                direction=direction,
                deterministic=is_det_metric,
            )
            summaries[metric_name] = summary
            raw_records[metric_name] = RawMetricSamples(
                benchmark_id=run_id,
                metric=metric_name,
                unit=series.unit,
                clock=series.clock,
                samples=series.samples,
                warmup_samples=series.warmup_samples,
            )
            metric_refs[metric_name] = f"benchmarks/raw/{run_id}/{metric_name}.json"

            if not is_det_metric:
                flags = evaluate_reliability(
                    series.samples,
                    summary,
                    ReliabilityContext(
                        minimum_samples=plan.minimum_samples.value,
                        cv_threshold=self.config.benchmarking.reliability.max_cv_warning,
                        run_status=status,
                        warmup_samples=series.warmup_samples or None,
                        load_before=load_before,
                        load_after=load_after,
                        load_observable=load_observable,
                    ),
                )
                all_flags.extend(flags)

        # Promote adapter blocking flags (e.g., Google Benchmark debug build) (L3)
        for bcode in adapter_meta.get("blocking_flags", []) or []:
            all_flags.append(
                ReliabilityFlag(
                    code=str(bcode),
                    severity="blocking",
                    message=f"Adapter reported blocking condition: {bcode}.",
                )
            )
        for nd in adapter_meta.get("non_deterministic_flags", []) or []:
            all_flags.append(
                ReliabilityFlag(
                    code="non_deterministic_measurement",
                    severity="warning",
                    message=str(nd),
                )
            )

        # Rust build profile inspection (L4)
        if (work_dir / "Cargo.toml").is_file() and adapter.name == "criterion":
            from caliper.detection.rust_profile import inspect_rust_build_profile

            rp = inspect_rust_build_profile(work_dir)
            if rp.get("is_unoptimised"):
                all_flags.append(
                    ReliabilityFlag(
                        code="rust_unoptimised_build",
                        severity="blocking",
                        message="Rust benchmark appears unoptimised (dev/opt-level=0 profile).",
                    )
                )

        if not series_map and status != BenchmarkStatus.COMPLETED:
            all_flags.append(
                ReliabilityFlag(
                    code="incomplete_run",
                    severity="blocking",
                    message=f"Run ended with status={status.value} and no collected metrics.",
                )
            )

        if status == BenchmarkStatus.COMPLETED and not is_size_adapter:
            primary_count = next((s.count for s in summaries.values()), 0)
            if primary_count < plan.minimum_samples.value:
                status = BenchmarkStatus.INSUFFICIENT_SAMPLES

        for w in warnings:
            all_flags.append(ReliabilityFlag(code="adapter_warning", severity="warning", message=w))

        ended_at = utc_now()
        run = BenchmarkRun(
            id=run_id,
            project_id=project_id,
            definition_name=definition.name,
            definition_fingerprint=definition.canonical_fingerprint(),
            status=status,
            sampling_plan=plan,
            environment_id=env_record.id,
            started_at=started_at,
            ended_at=ended_at,
            monotonic_duration_seconds=time.monotonic() - t_start,
            metric_refs=metric_refs,
            summaries=summaries,
            reliability_flags=all_flags,
            correctness_status=correctness_status,
            tool_versions=tool_versions,
            adapter_metadata=adapter_meta,
            calibration_group_id=calibration_group_id,
        )
        self.store.save_run(
            run,
            raw_records,
            env=env_record,
            retain_raw_data=self.config.storage.retain_raw_data
            and self.config.benchmarking.save_raw_samples,
        )
        marker_path.unlink(missing_ok=True)
        return run

    def _execute_generic_loop(
        self,
        runner: CommandRunner,
        invocation: Any,
        plan: SamplingPlan,
        work_dir: Path,
        timeout_sec: float,
        approval_token: str | None,
        *,
        process_metrics: Sequence[str] = (),
    ) -> tuple[BenchmarkStatus, dict[str, MetricSeries], dict[str, Any]]:
        _pm_units = {
            "peak_rss_bytes": "B",
            "cpu_user_seconds": "s",
            "cpu_system_seconds": "s",
            "cpu_utilisation": "ratio",
            "voluntary_ctx_switches": "count",
            "involuntary_ctx_switches": "count",
            "io_read_bytes": "B",
            "io_write_bytes": "B",
        }
        want_pm = [m for m in process_metrics if m in _pm_units]
        collect_pm = bool(want_pm)
        pm_warmup: dict[str, list[float]] = {m: [] for m in want_pm}
        pm_samples: dict[str, list[float]] = {m: [] for m in want_pm}

        def _pack(samples_ms: list[float], warmup_ms: list[float]) -> dict[str, MetricSeries]:
            out: dict[str, MetricSeries] = {
                "duration_ms": MetricSeries(
                    unit="ms",
                    samples=samples_ms,
                    warmup_samples=warmup_ms,
                    clock="monotonic_wall_clock",
                )
            }
            for m in want_pm:
                if pm_samples[m] or pm_warmup[m]:
                    out[m] = MetricSeries(
                        unit=_pm_units[m],
                        samples=pm_samples[m],
                        warmup_samples=pm_warmup[m],
                        clock="posix_wait4_rusage",
                    )
            return out

        def _record_pm(res: Any, target: dict[str, list[float]]) -> None:
            pm = res.process_metrics
            if pm is None:
                return
            for m in want_pm:
                val = getattr(pm, m, None)
                if val is not None:
                    target[m].append(float(val))

        warmup_ms: list[float] = []
        samples_ms: list[float] = []
        t_overall = time.monotonic()

        for _ in range(plan.warmup_iterations.value):
            remaining = timeout_sec - (time.monotonic() - t_overall)
            if remaining <= 0:
                return BenchmarkStatus.TIMED_OUT, {}, {}
            res = runner.run(
                invocation.argv,
                cwd=work_dir,
                timeout_seconds=remaining,
                env_overrides=invocation.env or None,
                approval_token=approval_token,
                collect_process_metrics=collect_pm,
            )
            if res.classification == ExecutionClassification.TIMED_OUT:
                return BenchmarkStatus.TIMED_OUT, {}, {}
            if res.classification == ExecutionClassification.CANCELLED:
                return BenchmarkStatus.INTERRUPTED, {}, {}
            if res.classification != ExecutionClassification.OK:
                return BenchmarkStatus.FAILED, {}, {"stderr_tail": res.stderr[-500:]}
            proto = parse_caliper_protocol_jsonl(res.stdout)
            if proto is not None:
                return self._run_protocol_once(proto)
            warmup_ms.append(res.duration_seconds * 1000.0)
            if collect_pm:
                _record_pm(res, pm_warmup)

        for _ in range(plan.measurement_iterations.value):
            remaining = timeout_sec - (time.monotonic() - t_overall)
            if remaining <= 0:
                return BenchmarkStatus.TIMED_OUT, _pack(samples_ms, warmup_ms), {}
            res = runner.run(
                invocation.argv,
                cwd=work_dir,
                timeout_seconds=remaining,
                env_overrides=invocation.env or None,
                approval_token=approval_token,
                collect_process_metrics=collect_pm,
            )
            if res.classification == ExecutionClassification.TIMED_OUT:
                return BenchmarkStatus.TIMED_OUT, _pack(samples_ms, warmup_ms), {}
            if res.classification == ExecutionClassification.CANCELLED:
                return BenchmarkStatus.INTERRUPTED, _pack(samples_ms, warmup_ms), {}
            if res.classification != ExecutionClassification.OK:
                return (
                    BenchmarkStatus.FAILED,
                    _pack(samples_ms, warmup_ms),
                    {"stderr_tail": res.stderr[-500:]},
                )
            proto = parse_caliper_protocol_jsonl(res.stdout)
            if proto is not None:
                return self._run_protocol_once(proto)
            samples_ms.append(res.duration_seconds * 1000.0)
            if collect_pm:
                _record_pm(res, pm_samples)

        return BenchmarkStatus.COMPLETED, _pack(samples_ms, warmup_ms), {}

    @staticmethod
    def _run_protocol_once(
        proto: Any,
    ) -> tuple[BenchmarkStatus, dict[str, MetricSeries], dict[str, Any]]:
        return BenchmarkStatus.COMPLETED, proto.metrics, proto.metadata
