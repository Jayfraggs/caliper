"""Pure HTTP load-test adapters for autocannon, k6, and locust (G4, D-35, D-36, D-40).

All adapters are pure (no direct subprocess execution). They emit aggregate
percentiles with `metadata["aggregate_percentiles"] = True` and honest
coordination-omission caveats.
"""

from __future__ import annotations

import csv
import io
import json
import shutil
from pathlib import Path
from typing import Any

from caliper.benchmarking.adapters.base import (
    AdapterInvocation,
    BenchmarkAdapter,
    MetricSeries,
    ParsedAdapterOutput,
)
from caliper.benchmarking.models import BenchmarkDefinition, LoadTestSpec, SamplingPlan
from caliper.models import CapabilityResult, CapabilityStatus

_AGGREGATE_WARNING = (
    "aggregate_percentiles=true: each tool run reports aggregate percentiles, not "
    "per-request samples. One sample = one run; percentiles of percentiles are not "
    "true percentiles."
)

_CLOSED_LOOP_WARNING = (
    "Closed-loop load model: under overload, slow responses throttle request rate "
    "and understate tail latency (coordination omission)."
)


def _require_load_spec(definition: BenchmarkDefinition, adapter_name: str) -> LoadTestSpec:
    if definition.load is None:
        raise ValueError(
            f"Adapter '{adapter_name}' requires a `load` section in the benchmark definition."
        )
    return definition.load


def _detect_tool(name: str, binary: str, load_model: str) -> CapabilityResult:
    path = shutil.which(binary)
    if path is None:
        return CapabilityResult(
            name=name,
            category="benchmark",
            status=CapabilityStatus.UNAVAILABLE,
            reason=f"{binary} not found on PATH (fixture-tested, real tool NOT RUN).",
            detail={
                "implemented": True,
                "real_tool_verified": False,
                "aggregate_percentiles": True,
                "load_model": load_model,
            },
        )
    return CapabilityResult(
        name=name,
        category="benchmark",
        status=CapabilityStatus.AVAILABLE,
        reason=f"Found {binary} at {path} (adapter not yet live-verified).",
        detail={
            "implemented": True,
            "path": path,
            "real_tool_verified": False,
            "aggregate_percentiles": True,
            "load_model": load_model,
        },
    )


def _build_metrics(
    *,
    rps: float,
    p50: float,
    p90: float,
    p95: float,
    p99: float,
    error_rate: float,
    throughput_bps: float | None = None,
    clock: str,
) -> dict[str, MetricSeries]:
    metrics: dict[str, MetricSeries] = {
        "requests_per_second": MetricSeries(unit="req/s", samples=[rps], clock=clock),
        "latency_p50_ms": MetricSeries(unit="ms", samples=[p50], clock=clock),
        "latency_p90_ms": MetricSeries(unit="ms", samples=[p90], clock=clock),
        "latency_p95_ms": MetricSeries(unit="ms", samples=[p95], clock=clock),
        "latency_p99_ms": MetricSeries(unit="ms", samples=[p99], clock=clock),
        "error_rate": MetricSeries(unit="ratio", samples=[error_rate], clock=clock),
    }
    if throughput_bps is not None:
        metrics["throughput_bytes_per_second"] = MetricSeries(
            unit="B/s", samples=[throughput_bps], clock=clock
        )
    return metrics


