"""Tests for L1: Scalene, Memray, Node --heap-prof, JS package managers, and TS runner."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from caliper.detection import detect_js_package_manager, detect_ts_runner
from caliper.profiling.adapters import (
    MemrayAdapter,
    NodeHeapProfAdapter,
    ProfilerRegistry,
    ScaleneAdapter,
)
from caliper.profiling.models import ParseStatus, ProfileMode


def test_profiler_registry_contains_l1_adapters() -> None:
    reg = ProfilerRegistry()
    assert reg.get("scalene").real_tool_verified is False
    assert reg.get("memray").real_tool_verified is False
    assert reg.get("node-heap-prof").real_tool_verified is True


def test_scalene_adapter_invocation_and_parse(tmp_path: Path) -> None:
    adapter = ScaleneAdapter()
    inv = adapter.build_invocation(["python3", "work.py"], ProfileMode.CPU, tmp_path, tmp_path)
    assert inv.argv[:4] == ("scalene", "--cli", "--json", "--outfile")
    assert "--cpu-only" in inv.argv

    sample = {
        "elapsed_time_sec": 2.0,
        "max_footprint_mb": 42.5,
        "files": {
            "work.py": {
                "functions": [
                    {
                        "line": "def hot():",
                        "lineno": 10,
                        "n_cpu_percent_python": 60.0,
                        "n_cpu_percent_c": 15.0,
                        "n_sys_percent": 5.0,
                        "n_malloc_mb": 12.0,
                    }
                ]
            }
        },
    }
    parsed = adapter.parse(json.dumps(sample), "", {})
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.peak_memory_bytes == int(42.5 * 1024 * 1024)
    assert parsed.top_functions[0].name == "def hot():"
    assert parsed.top_functions[0].self_time_seconds == pytest.approx(1.6)
    assert parsed.allocation_hotspots[0].size_bytes == 12 * 1024 * 1024


def test_memray_adapter_invocation_and_parse(tmp_path: Path) -> None:
    adapter = MemrayAdapter()
    inv = adapter.build_invocation(["python3", "work.py"], ProfileMode.MEMORY, tmp_path, tmp_path)
    assert inv.argv[:3] == ("memray", "run", "-f")

    sample = {
        "metadata": {"peak_memory": 8_388_608},
        "top_locations_by_size": [
            {
                "location": {"function": "alloc_big", "file": "work.py", "line": 7},
                "size": 4_194_304,
                "count": 16,
            }
        ],
    }
    stats_file = tmp_path / "stats.json"
    stats_file.write_text(json.dumps(sample), encoding="utf-8")
    parsed = adapter.parse("", "", {"stats_json": stats_file, "capture": tmp_path / "memray.bin"})
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.peak_memory_bytes == 8_388_608
    assert parsed.allocation_hotspots[0].size_bytes == 4_194_304
    assert "alloc_big" in parsed.allocation_hotspots[0].location


def test_node_heap_prof_fixture_parse(tmp_path: Path) -> None:
    prof_dir = tmp_path / "node_heap_prof"
    prof_dir.mkdir()
    sample = {
        "head": {
            "callFrame": {"functionName": "(root)", "url": "", "lineNumber": 0},
            "selfSize": 0,
            "children": [
                {
                    "callFrame": {"functionName": "allocate", "url": "app.js", "lineNumber": 4},
                    "selfSize": 65536,
                    "children": [],
                }
            ],
        }
    }
    (prof_dir / "Heap.heapprofile").write_text(json.dumps(sample), encoding="utf-8")
    parsed = NodeHeapProfAdapter().parse("", "", {"prof_dir": prof_dir})
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.peak_memory_bytes == 65536
    assert parsed.allocation_hotspots[0].location == "app.js:4 (allocate)"
    assert any("source maps" in w for w in parsed.warnings)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_node_heap_prof_real_tool(tmp_path: Path) -> None:
    script = tmp_path / "alloc.js"
    script.write_text(
        "function make() {\n"
        "  const a = [];\n"
        "  for (let i = 0; i < 50000; i++) a.push({i, s: 'x'.repeat(20)});\n"
        "  return a;\n"
        "}\n"
        "globalThis.__keep = make();\n",
        encoding="utf-8",
    )
    adapter = NodeHeapProfAdapter()
    inv = adapter.build_invocation(["node", str(script)], ProfileMode.MEMORY, tmp_path, tmp_path)
    res = subprocess.run(inv.argv, cwd=tmp_path, capture_output=True, text=True, check=True)
    parsed = adapter.parse(res.stdout, res.stderr, inv.output_files)
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.metadata["heapprofile_file"].endswith(".heapprofile")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_node_native_ts_stripping_real_tool(tmp_path: Path) -> None:
    ver = subprocess.run(["node", "--version"], capture_output=True, text=True, check=True).stdout
    info = detect_ts_runner(tmp_path, node_version=ver.strip())
    if info["runner"] != "node-strip-types":
        pytest.skip(f"Node {ver.strip()} does not report native strip-types runner")
    ts_file = tmp_path / "hello.ts"
    ts_file.write_text(
        "const add = (a: number, b: number): number => a + b;\nconsole.log(add(2, 3));\n",
        encoding="utf-8",
    )
    res = subprocess.run(
        ["node", str(ts_file)], cwd=tmp_path, capture_output=True, text=True, check=True
    )
    assert res.stdout.strip() == "5"


@pytest.mark.parametrize(
    ("pkg_field", "lockfile", "expected_pm"),
    [
        ("pnpm@9.0.0", "package-lock.json", "pnpm"),
        ("yarn@4.1.0", None, "yarn"),
        ("bun@1.2.0", None, "bun"),
        (None, "bun.lock", "bun"),
        (None, "pnpm-lock.yaml", "pnpm"),
        (None, "yarn.lock", "yarn"),
        (None, "package-lock.json", "npm"),
        (None, None, "npm"),
    ],
)
def test_detect_js_package_manager(
    tmp_path: Path, pkg_field: str | None, lockfile: str | None, expected_pm: str
) -> None:
    if pkg_field is not None:
        (tmp_path / "package.json").write_text(
            json.dumps({"name": "demo", "packageManager": pkg_field}), encoding="utf-8"
        )
    if lockfile is not None:
        (tmp_path / lockfile).write_text("", encoding="utf-8")
    pm, _evidence = detect_js_package_manager(tmp_path)
    assert pm == expected_pm


def test_detect_ts_runner_priority_and_missing_hint(tmp_path: Path) -> None:
    assert detect_ts_runner(tmp_path, has_project_script=True)["runner"] == "project_script"
    res_old = detect_ts_runner(tmp_path, node_version="v20.11.0")
    assert res_old["status"] == "missing_dependency"
    assert "tsx" in res_old["hint"]
    assert detect_ts_runner(tmp_path, node_version="v22.23.5")["runner"] == "node-strip-types"
