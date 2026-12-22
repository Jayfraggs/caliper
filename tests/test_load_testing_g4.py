"""Tests for G4: HTTP load-test safety (D-35), adapters (D-40), and server lifecycle."""

from __future__ import annotations

import json
import socket
import sys
import urllib.request
from pathlib import Path

import pytest

from caliper.benchmarking.adapters import (
    AdapterRegistry,
    AutocannonAdapter,
    K6Adapter,
    LocustAdapter,
)
from caliper.benchmarking.load_lifecycle import (
    LoadServerError,
    ReadyProbe,
    assert_server_alive,
    managed_server,
)
from caliper.benchmarking.models import (
    BenchmarkAdapterName,
    BenchmarkCategory,
    BenchmarkDefinition,
    LoadTestSpec,
    SamplingPlan,
    SamplingValue,
    default_load_metrics,
)
from caliper.config import CURRENT_CONFIG_VERSION, DEFAULT_MIGRATIONS, SafetyConfig
from caliper.safety import (
    DecisionOutcome,
    SafetyBlockedError,
    SafetyPolicy,
    check_redirect_target,
    enforce_load_test_launch,
    validate_load_test_caps,
    validate_load_test_target,
)


def _dummy_plan() -> SamplingPlan:
    return SamplingPlan(
        warmup_iterations=SamplingValue(value=0, source="default"),
        measurement_iterations=SamplingValue(value=1, source="default"),
        minimum_samples=SamplingValue(value=1, source="default"),
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_config_1_6_to_1_7_migration() -> None:
    assert CURRENT_CONFIG_VERSION == "1.7"
    raw = {"schema_version": "1.6", "safety": {"autonomy": "guarded"}, "custom": True}
    migrated, applied = DEFAULT_MIGRATIONS.migrate_dict(raw, CURRENT_CONFIG_VERSION)
    assert applied == ["1.6->1.7"]
    assert migrated["custom"] is True
    assert migrated["safety"]["load_test_allowed_hosts"] == []
    assert migrated["safety"]["load_test_max_duration_seconds"] == 60
    assert migrated["safety"]["load_test_max_virtual_users"] == 50
    assert migrated["safety"]["load_test_max_request_rate"] == 500


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/health",
        "http://localhost:3000/api",
        "http://[::1]:8080/ping",
    ],
)
def test_validate_load_test_target_allows_loopback(url: str) -> None:
    host = validate_load_test_target(url, [])
    assert host in {"127.0.0.1", "localhost", "::1"}


def test_safety_denial_matrix() -> None:
    # Non-loopback denied even when allow_production_targets=True.
    cfg = SafetyConfig(allow_production_targets=True, load_test_allowed_hosts=["staging.local"])
    with pytest.raises(SafetyBlockedError, match="denied"):
        validate_load_test_target("https://example.com/api", cfg.load_test_allowed_hosts)

    # Explicitly allowlisted host is permitted.
    assert validate_load_test_target("http://staging.local:8000/", cfg.load_test_allowed_hosts) == (
        "staging.local"
    )

    # Non-http scheme rejected.
    with pytest.raises(SafetyBlockedError, match="scheme"):
        validate_load_test_target("ftp://127.0.0.1:21/", [])

    # Redirect to non-allowlisted host rejected.
    with pytest.raises(SafetyBlockedError, match="Redirect"):
        check_redirect_target("http://127.0.0.1:8000/", "https://evil.example.com/", [])
    check_redirect_target("http://127.0.0.1:8000/", "http://localhost:8001/next", [])

    # Hard caps reject rather than trim.
    with pytest.raises(SafetyBlockedError, match="duration"):
        validate_load_test_caps(duration_seconds=61, config=cfg)
    with pytest.raises(SafetyBlockedError, match="virtual_users"):
        validate_load_test_caps(duration_seconds=10, virtual_users=51, config=cfg)
    with pytest.raises(SafetyBlockedError, match="request_rate"):
        validate_load_test_caps(duration_seconds=10, request_rate=501, config=cfg)

    # Non-interactive launch denied without explicit scope-matched token.
    policy = SafetyPolicy(SafetyConfig())
    with pytest.raises(SafetyBlockedError, match="Non-interactive"):
        enforce_load_test_launch(
            policy,
            target_url="http://127.0.0.1:8000/",
            duration_seconds=10,
            virtual_users=5,
            interactive=False,
        )

    # Explicit scope token allows non-interactive launch.
    decision = enforce_load_test_launch(
        policy,
        target_url="http://127.0.0.1:8000/",
        duration_seconds=10,
        virtual_users=5,
        interactive=False,
        approval_token="network_access:load_test:127.0.0.1",
    )
    assert decision.outcome == DecisionOutcome.ALLOW

    # Interactive prompt shows target/duration/vus/rate and enforces decision.
    seen_prompt: list[str] = []

    def _approve(msg: str) -> bool:
        seen_prompt.append(msg)
        return True

    ok = enforce_load_test_launch(
        policy,
        target_url="http://127.0.0.1:8000/",
        duration_seconds=10,
        virtual_users=5,
        request_rate=100,
        interactive=True,
        prompt_fn=_approve,
    )
    assert ok.outcome == DecisionOutcome.ALLOW
    assert len(seen_prompt) == 1


