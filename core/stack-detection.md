# Stack Detection and Tool Inventory

Goal: understand what you are optimizing and what you can measure with, in a few minutes, without running anything expensive. Load only the modules the result points to.

## 1. Detect the stack

Look for these files at the repository root and in obvious subdirectories. Mixed repositories are common; list every layer.

| Signal | Likely stack | Load |
|---|---|---|
| `pyproject.toml`, `requirements*.txt`, `setup.py`, `*.py` | Python | [python](../languages/python.md) |
| `Cargo.toml` | Rust | [rust](../languages/rust.md) |
| `package.json`, `tsconfig.json` | JavaScript/TypeScript (Node or browser) | [javascript-typescript](../languages/javascript-typescript.md) |
| `CMakeLists.txt`, `Makefile`, `meson.build`, `*.c`, `*.cc`, `*.cpp` | C/C++ | [cpp](../languages/cpp.md) |
| `pom.xml`, `build.gradle(.kts)` | Java/JVM | [java](../languages/java.md) |
| `go.mod` | Go | [go](../languages/go.md) |
| `*.csproj`, `*.sln` | C#/.NET | [csharp](../languages/csharp.md) |
| Anything else | See fallback | [other-languages](../languages/other-languages.md) |

| Signal | Likely concern | Load |
|---|---|---|
| ORM models, `migrations/`, SQL files, DB drivers in dependencies | Database | [database](../profiling/database.md) |
| HTTP framework, `Dockerfile`, k8s manifests, queue clients | Service, I/O, scalability | [io-network](../profiling/io-network.md), [scalability](../profiling/scalability.md) |
| `torch`, `tensorflow`, `jax`, `onnxruntime`, `.cu` files, CUDA/ROCm in Dockerfile | GPU / ML inference | [gpu](../profiling/gpu.md) |
| `webpack`, `vite`, `next`, `react`, `vue`, service worker | Frontend and web vitals | [javascript-typescript](../languages/javascript-typescript.md) |
| `*.kt`/`*.swift`, `AndroidManifest.xml`, `*.xcodeproj` | Mobile | [system-level](../profiling/system-level.md) |
| Linker scripts, `no_std`, RTOS config, `platformio.ini` | Embedded | [system-level](../profiling/system-level.md) |
| `numpy`, `pandas`, `polars`, `scipy`, Spark/Beam configs | Data and numerical work | [data-processing](../patterns/data-processing.md) |

## 2. Find existing performance assets

Prefer what the project already has. Search for:

- Benchmarks: `bench/`, `benches/`, `benchmarks/`, `*_bench*`, `*.bench.*`, `[tool.pytest.ini_options]` benchmark settings, `criterion` in `Cargo.toml`, JMH plugin, `BenchmarkDotNet` package, Go `Benchmark*` functions.
- Performance notes or history: `PERF.md`, `perf/`, `docs/performance*`, saved baselines (`.benchmarks/`, `target/criterion/`).
- CI: `.github/workflows/`, `.gitlab-ci.yml`, `Jenkinsfile`, `azure-pipelines.yml`; look for existing benchmark or budget jobs.
- Observability: OpenTelemetry config, Prometheus scrape config, Grafana dashboards, APM agents.
- Agent instructions: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/`, contributing guides. Obey project rules about commands, tests, and style.

## 3. Inventory tools (read-only checks)

Check availability without installing anything. Examples (adapt to the OS):

```
command -v perf hyperfine valgrind heaptrack py-spy k6 locust autocannon nsys ncu
python -c "import memray"       # exits non-zero if absent
cargo --list | grep -E "flamegraph|criterion|bench"
go version; java -version; dotnet --info
```

Record what exists and what is missing. Then:

1. Prefer tools already used by the project.
2. For a missing tool, name it, say what question it answers, and offer a lighter alternative that is already present (stdlib profilers, built-in timers, `time`).
3. Ask before installing system-level packages or anything needing elevated privileges. Installing a project-local dev dependency is a dependency change: mention it.

## 4. Check run safety

Before running anything, confirm:

- Is this a development or test environment? Never point load generators or profilers at production without RED approval ([risk-classification](risk-classification.md)).
- Will the benchmark touch real data, external APIs, billing, or shared databases? Use fixtures, mocks, or a disposable copy.
- How long and how expensive is the suite? Ask before anything long-running or costly.

## 5. Output of this step

Write a short summary (in the conversation or the report) with: stack layers, entry points and hot-path candidates, existing benchmarks and tests, available and missing tools, constraints (platform, environment, requirements), and the modules you will load next.