class AutocannonAdapter(BenchmarkAdapter):
    """Adapter for Node.js `autocannon` (`-j` / `--json` output, closed-loop model)."""

    name = "autocannon"
    category_support = "custom"
    required_tools = ("autocannon",)
    sampling_honor_mode = "unsupported"
    warmup_note = "Use `load.warmup_seconds` or an explicit warmup run before measuring."
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        return _detect_tool(self.name, "autocannon", "closed_loop")

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        spec = _require_load_spec(definition, self.name)
        _ = (plan, work_dir)
        raw_json = artifact_dir / "autocannon.json"
        argv: list[str] = [
            "autocannon",
            "-j",
            "-d",
            str(spec.duration_seconds),
        ]
        if spec.virtual_users is not None:
            argv.extend(["-c", str(spec.virtual_users)])
        if spec.rate is not None:
            argv.extend(["-R", str(spec.rate)])
        argv.append(spec.target_url)
        return AdapterInvocation(
            argv=tuple(argv),
            output_files={"raw_json": raw_json},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = stderr
        raw_path = output_files.get("raw_json")
        payload_text = (
            raw_path.read_text(encoding="utf-8")
            if raw_path is not None and raw_path.exists()
            else stdout
        )
        data = json.loads(payload_text)
        latency = data.get("latency", {})
        requests = data.get("requests", {})
        throughput = data.get("throughput", {})

        total = float(requests.get("total", 0) or 0)
        errors = float(data.get("errors", 0) or 0) + float(data.get("timeouts", 0) or 0)
        non_2xx = float(data.get("non2xx", 0) or 0)
        denom = total + errors
        error_rate = (errors + non_2xx) / denom if denom > 0 else 0.0

        rps = float(requests.get("average", 0.0))
        bps_raw = throughput.get("average")
        bps = float(bps_raw) if bps_raw is not None else None
        p50 = float(latency.get("p50", 0.0))
        p90 = float(latency.get("p90", latency.get("p97_5", 0.0)))
        p95 = float(latency.get("p95", latency.get("p97_5", 0.0)))
        p99 = float(latency.get("p99", 0.0))

        warnings = [_AGGREGATE_WARNING, _CLOSED_LOOP_WARNING]
        if "p90" not in latency or "p95" not in latency:
            warnings.append(
                "autocannon JSON lacks native p90/p95 in older versions; fell back to p97_5."
            )

        meta: dict[str, Any] = {
            "tool": "autocannon",
            "load_model": "closed_loop",
            "aggregate_percentiles": True,
            "real_tool_verified": False,
            "url": data.get("url"),
            "duration_seconds": data.get("duration"),
            "connections": data.get("connections"),
            "total_requests": int(total),
        }
        return ParsedAdapterOutput(
            metrics=_build_metrics(
                rps=rps,
                p50=p50,
                p90=p90,
                p95=p95,
                p99=p99,
                error_rate=error_rate,
                throughput_bps=bps,
                clock="autocannon_aggregate",
            ),
            metadata=meta,
            warnings=warnings,
        )


class K6Adapter(BenchmarkAdapter):
    """Adapter for `k6` (`--summary-export` JSON output)."""

    name = "k6"
    category_support = "custom"
    required_tools = ("k6",)
    sampling_honor_mode = "unsupported"
    warmup_note = "Configure warmup stages inside the user k6 script (Caliper does not rewrite it)."
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        return _detect_tool(self.name, "k6", "closed_loop_or_open_loop")

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        spec = _require_load_spec(definition, self.name)
        _ = (plan, work_dir)
        if not spec.script:
            raise ValueError("Adapter 'k6' requires `load.script` pointing to a user k6 script.")
        summary_path = artifact_dir / "k6-summary.json"
        argv: list[str] = [
            "k6",
            "run",
            "--summary-export",
            str(summary_path),
            "--duration",
            f"{spec.duration_seconds}s",
        ]
        if spec.virtual_users is not None:
            argv.extend(["--vus", str(spec.virtual_users)])
        argv.append(spec.script)
        return AdapterInvocation(
            argv=tuple(argv),
            env={"CALIPER_TARGET_URL": spec.target_url},
            output_files={"summary_json": summary_path},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = stderr
        summary_path = output_files.get("summary_json")
        payload_text = (
            summary_path.read_text(encoding="utf-8")
            if summary_path is not None and summary_path.exists()
            else stdout
        )
        data = json.loads(payload_text)
        raw_metrics = data.get("metrics", {})
        dur = raw_metrics.get("http_req_duration", {})
        reqs = raw_metrics.get("http_reqs", {})
        failed = raw_metrics.get("http_req_failed", {})
        recv = raw_metrics.get("data_received", {})

        # k6 summary-export puts stats either directly on metric dict or under "values".
        dur_vals = dur.get("values", dur)
        reqs_vals = reqs.get("values", reqs)
        failed_vals = failed.get("values", failed)
        recv_vals = recv.get("values", recv)

        rps = float(reqs_vals.get("rate", 0.0))
        error_rate = float(failed_vals.get("rate", failed_vals.get("value", 0.0)))
        bps_raw = recv_vals.get("rate")
        bps = float(bps_raw) if bps_raw is not None else None
        p50 = float(dur_vals.get("med", dur_vals.get("p(50)", 0.0)))
        p90 = float(dur_vals.get("p(90)", 0.0))
        p95 = float(dur_vals.get("p(95)", 0.0))
        p99 = float(dur_vals.get("p(99)", dur_vals.get("max", 0.0)))

        warnings = [
            _AGGREGATE_WARNING,
            "k6 supports both closed-loop (VUs) and open-loop (constant-arrival-rate) "
            "executors; check the user script to know which model applies.",
        ]
        if "p(99)" not in dur_vals:
            warnings.append(
                "k6 summary export lacked p(99); fell back to `max` for latency_p99_ms."
            )

        meta: dict[str, Any] = {
            "tool": "k6",
            "load_model": "closed_loop_or_open_loop",
            "aggregate_percentiles": True,
            "real_tool_verified": False,
        }
        return ParsedAdapterOutput(
            metrics=_build_metrics(
                rps=rps,
                p50=p50,
                p90=p90,
                p95=p95,
                p99=p99,
                error_rate=error_rate,
                throughput_bps=bps,
                clock="k6_summary_export",
            ),
            metadata=meta,
            warnings=warnings,
        )


class LocustAdapter(BenchmarkAdapter):
    """Adapter for `locust` (headless CSV stats output, closed-loop model)."""

    name = "locust"
    category_support = "custom"
    required_tools = ("locust",)
    sampling_honor_mode = "unsupported"
    warmup_note = "Use a warmup run or reset stats in the user locustfile."
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        return _detect_tool(self.name, "locust", "closed_loop")

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        spec = _require_load_spec(definition, self.name)
        _ = (plan, work_dir)
        if not spec.script:
            raise ValueError("Adapter 'locust' requires `load.script` pointing to a locustfile.")
        csv_prefix = artifact_dir / "locust"
        stats_csv = artifact_dir / "locust_stats.csv"
        users = spec.virtual_users if spec.virtual_users is not None else 1
        spawn_rate = spec.rate if spec.rate is not None else users
        argv: tuple[str, ...] = (
            "locust",
            "--headless",
            "-f",
            spec.script,
            "--host",
            spec.target_url,
            "-u",
            str(users),
            "-r",
            str(spawn_rate),
            "-t",
            f"{spec.duration_seconds}s",
            "--csv",
            str(csv_prefix),
        )
        return AdapterInvocation(
            argv=argv,
            output_files={"stats_csv": stats_csv},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = stderr
        csv_path = output_files.get("stats_csv")
        csv_text = (
            csv_path.read_text(encoding="utf-8")
            if csv_path is not None and csv_path.exists()
            else stdout
        )
        reader = csv.DictReader(io.StringIO(csv_text))
        rows = list(reader)
        if not rows:
            raise ValueError("Locust stats CSV is empty.")
        agg = next((r for r in rows if (r.get("Name") or "").strip() == "Aggregated"), rows[-1])

        req_count = float(agg.get("Request Count", 0) or 0)
        fail_count = float(agg.get("Failure Count", 0) or 0)
        error_rate = fail_count / req_count if req_count > 0 else 0.0
        rps = float(agg.get("Requests/s", 0.0) or 0.0)
        p50 = float(agg.get("50%", 0.0) or 0.0)
        p90 = float(agg.get("90%", 0.0) or 0.0)
        p95 = float(agg.get("95%", 0.0) or 0.0)
        p99 = float(agg.get("99%", 0.0) or 0.0)

        meta: dict[str, Any] = {
            "tool": "locust",
            "load_model": "closed_loop",
            "aggregate_percentiles": True,
            "real_tool_verified": False,
            "request_count": int(req_count),
            "failure_count": int(fail_count),
        }
        return ParsedAdapterOutput(
            metrics=_build_metrics(
                rps=rps,
                p50=p50,
                p90=p90,
                p95=p95,
                p99=p99,
                error_rate=error_rate,
                throughput_bps=None,
                clock="locust_csv",
            ),
            metadata=meta,
            warnings=[_AGGREGATE_WARNING, _CLOSED_LOOP_WARNING],
        )