def test_registry_contains_load_adapters() -> None:
    reg = AdapterRegistry()
    for name in ("autocannon", "k6", "locust"):
        ad = reg.get(name)
        assert ad.name == name
        assert ad.real_tool_verified is False


def test_autocannon_adapter_invocation_and_parse(tmp_path: Path) -> None:
    adapter = AutocannonAdapter()
    defn = BenchmarkDefinition(
        name="ac-test",
        category=BenchmarkCategory.LOAD,
        adapter=BenchmarkAdapterName.AUTOCANNON,
        command=["autocannon"],
        metrics=default_load_metrics(),
        load=LoadTestSpec(
            target_url="http://127.0.0.1:8000/health",
            duration_seconds=10,
            virtual_users=8,
            rate=100,
        ),
    )
    inv = adapter.build_invocation(defn, _dummy_plan(), tmp_path, tmp_path)
    assert inv.argv[:3] == ("autocannon", "-j", "-d")
    assert "http://127.0.0.1:8000/health" in inv.argv

    # Sample autocannon v7.x JSON output fixture.
    sample = {
        "url": "http://127.0.0.1:8000/health",
        "duration": 10.02,
        "connections": 8,
        "latency": {"p50": 1.2, "p90": 2.4, "p95": 3.1, "p99": 5.5},
        "requests": {"average": 1200.5, "total": 12005},
        "throughput": {"average": 240100.0},
        "errors": 1,
        "timeouts": 0,
        "non2xx": 2,
    }
    parsed = adapter.parse(json.dumps(sample), "", {})
    assert parsed.metadata["aggregate_percentiles"] is True
    assert parsed.metadata["load_model"] == "closed_loop"
    assert parsed.metrics["requests_per_second"].samples == [1200.5]
    assert parsed.metrics["latency_p50_ms"].samples == [1.2]
    assert parsed.metrics["latency_p95_ms"].samples == [3.1]
    assert parsed.metrics["latency_p99_ms"].samples == [5.5]
    assert parsed.metrics["throughput_bytes_per_second"].samples == [240100.0]
    assert parsed.metrics["error_rate"].samples[0] == pytest.approx(3 / 12006)
    assert any("aggregate_percentiles=true" in w for w in parsed.warnings)


