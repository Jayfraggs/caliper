"""Tests for L4: Rust build-profile awareness, Samply Firefox Profiler JSON, and Criterion."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from caliper.benchmarking.adapters import CriterionAdapter
from caliper.benchmarking.models import (
    BenchmarkAdapterName,
    BenchmarkDefinition,
    SamplingPlan,
    SamplingValue,
)
from caliper.detection import inspect_rust_build_profile
from caliper.profiling.adapters import SamplyAdapter
from caliper.profiling.models import ParseStatus


def test_inspect_rust_build_profile_dev_and_release(tmp_path: Path) -> None:
    (tmp_path / "Cargo.toml").write_text(
        '[workspace]\nmembers = ["crates/core", "crates/cli"]\n\n'
        '[dev-dependencies]\ncriterion = "0.5"\n\n'
        '[[bench]]\nname = "hot"\nharness = false\n\n'
        "[profile.release]\nopt-level = 3\nlto = true\ndebug = false\n",
        encoding="utf-8",
    )
    (tmp_path / "rust-toolchain.toml").write_text(
        '[toolchain]\nchannel = "1.82.0"\n', encoding="utf-8"
    )

    rel = inspect_rust_build_profile(tmp_path, active_profile="release")
    assert rel["opt_level"] == 3
    assert rel["lto"] is True
    assert rel["toolchain"] == "1.82.0"
    assert rel["has_criterion"] is True
    assert rel["custom_benches"] == ["hot"]
    assert rel["workspace_members"] == ["crates/core", "crates/cli"]
    assert rel["blocking_flags"] == []
    assert any("debug symbols" in w for w in rel["warnings"])

    dev = inspect_rust_build_profile(tmp_path, active_profile="dev")
    assert "unoptimised_profile" in dev["blocking_flags"]
    assert any("BLOCKING" in w for w in dev["warnings"])


def test_samply_firefox_profiler_json_plain_and_gzip(tmp_path: Path) -> None:
    doc = {
        "threads": [
            {
                "name": "main",
                "stringArray": ["root", "hot_fn", "helper"],
                "funcTable": {"name": [0, 1, 2]},
                "frameTable": {"func": [0, 1, 2]},
                "stackTable": {"frame": [0, 1, 2]},
                "samples": {"stack": [1, 1, 2]},
            }
        ]
    }
    adapter = SamplyAdapter()
    plain = adapter.parse(json.dumps(doc), "", {})
    assert plain.parse_status == ParseStatus.PARSED
    assert plain.top_functions[0].name == "hot_fn"
    assert plain.top_functions[0].call_count == 2

    gz_path = tmp_path / "samply.json.gz"
    gz_path.write_bytes(gzip.compress(json.dumps(doc).encode("utf-8")))
    gz_parsed = adapter.parse("", "", {"samply": gz_path})
    assert gz_parsed.parse_status == ParseStatus.PARSED
    assert gz_parsed.metadata["sample_count"] == 3


def test_criterion_workspace_invocation(tmp_path: Path) -> None:
    adapter = CriterionAdapter()
    defn = BenchmarkDefinition(
        name="crit-ws",
        adapter=BenchmarkAdapterName.CRITERION,
        command=["cargo", "bench", "-p", "core", "--bench", "hot"],
    )
    plan = SamplingPlan(
        warmup_iterations=SamplingValue(value=1, source="default"),
        measurement_iterations=SamplingValue(value=20, source="default"),
        minimum_samples=SamplingValue(value=10, source="default"),
    )
    inv = adapter.build_invocation(defn, plan, tmp_path, tmp_path)
    assert "--sample-size" in inv.argv and "20" in inv.argv
    assert "CRITERION_HOME" in inv.env
