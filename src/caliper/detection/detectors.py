"""Static, non-executing ecosystem detectors and generic fallback (L4)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from caliper.detection.file_index import FileIndex, UnsafeFileError
from caliper.detection.models import (
    Confidence,
    Conflict,
    DeclaredVsObserved,
    DetectorResult,
    Evidence,
    Finding,
    FindingCategory,
)

_CONF_RANK = {Confidence.LOW: 0, Confidence.MEDIUM: 1, Confidence.HIGH: 2}
_REQ_NAME_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)")
_GO_BENCH_RE = re.compile(r"^\s*func\s+(Benchmark\w+)\s*\(", re.M)
_PYTHON_FRAMEWORKS = frozenset(
    {
        "django",
        "fastapi",
        "flask",
        "starlette",
        "tornado",
        "aiohttp",
        "pydantic",
        "sqlalchemy",
        "celery",
        "click",
        "typer",
    }
)


class FindingCollector:
    """De-duplicates findings by (category, name, version) and merges evidence."""

    def __init__(self) -> None:
        self._items: dict[tuple[FindingCategory, str, str | None], Finding] = {}
        self.conflicts: list[Conflict] = []
        self.ecosystems: list[str] = []

    def add_ecosystem(self, name: str) -> None:
        if name not in self.ecosystems:
            self.ecosystems.append(name)

    def add(
        self,
        category: FindingCategory,
        name: str,
        *,
        version: str | None = None,
        confidence: Confidence = Confidence.HIGH,
        evidence: list[Evidence] | None = None,
        declared_vs_observed: DeclaredVsObserved = DeclaredVsObserved.DECLARED,
    ) -> None:
        key = (category, name, version)
        ev_list = list(evidence or [])
        if key not in self._items:
            self._items[key] = Finding(
                category=category,
                name=name,
                version=version,
                confidence=confidence,
                evidence=ev_list,
                declared_vs_observed=declared_vs_observed,
            )
            return

        existing = self._items[key]
        seen_ev = {(e.path, e.ref) for e in existing.evidence}
        for ev in ev_list:
            if (ev.path, ev.ref) not in seen_ev:
                existing.evidence.append(ev)
                seen_ev.add((ev.path, ev.ref))
        if _CONF_RANK[confidence] > _CONF_RANK[existing.confidence]:
            existing.confidence = confidence
        if declared_vs_observed == DeclaredVsObserved.OBSERVED:
            existing.declared_vs_observed = DeclaredVsObserved.OBSERVED

    def add_conflict(self, category: str, message: str, evidence: list[Evidence]) -> None:
        self.conflicts.append(Conflict(category=category, message=message, evidence=evidence))

    @property
    def findings(self) -> list[Finding]:
        return list(self._items.values())


def _join_rel(subroot: str, name: str) -> str:
    return name if subroot in ("", ".") else f"{subroot.rstrip('/')}/{name}"


def _detect_python(index: FileIndex, subroot: str, files: set[str], col: FindingCollector) -> None:
    py_signals = [
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        "uv.lock",
        "poetry.lock",
        "Pipfile.lock",
        ".python-version",
        "pytest.ini",
    ]
    req_files = sorted(f for f in files if f.startswith("requirements") and f.endswith(".txt"))
    has_py = any(s in files for s in py_signals) or bool(req_files)
    if not has_py:
        return

    col.add_ecosystem("python")
    if "pyproject.toml" in files:
        rel = _join_rel(subroot, "pyproject.toml")
        data = index.parse_toml(rel)
        if data is not None:
            col.add(
                FindingCategory.LANGUAGE,
                "python",
                confidence=Confidence.HIGH,
                evidence=[Evidence(path=rel, ref="pyproject.toml")],
                declared_vs_observed=DeclaredVsObserved.DECLARED,
            )
            proj = data.get("project", {})
            if isinstance(proj, dict):
                req_py = proj.get("requires-python")
                if isinstance(req_py, str):
                    col.add(
                        FindingCategory.RUNTIME,
                        "python",
                        version=req_py,
                        confidence=Confidence.HIGH,
                        evidence=[Evidence(path=rel, ref="project.requires-python")],
                    )
                deps = proj.get("dependencies", [])
                opt = proj.get("optional-dependencies", {})
                all_deps: list[str] = []
                if isinstance(deps, list):
                    all_deps.extend(str(d) for d in deps)
                if isinstance(opt, dict):
                    for grp in opt.values():
                        if isinstance(grp, list):
                            all_deps.extend(str(d) for d in grp)
                for dep in all_deps:
                    m = _REQ_NAME_RE.match(dep)
                    if not m:
                        continue
                    pkg = m.group(1).lower()
                    if pkg == "pytest":
                        col.add(
                            FindingCategory.TEST_FRAMEWORK,
                            "pytest",
                            confidence=Confidence.HIGH,
                            evidence=[Evidence(path=rel, ref="project.dependencies")],
                        )
                    elif pkg in {"pytest-benchmark", "pyperf"}:
                        col.add(
                            FindingCategory.BENCHMARK_FRAMEWORK,
                            pkg,
                            confidence=Confidence.HIGH,
                            evidence=[Evidence(path=rel, ref="project.dependencies")],
                        )
                    elif pkg in _PYTHON_FRAMEWORKS:
                        col.add(
                            FindingCategory.FRAMEWORK,
                            pkg,
                            confidence=Confidence.HIGH,
                            evidence=[Evidence(path=rel, ref="project.dependencies")],
                        )

            bs = data.get("build-system", {})
            if isinstance(bs, dict) and isinstance(bs.get("build-backend"), str):
                col.add(
                    FindingCategory.BUILD_SYSTEM,
                    bs["build-backend"],
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref="build-system.build-backend")],
                )
            tool = data.get("tool", {})
            if isinstance(tool, dict):
                if "pytest" in tool:
                    col.add(
                        FindingCategory.TEST_FRAMEWORK,
                        "pytest",
                        confidence=Confidence.HIGH,
                        evidence=[Evidence(path=rel, ref="tool.pytest")],
                    )
                if "poetry" in tool:
                    col.add(
                        FindingCategory.PACKAGE_MANAGER,
                        "poetry",
                        confidence=Confidence.HIGH,
                        evidence=[Evidence(path=rel, ref="tool.poetry")],
                    )
                if "uv" in tool:
                    col.add(
                        FindingCategory.PACKAGE_MANAGER,
                        "uv",
                        confidence=Confidence.HIGH,
                        evidence=[Evidence(path=rel, ref="tool.uv")],
                    )

    for req in req_files:
        rel = _join_rel(subroot, req)
        txt = index.read_text(rel) or ""
        col.add(
            FindingCategory.LANGUAGE,
            "python",
            confidence=Confidence.MEDIUM,
            evidence=[Evidence(path=rel, ref=req)],
        )
        for lineno, line in enumerate(txt.splitlines(), start=1):
            stripped = line.split("#", 1)[0].strip()
            m = _REQ_NAME_RE.match(stripped)
            if not m:
                continue
            pkg = m.group(1).lower()
            if pkg in {"pytest-benchmark", "pyperf"}:
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    pkg,
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"line {lineno}")],
                )
            elif pkg == "pytest":
                col.add(
                    FindingCategory.TEST_FRAMEWORK,
                    "pytest",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"line {lineno}")],
                )
            elif pkg in _PYTHON_FRAMEWORKS:
                col.add(
                    FindingCategory.FRAMEWORK,
                    pkg,
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"line {lineno}")],
                )

    if "setup.py" in files:
        rel = _join_rel(subroot, "setup.py")
        col.add(
            FindingCategory.BUILD_SYSTEM,
            "setuptools",
            confidence=Confidence.LOW,
            evidence=[Evidence(path=rel, ref="setup.py (text only)")],
        )
    if ".python-version" in files:
        rel = _join_rel(subroot, ".python-version")
        ver = (index.read_text(rel) or "").strip().splitlines()[0] if index.read_text(rel) else None
        col.add(
            FindingCategory.RUNTIME,
            "python",
            version=ver,
            confidence=Confidence.HIGH,
            evidence=[Evidence(path=rel, ref=".python-version")],
        )

    py_locks = [
        (lf, pm)
        for lf, pm in (("uv.lock", "uv"), ("poetry.lock", "poetry"), ("Pipfile.lock", "pipenv"))
        if lf in files
    ]
    for lf, pm in py_locks:
        col.add(
            FindingCategory.PACKAGE_MANAGER,
            pm,
            confidence=Confidence.HIGH,
            evidence=[Evidence(path=_join_rel(subroot, lf), ref=lf)],
        )
    if len(py_locks) > 1:
        col.add_conflict(
            "package_manager",
            f"Multiple Python lockfiles present: {', '.join(lf for lf, _ in py_locks)}",
            [Evidence(path=_join_rel(subroot, lf), ref=lf) for lf, _ in py_locks],
        )


def _detect_rust(index: FileIndex, subroot: str, files: set[str], col: FindingCollector) -> None:
    if "Cargo.toml" not in files:
        return
    col.add_ecosystem("rust")
    rel = _join_rel(subroot, "Cargo.toml")
    col.add(
        FindingCategory.LANGUAGE,
        "rust",
        confidence=Confidence.HIGH,
        evidence=[Evidence(path=rel, ref="Cargo.toml")],
    )
    col.add(
        FindingCategory.BUILD_SYSTEM,
        "cargo",
        confidence=Confidence.HIGH,
        evidence=[Evidence(path=rel, ref="Cargo.toml")],
    )
    data = index.parse_toml(rel)
    if data is not None:
        if "bench" in data:
            col.add(
                FindingCategory.BENCHMARK_FRAMEWORK,
                "cargo-bench",
                confidence=Confidence.HIGH,
                evidence=[Evidence(path=rel, ref="[[bench]]")],
            )
        for sec in ("dependencies", "dev-dependencies"):
            deps = data.get(sec, {})
            if isinstance(deps, dict) and "criterion" in deps:
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "criterion",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"{sec}.criterion")],
                )
    for tc in ("rust-toolchain.toml", "rust-toolchain"):
        if tc in files:
            tc_rel = _join_rel(subroot, tc)
            col.add(
                FindingCategory.RUNTIME,
                "rust",
                confidence=Confidence.MEDIUM,
                evidence=[Evidence(path=tc_rel, ref=tc)],
            )


def _detect_js_ts(index: FileIndex, subroot: str, files: set[str], col: FindingCollector) -> None:
    has_pkg = "package.json" in files
    has_ts = "tsconfig.json" in files
    if not has_pkg and not has_ts:
        return

    if has_pkg:
        col.add_ecosystem("javascript")
        rel = _join_rel(subroot, "package.json")
        col.add(
            FindingCategory.LANGUAGE,
            "javascript",
            confidence=Confidence.HIGH,
            evidence=[Evidence(path=rel, ref="package.json")],
        )
        data = index.parse_json(rel)
        if data is not None:
            engines = data.get("engines", {})
            if isinstance(engines, dict) and isinstance(engines.get("node"), str):
                col.add(
                    FindingCategory.RUNTIME,
                    "node",
                    version=engines["node"],
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref="engines.node")],
                )
            pm = data.get("packageManager")
            if isinstance(pm, str):
                col.add(
                    FindingCategory.PACKAGE_MANAGER,
                    pm.split("@", 1)[0],
                    version=pm.split("@", 1)[1] if "@" in pm else None,
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref="packageManager")],
                )
            all_deps: dict[str, str] = {}
            for sec in ("dependencies", "devDependencies"):
                sec_map = data.get(sec, {})
                if isinstance(sec_map, dict):
                    for k, v in sec_map.items():
                        all_deps[str(k)] = str(v)
            if "typescript" in all_deps:
                col.add_ecosystem("typescript")
                col.add(
                    FindingCategory.LANGUAGE,
                    "typescript",
                    version=all_deps["typescript"],
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref="dependencies.typescript")],
                )
            if "benchmark" in all_deps:
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "benchmark.js",
                    version=all_deps["benchmark"],
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref="dependencies.benchmark")],
                )
            for tf in ("vitest", "jest", "mocha"):
                if tf in all_deps:
                    col.add(
                        FindingCategory.TEST_FRAMEWORK,
                        tf,
                        version=all_deps[tf],
                        confidence=Confidence.HIGH,
                        evidence=[Evidence(path=rel, ref=f"dependencies.{tf}")],
                    )
            for fw in ("next", "vite", "webpack"):
                if fw in all_deps:
                    col.add(
                        FindingCategory.FRAMEWORK,
                        fw,
                        version=all_deps[fw],
                        confidence=Confidence.HIGH,
                        evidence=[Evidence(path=rel, ref=f"dependencies.{fw}")],
                    )

    if ".nvmrc" in files:
        nvm_rel = _join_rel(subroot, ".nvmrc")
        ver = (index.read_text(nvm_rel) or "").strip() or None
        col.add(
            FindingCategory.RUNTIME,
            "node",
            version=ver,
            confidence=Confidence.HIGH,
            evidence=[Evidence(path=nvm_rel, ref=".nvmrc")],
        )

    if has_ts:
        col.add_ecosystem("typescript")
        ts_rel = _join_rel(subroot, "tsconfig.json")
        col.add(
            FindingCategory.LANGUAGE,
            "typescript",
            confidence=Confidence.HIGH,
            evidence=[Evidence(path=ts_rel, ref="tsconfig.json")],
        )

    js_locks = [
        (lf, pm)
        for lf, pm in (
            ("package-lock.json", "npm"),
            ("yarn.lock", "yarn"),
            ("pnpm-lock.yaml", "pnpm"),
            ("bun.lockb", "bun"),
            ("bun.lock", "bun"),
        )
        if lf in files
    ]
    for lf, pm in js_locks:
        col.add(
            FindingCategory.PACKAGE_MANAGER,
            pm,
            confidence=Confidence.HIGH,
            evidence=[Evidence(path=_join_rel(subroot, lf), ref=lf)],
        )
    if len(js_locks) > 1:
        col.add_conflict(
            "package_manager",
            f"Multiple JS lockfiles present: {', '.join(lf for lf, _ in js_locks)}",
            [Evidence(path=_join_rel(subroot, lf), ref=lf) for lf, _ in js_locks],
        )


def _detect_java(index: FileIndex, subroot: str, files: set[str], col: FindingCollector) -> None:
    has_pom = "pom.xml" in files
    gradle_files = [f for f in ("build.gradle", "build.gradle.kts") if f in files]
    if not has_pom and not gradle_files:
        return

    col.add_ecosystem("java")
    if has_pom:
        rel = _join_rel(subroot, "pom.xml")
        try:
            root_el = index.parse_xml_safe(rel)
        except UnsafeFileError as exc:
            col.add_conflict("security", str(exc), [Evidence(path=rel, ref="DOCTYPE/ENTITY")])
            root_el = None
        if root_el is not None:
            col.add(
                FindingCategory.LANGUAGE,
                "java",
                confidence=Confidence.HIGH,
                evidence=[Evidence(path=rel, ref="pom.xml")],
            )
            col.add(
                FindingCategory.BUILD_SYSTEM,
                "maven",
                confidence=Confidence.HIGH,
                evidence=[Evidence(path=rel, ref="pom.xml")],
            )
            txt = index.read_text(rel) or ""
            if "jmh-core" in txt:
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "jmh",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref="jmh-core")],
                )

    for gf in gradle_files:
        rel = _join_rel(subroot, gf)
        col.add(
            FindingCategory.LANGUAGE,
            "java",
            confidence=Confidence.LOW,
            evidence=[Evidence(path=rel, ref=f"{gf} (heuristic)")],
        )
        col.add(
            FindingCategory.BUILD_SYSTEM,
            "gradle",
            confidence=Confidence.LOW,
            evidence=[Evidence(path=rel, ref=f"{gf} (heuristic)")],
        )
        txt = index.read_text(rel) or ""
        if "jmh" in txt.lower():
            col.add(
                FindingCategory.BENCHMARK_FRAMEWORK,
                "jmh",
                confidence=Confidence.LOW,
                evidence=[Evidence(path=rel, ref="jmh text heuristic")],
            )


def _detect_cpp(index: FileIndex, subroot: str, files: set[str], col: FindingCollector) -> None:
    markers = [
        f for f in ("CMakeLists.txt", "meson.build", "vcpkg.json", "conanfile.txt") if f in files
    ]
    if not markers:
        return
    col.add_ecosystem("c/c++")
    for mk in markers:
        rel = _join_rel(subroot, mk)
        conf = Confidence.HIGH if mk in {"vcpkg.json", "meson.build"} else Confidence.LOW
        col.add(
            FindingCategory.LANGUAGE,
            "c/c++",
            confidence=conf,
            evidence=[Evidence(path=rel, ref=mk)],
        )
        if mk == "CMakeLists.txt":
            col.add(
                FindingCategory.BUILD_SYSTEM,
                "cmake",
                confidence=Confidence.LOW,
                evidence=[Evidence(path=rel, ref="CMakeLists.txt (heuristic)")],
            )
            txt = index.read_text(rel) or ""
            if "benchmark" in txt.lower():
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "google-benchmark",
                    confidence=Confidence.LOW,
                    evidence=[Evidence(path=rel, ref="benchmark text heuristic")],
                )
        elif mk == "meson.build":
            col.add(
                FindingCategory.BUILD_SYSTEM,
                "meson",
                confidence=Confidence.MEDIUM,
                evidence=[Evidence(path=rel, ref="meson.build")],
            )


def _detect_go(index: FileIndex, subroot: str, files: set[str], col: FindingCollector) -> None:
    if "go.mod" not in files and "go.work" not in files:
        return
    col.add_ecosystem("go")
    if "go.mod" in files:
        rel = _join_rel(subroot, "go.mod")
        col.add(
            FindingCategory.LANGUAGE,
            "go",
            confidence=Confidence.HIGH,
            evidence=[Evidence(path=rel, ref="go.mod")],
        )
        txt = index.read_text(rel) or ""
        m = re.search(r"^go\s+(\S+)", txt, re.M)
        if m:
            col.add(
                FindingCategory.RUNTIME,
                "go",
                version=m.group(1),
                confidence=Confidence.HIGH,
                evidence=[Evidence(path=rel, ref="go directive")],
            )
    for tf in sorted(f for f in files if f.endswith("_test.go")):
        rel = _join_rel(subroot, tf)
        txt = index.read_text(rel) or ""
        if _GO_BENCH_RE.search(txt):
            col.add(
                FindingCategory.BENCHMARK_FRAMEWORK,
                "go-test-bench",
                confidence=Confidence.HIGH,
                evidence=[Evidence(path=rel, ref="func Benchmark*")],
                declared_vs_observed=DeclaredVsObserved.OBSERVED,
            )


def _detect_dotnet(index: FileIndex, subroot: str, files: set[str], col: FindingCollector) -> None:
    csprojs = sorted(f for f in files if f.endswith(".csproj"))
    slns = sorted(f for f in files if f.endswith(".sln"))
    if not csprojs and not slns and "global.json" not in files:
        return
    col.add_ecosystem("dotnet")
    for cs in csprojs:
        rel = _join_rel(subroot, cs)
        try:
            el = index.parse_xml_safe(rel)
        except UnsafeFileError as exc:
            col.add_conflict("security", str(exc), [Evidence(path=rel, ref="DOCTYPE/ENTITY")])
            el = None
        if el is not None:
            col.add(
                FindingCategory.LANGUAGE,
                "csharp",
                confidence=Confidence.HIGH,
                evidence=[Evidence(path=rel, ref=cs)],
            )
            txt = index.read_text(rel) or ""
            if "BenchmarkDotNet" in txt:
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "benchmarkdotnet",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref="BenchmarkDotNet")],
                )


def _deep_scan_imports(index: FileIndex, subroot: str, col: FindingCollector) -> None:
    """Bounded static import scan (--deep) to upgrade declared -> observed."""
    targets = [
        f
        for f in index.files_under(subroot)
        if Path(f).suffix in {".py", ".rs", ".js", ".ts", ".go", ".java"}
    ][:200]
    for rel_local in targets:
        rel = _join_rel(subroot, rel_local)
        txt = index.read_text(rel)
        if not txt:
            continue
        for lineno, line in enumerate(txt.splitlines()[:200], start=1):
            s = line.strip()
            if s.startswith(("import pytest", "from pytest")):
                col.add(
                    FindingCategory.TEST_FRAMEWORK,
                    "pytest",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"line {lineno}")],
                    declared_vs_observed=DeclaredVsObserved.OBSERVED,
                )
            elif "pyperf" in s and s.startswith(("import ", "from ")):
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "pyperf",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"line {lineno}")],
                    declared_vs_observed=DeclaredVsObserved.OBSERVED,
                )
            elif "criterion::" in s:
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "criterion",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"line {lineno}")],
                    declared_vs_observed=DeclaredVsObserved.OBSERVED,
                )
            elif (
                "require('benchmark')" in s
                or 'require("benchmark")' in s
                or "from 'benchmark'" in s
            ):
                col.add(
                    FindingCategory.BENCHMARK_FRAMEWORK,
                    "benchmark.js",
                    confidence=Confidence.HIGH,
                    evidence=[Evidence(path=rel, ref=f"line {lineno}")],
                    declared_vs_observed=DeclaredVsObserved.OBSERVED,
                )


def compute_file_census(files: list[str]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for f in files:
        ext = Path(f).suffix.lower() or "<no-ext>"
        counts[ext] += 1
    return dict(counts.most_common(15))


@dataclass(frozen=True)
class EcosystemDetector:
    """Formal static detector contract with failure isolation."""

    name: str
    ecosystem: str
    inspects: tuple[str, ...]
    limitations: tuple[str, ...]
    fn: Callable[[FileIndex, str, set[str], FindingCollector], None]
    use_all_files: bool = False


DEFAULT_DETECTORS: tuple[EcosystemDetector, ...] = (
    EcosystemDetector(
        name="python",
        ecosystem="python",
        inspects=("pyproject.toml", "setup.py", "requirements*.txt", "uv.lock", "poetry.lock"),
        limitations=("Static manifest parsing only; setup.py is never executed.",),
        fn=_detect_python,
    ),
    EcosystemDetector(
        name="rust",
        ecosystem="rust",
        inspects=("Cargo.toml", "rust-toolchain.toml"),
        limitations=("Does not evaluate build.rs or proc macros.",),
        fn=_detect_rust,
    ),
    EcosystemDetector(
        name="js_ts",
        ecosystem="javascript/typescript",
        inspects=("package.json", "tsconfig.json", ".nvmrc", "lockfiles"),
        limitations=("Does not execute npm scripts or resolve workspaces dynamically.",),
        fn=_detect_js_ts,
    ),
    EcosystemDetector(
        name="java",
        ecosystem="java",
        inspects=("pom.xml", "build.gradle", "build.gradle.kts"),
        limitations=("Gradle files use heuristic text checks only.",),
        fn=_detect_java,
    ),
    EcosystemDetector(
        name="cpp",
        ecosystem="c/c++",
        inspects=("CMakeLists.txt", "meson.build", "vcpkg.json", "conanfile.txt"),
        limitations=("CMake parsing is heuristic text matching only.",),
        fn=_detect_cpp,
    ),
    EcosystemDetector(
        name="go",
        ecosystem="go",
        inspects=("go.mod", "go.work", "*_test.go"),
        limitations=("Static regex scan for Benchmark* functions only.",),
        fn=_detect_go,
        use_all_files=True,
    ),
    EcosystemDetector(
        name="dotnet",
        ecosystem="dotnet",
        inspects=("*.csproj", "*.sln", "global.json"),
        limitations=("XML parsed safely without MSBuild evaluation.",),
        fn=_detect_dotnet,
    ),
)


def detect_root(
    index: FileIndex,
    subroot: str,
    *,
    deep: bool = False,
) -> tuple[FindingCollector, dict[str, int]]:
    col, census, _ = run_detectors(index, subroot, deep=deep)
    return col, census


def run_detectors(
    index: FileIndex,
    subroot: str,
    *,
    deep: bool = False,
    detectors: tuple[EcosystemDetector, ...] | None = None,
) -> tuple[FindingCollector, dict[str, int], list[DetectorResult]]:
    """Run registered detectors deterministically with per-detector failure isolation."""
    col = FindingCollector()
    local_files = index.files_under(subroot)
    top_level = {f for f in local_files if "/" not in f}
    all_local = set(local_files)
    results: list[DetectorResult] = []

    for det in detectors if detectors is not None else DEFAULT_DETECTORS:
        target_files = all_local if det.use_all_files else top_level
        try:
            det.fn(index, subroot, target_files, col)
            status = "ok"
            error = None
        except Exception as exc:
            status = "error"
            error = str(exc)
        results.append(
            DetectorResult(
                name=det.name,
                ecosystem=det.ecosystem,
                inspects=list(det.inspects),
                limitations=list(det.limitations),
                status=status,
                error=error,
            )
        )

    if deep:
        _deep_scan_imports(index, subroot, col)

    # Generic fallback entry points if no ecosystem detected
    if not col.ecosystems:
        for f in sorted(local_files):
            name = Path(f).name
            if name.startswith("main.") or name == "Makefile" or f.startswith("scripts/"):
                col.add(
                    FindingCategory.ENTRY_POINT,
                    f,
                    confidence=Confidence.LOW,
                    evidence=[Evidence(path=_join_rel(subroot, f), ref="filename heuristic")],
                    declared_vs_observed=DeclaredVsObserved.OBSERVED,
                )

    return col, compute_file_census(local_files), results