def test_k6_adapter_invocation_and_parse(tmp_path: Path) -> None:
    adapter = K6Adapter()
    defn = BenchmarkDefinition(
        name="k6-test",
        category=BenchmarkCategory.LOAD,
        adapter=BenchmarkAdapterName.K6,
        command=["k6"],
        load=LoadTestSpec(
            target_url="http://127.0.0.1:8000/health",
            duration_seconds=10,
            virtual_users=5,
            script="load/script.js",
        ),
    )
    inv = adapter.build_invocation(defn, _dummy_plan(), tmp_path, tmp_path)
    assert inv.argv[:2] == ("k6", "run")
    assert "--summary-export" in inv.argv
    assert inv.env["CALIPER_TARGET_URL"] == "http://127.0.0.1:8000/health"

    # Sample k6 v0.5x --summary-export JSON fixture.
    sample = {
        "metrics": {
            "http_req_duration": {"med": 4.2, "p(90)": 8.1, "p(95)": 10.5, "max": 22.0},
            "http_reqs": {"rate": 450.25},
            "http_req_failed": {"rate": 0.01},
            "data_received": {"rate": 90050.0},
        }
    }
    summary_file = tmp_path / "k6-summary.json"
    summary_file.write_text(json.dumps(sample), encoding="utf-8")
    parsed = adapter.parse("", "", {"summary_json": summary_file})
    assert parsed.metadata["aggregate_percentiles"] is True
    assert parsed.metrics["requests_per_second"].samples == [450.25]
    assert parsed.metrics["latency_p50_ms"].samples == [4.2]
    assert parsed.metrics["latency_p95_ms"].samples == [10.5]
    assert parsed.metrics["latency_p99_ms"].samples == [22.0]
    assert parsed.metrics["error_rate"].samples == [0.01]
    assert any("max" in w for w in parsed.warnings)


def test_locust_adapter_invocation_and_parse(tmp_path: Path) -> None:
    adapter = LocustAdapter()
    defn = BenchmarkDefinition(
        name="locust-test",
        category=BenchmarkCategory.LOAD,
        adapter=BenchmarkAdapterName.LOCUST,
        command=["locust"],
        load=LoadTestSpec(
            target_url="http://127.0.0.1:8000",
            duration_seconds=15,
            virtual_users=10,
            rate=5,
            script="locustfile.py",
        ),
    )
    inv = adapter.build_invocation(defn, _dummy_plan(), tmp_path, tmp_path)
    assert inv.argv[:2] == ("locust", "--headless")
    assert "-u" in inv.argv and "10" in inv.argv
    assert "-r" in inv.argv and "5" in inv.argv

    csv_text = (
        "Type,Name,Request Count,Failure Count,Median Response Time,Requests/s,50%,90%,95%,99%\n"
        "GET,/health,500,5,3.0,50.0,3.0,6.0,8.0,15.0\n"
        ",Aggregated,500,5,3.0,50.0,3.0,6.0,8.0,15.0\n"
    )
    parsed = adapter.parse(csv_text, "", {})
    assert parsed.metadata["aggregate_percentiles"] is True
    assert parsed.metadata["load_model"] == "closed_loop"
    assert parsed.metrics["requests_per_second"].samples == [50.0]
    assert parsed.metrics["latency_p50_ms"].samples == [3.0]
    assert parsed.metrics["latency_p95_ms"].samples == [8.0]
    assert parsed.metrics["latency_p99_ms"].samples == [15.0]
    assert parsed.metrics["error_rate"].samples[0] == pytest.approx(0.01)


def test_managed_server_lifecycle_readiness_conflict_and_cleanup(tmp_path: Path) -> None:
    port = _free_port()
    server_code = (
        "import http.server, socketserver\n"
        "class H(http.server.BaseHTTPRequestHandler):\n"
        "    def do_GET(self):\n"
        "        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')\n"
        "    def log_message(self, *a): pass\n"
        f"with socketserver.TCPServer(('127.0.0.1', {port}), H) as s: s.serve_forever()\n"
    )
    url = f"http://127.0.0.1:{port}/"
    probe = ReadyProbe(http_url=url, tcp_port=port, timeout_seconds=5.0)

    with managed_server([sys.executable, "-c", server_code], cwd=tmp_path, probe=probe) as proc:
        assert_server_alive(proc)
        with urllib.request.urlopen(url, timeout=2.0) as resp:  # noqa: S310
            assert resp.status == 200
            assert resp.read() == b"ok"

        # Starting a second server on the same port must raise port_conflict.
        with (
            pytest.raises(LoadServerError) as exc_info,
            managed_server([sys.executable, "-c", server_code], cwd=tmp_path, probe=probe),
        ):
            pass
        assert exc_info.value.kind == "port_conflict"

    # After context exit, the server process must be terminated.
    assert proc.poll() is not None


