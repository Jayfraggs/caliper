"""JavaScript / benchmark.js adapter (master §6 item 6)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from caliper.benchmarking.adapters.base import (
    AdapterInvocation,
    BenchmarkAdapter,
    MetricSeries,
    ParsedAdapterOutput,
)
from caliper.benchmarking.models import BenchmarkDefinition, SamplingPlan
from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus

BENCHMARKJS_HOOK_CJS = """'use strict';
const fs = require('fs');
const Module = require('module');
const origLoad = Module._load;

function patchBenchmark(Benchmark) {
  if (!Benchmark || !Benchmark.prototype || Benchmark.prototype.__caliperPatched) {
    return;
  }
  const origRun = Benchmark.prototype.run;
  Benchmark.prototype.__caliperPatched = true;
  Benchmark.prototype.run = function patchedRun(options) {
    if (!this._original) {
      const targetSamples = parseInt(process.env.CALIPER_BMJS_SAMPLES || '20', 10);
      this.options = this.options || {};
      this.options.minSamples = targetSamples;
      this.options.maxTime = 0.0001;
      if (typeof this.on === 'function') {
        this.on('complete', () => {
          const outPath = process.env.CALIPER_BMJS_OUT;
          if (!outPath) return;
          const rawSamples = (this.stats && Array.isArray(this.stats.sample))
            ? this.stats.sample.map((s) => Number(s) * 1000.0)
            : [];
          let existing = [];
          try {
            if (fs.existsSync(outPath)) {
              existing = JSON.parse(fs.readFileSync(outPath, 'utf8'));
            }
          } catch (_) {}
          existing.push({ name: this.name || 'benchmark', samples_ms: rawSamples });
          fs.writeFileSync(outPath, JSON.stringify(existing), 'utf8');
        });
      }
    }
    return origRun.call(this, options);
  };
}

Module._load = function patchedLoad(request, parent, isMain) {
  const loaded = origLoad.apply(this, arguments);
  if (request === 'benchmark' && loaded) {
    patchBenchmark(loaded);
  }
  return loaded;
};
"""


def format_node_options_with_hook(hook_path: Path, existing: str | None = None) -> str:
    """Format NODE_OPTIONS with a properly quoted `--require` path."""
    escaped = str(hook_path).replace('"', '\\"')
    req = f'--require "{escaped}"'
    if existing and existing.strip():
        return f"{existing.strip()} {req}"
    return req


class BenchmarkJsAdapter(BenchmarkAdapter):
    name = "benchmarkjs"
    category_support = "native"
    required_tools = ("node",)
    sampling_honor_mode = "minimum"
    warmup_note = "benchmark.js has no separate warmup control"
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        exe = find_executable("node")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.UNAVAILABLE,
                reason="node executable not found on PATH",
            )
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found node at {exe}",
            detail={"real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        _ = work_dir
        hook_path = artifact_dir / "caliper_bmjs_hook.cjs"
        out_json = artifact_dir / "benchmarkjs.json"
        env = dict(definition.env)
        existing_node_opts = env.get("NODE_OPTIONS") or os.environ.get("NODE_OPTIONS")
        env["NODE_OPTIONS"] = format_node_options_with_hook(hook_path, existing_node_opts)
        env["CALIPER_BMJS_SAMPLES"] = str(max(1, plan.measurement_iterations.value))
        env["CALIPER_BMJS_OUT"] = str(out_json)
        return AdapterInvocation(
            argv=tuple(definition.command),
            env=env,
            output_files={"json": out_json},
            staged_files={hook_path: BENCHMARKJS_HOOK_CJS},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = (stdout, stderr)
        out_json = output_files["json"]
        if not out_json.is_file():
            return ParsedAdapterOutput(
                metrics={},
                warnings=[f"benchmark.js output file not created: {out_json}"],
            )
        entries = json.loads(out_json.read_text(encoding="utf-8"))
        if not entries:
            return ParsedAdapterOutput(
                metrics={},
                warnings=["benchmark.js recorded no benchmark entries"],
            )
        first = entries[0]
        samples = [float(x) for x in first.get("samples_ms", [])]
        return ParsedAdapterOutput(
            metrics={
                "duration_ms": MetricSeries(unit="ms", samples=samples, clock="benchmarkjs_hrtime")
            },
            metadata={"benchmark_name": first.get("name"), "entries": len(entries)},
        )