def test_managed_server_exited_early_classification(tmp_path: Path) -> None:
    port = _free_port()
    probe = ReadyProbe(tcp_port=port, timeout_seconds=2.0)
    with (
        pytest.raises(LoadServerError) as exc_info,
        managed_server(
            [sys.executable, "-c", "import sys; sys.exit(3)"], cwd=tmp_path, probe=probe
        ),
    ):
        pass
    assert exc_info.value.kind == "exited_early"


def test_http_injected_latency_triggers_regression_fail(tmp_path: Path) -> None:
    """End-to-end load regression integration: injected server delay yields FAIL."""
    import threading
    import time
    from datetime import UTC, datetime
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from caliper.benchmarking.models import (
        BenchmarkRun,
        BenchmarkStatus,
        MetricDirection,
        MetricSummary,
        PercentileValue,
    )
    from caliper.environment.comparability import EnvironmentComparison
    from caliper.regression.engine import evaluate_regression
    from caliper.regression.models import PerformanceBudget, Verdict

    delay_s = [0.0]

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if delay_s[0] > 0:
                time.sleep(delay_s[0])
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            _ = (format, args)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}/"
    try:
        base_samples: list[float] = []
        cand_samples: list[float] = []
        for _ in range(20):
            t0 = time.perf_counter()
            with urllib.request.urlopen(url, timeout=2.0) as resp:  # noqa: S310
                resp.read()
            base_samples.append((time.perf_counter() - t0) * 1000.0)
        delay_s[0] = 0.025  # inject 25ms latency regression
        for _ in range(20):
            t0 = time.perf_counter()
            with urllib.request.urlopen(url, timeout=2.0) as resp:  # noqa: S310
                resp.read()
            cand_samples.append((time.perf_counter() - t0) * 1000.0)
    finally:
        server.shutdown()
        server.server_close()

    def _run_stub(rid: str, samples: list[float]) -> BenchmarkRun:
        now = datetime.now(UTC)
        med = sorted(samples)[len(samples) // 2]
        pv = PercentileValue(value=med, status="computed", min_required=20)
        return BenchmarkRun(
            id=rid,
            project_id="proj-load",
            definition_name="http-health",
            definition_fingerprint="fp-1",
            status=BenchmarkStatus.COMPLETED,
            sampling_plan=_dummy_plan(),
            environment_id="env-1",
            started_at=now,
            ended_at=now,
            monotonic_duration_seconds=1.0,
            summaries={
                "latency_p95_ms": MetricSummary(
                    name="latency_p95_ms",
                    unit="ms",
                    direction=MetricDirection.LOWER_IS_BETTER,
                    count=len(samples),
                    mean=med,
                    median=med,
                    p90=pv,
                    p95=pv,
                    p99=pv,
                )
            },
        )

    _ = tmp_path
    budget = PerformanceBudget(
        benchmark="http-health",
        metric="latency_p95_ms",
        warning_pct=5.0,
        failure_pct=15.0,
        min_samples=20,
    )
    res = evaluate_regression(
        _run_stub("run-http-base", base_samples),
        _run_stub("run-http-cand", cand_samples),
        "latency_p95_ms",
        base_samples,
        cand_samples,
        budget=budget,
        env_comparison=EnvironmentComparison(status="identical"),
        minimum_samples=20,
        bootstrap_iterations=500,
        seed=42,
    )
    assert res.verdict == Verdict.FAIL
    assert res.worsening_pct is not None and res.worsening_pct > 15.0
