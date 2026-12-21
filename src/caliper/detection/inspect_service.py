"""Orchestrates read-only project inspection, suggestions, and persistence (L4)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from caliper.config import ConfigError, load_config
from caliper.detection.detectors import run_detectors
from caliper.detection.file_index import FileIndex
from caliper.detection.models import (
    Confidence,
    Evidence,
    HotspotHeuristic,
    InspectionReport,
    RootInspection,
    Suggestion,
)
from caliper.detection.monorepo import discover_roots
from caliper.environment import capture_full_environment, inspect_git
from caliper.integrations import CapabilityRegistry, register_detection_capabilities
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.storage import JsonStorage
from caliper.utils import utc_now_iso


def derive_project_id(project_name: str) -> str:
    """Derive a deterministic, Windows-safe project ID from the project name."""
    norm = project_name.strip().lower() or "project"
    digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]
    return f"proj-{digest}"


def _build_suggestions_and_heuristics(
    index: FileIndex,
    subroot: str,
    ecosystems: list[str],
    findings: list[Any],
    caps_by_name: dict[str, CapabilityResult],
) -> tuple[list[str], list[Suggestion], list[HotspotHeuristic]]:
    missing: list[str] = []
    suggestions: list[Suggestion] = []
    heuristics: list[HotspotHeuristic] = []

    bench_findings = [f for f in findings if f.category.value == "benchmark_framework"]
    for bf in bench_findings:
        cap = caps_by_name.get(bf.name)
        if cap and cap.status != CapabilityStatus.AVAILABLE:
            missing.append(f"{bf.name} ({cap.status.value}): optional install requires approval")
        suggestions.append(
            Suggestion(
                title=f"Use {bf.name} for benchmarking",
                reason=f"{bf.name} is declared in this root.",
                evidence=bf.evidence[:3],
                optional_install_requires_approval=bool(
                    cap and cap.status != CapabilityStatus.AVAILABLE
                ),
            )
        )

    if "python" in ecosystems and not bench_findings:
        suggestions.append(
            Suggestion(
                title="Profile with cProfile or py-spy before adding microbenchmarks",
                reason="Python project detected with no declared benchmark framework.",
                evidence=[Evidence(path=subroot, ref="ecosystem: python")],
                optional_install_requires_approval=True,
            )
        )
        pyspy = caps_by_name.get("py-spy")
        if pyspy and pyspy.status != CapabilityStatus.AVAILABLE:
            missing.append(
                "py-spy (unavailable): optional sampling profiler; install requires approval"
            )

    if "rust" in ecosystems and not bench_findings:
        suggestions.append(
            Suggestion(
                title="Add Criterion or cargo bench targets for hot paths",
                reason="Rust/Cargo project detected with no declared benchmark target.",
                evidence=[Evidence(path=subroot, ref="ecosystem: rust")],
                optional_install_requires_approval=False,
            )
        )

    # Low-confidence hotspot heuristics
    local_files = index.files_under(subroot)
    for f in local_files:
        low = f.lower()
        if any(tok in low for tok in ("bench", "perf")) and len(heuristics) < 15:
            heuristics.append(
                HotspotHeuristic(
                    path=f if subroot == "." else f"{subroot}/{f}",
                    reason="Filename/directory contains bench/perf heuristic marker",
                    confidence=Confidence.LOW,
                )
            )
        elif Path(f).suffix in {".py", ".rs", ".js", ".ts", ".go", ".java", ".cpp"}:
            p = index.root / (f if subroot == "." else f"{subroot}/{f}")
            try:
                if (
                    not p.is_symlink()
                    and p.stat(follow_symlinks=False).st_size > 20_000
                    and len(heuristics) < 15
                ):
                    heuristics.append(
                        HotspotHeuristic(
                            path=f if subroot == "." else f"{subroot}/{f}",
                            reason="Large source file (>20 KB) heuristic",
                            confidence=Confidence.LOW,
                        )
                    )
            except OSError:
                pass

    return missing, suggestions, heuristics


def inspect_project(
    project_root: Path,
    *,
    deep: bool = False,
    max_depth: int = 8,
    max_files: int = 5000,
) -> InspectionReport:
    """Inspect a project read-only without executing any project code."""
    root = project_root.resolve()
    cfg_path = root / ".caliper" / "config.yaml"
    detection_mode = "automatic"
    configured_name = "auto"
    if cfg_path.is_file():
        try:
            cfg = load_config(cfg_path)
            detection_mode = cfg.project.detection
            configured_name = cfg.project.name
        except ConfigError:
            pass

    project_name = root.name if configured_name == "auto" else configured_name
    project_id = derive_project_id(project_name)

    reg = register_detection_capabilities(CapabilityRegistry())
    caps = reg.check_all()
    caps_by_name = {c.name: c for c in caps}

    env = capture_full_environment(root)
    git_data = inspect_git(root)

    if detection_mode == "manual":
        return InspectionReport(
            project_id=project_id,
            project_name=project_name,
            root=str(root),
            detection_mode="manual",
            roots=[
                RootInspection(
                    root=".",
                    note="project.detection is set to 'manual'; automatic scanning skipped.",
                )
            ],
            environment=env,
            git=git_data,
            capabilities=[c.model_dump(mode="json") for c in caps],
        )

    index = FileIndex(root, max_depth=max_depth, max_files=max_files)
    subroots = discover_roots(index)
    root_inspections: list[RootInspection] = []

    for sub in subroots:
        col, census, det_results = run_detectors(index, sub, deep=deep)
        missing, suggestions, heuristics = _build_suggestions_and_heuristics(
            index, sub, col.ecosystems, col.findings, caps_by_name
        )
        note = None
        if not col.ecosystems:
            note = (
                "No recognized ecosystem detected; reporting file census and generic entry points."
            )
        root_inspections.append(
            RootInspection(
                root=sub,
                ecosystems=col.ecosystems,
                findings=col.findings,
                conflicts=col.conflicts,
                missing_tools=missing,
                suggestions=suggestions,
                heuristics=heuristics,
                file_census=census,
                detectors=det_results,
                deep_scanned=deep,
                note=note,
            )
        )

    return InspectionReport(
        project_id=project_id,
        project_name=project_name,
        root=str(root),
        detection_mode=detection_mode,
        truncated=index.truncated,
        truncation_reasons=index.truncation_reasons,
        roots=root_inspections,
        environment=env,
        git=git_data,
        capabilities=[c.model_dump(mode="json") for c in caps],
    )


def save_project_inspection(project_root: Path, report: InspectionReport) -> Path:
    """Persist `.caliper/project.json` through JsonStorage."""
    caliper_dir = project_root.resolve() / ".caliper"
    storage = JsonStorage(caliper_dir)
    storage.ensure_layout()

    all_langs: list[str] = []
    all_frameworks: list[str] = []
    all_builds: list[str] = []
    all_tests: list[str] = []
    for r in report.roots:
        for f in r.findings:
            if f.category.value == "language" and f.name not in all_langs:
                all_langs.append(f.name)
            elif f.category.value == "framework" and f.name not in all_frameworks:
                all_frameworks.append(f.name)
            elif f.category.value == "build_system" and f.name not in all_builds:
                all_builds.append(f.name)
            elif f.category.value == "test_framework" and f.name not in all_tests:
                all_tests.append(f.name)

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "id": report.project_id,
        "project_id": report.project_id,
        "name": report.project_name,
        "languages": all_langs,
        "frameworks": all_frameworks,
        "build_systems": all_builds,
        "test_frameworks": all_tests,
        "platform": report.environment.get("os_name", "unknown"),
        "detected_at": utc_now_iso(),
        "created_at": utc_now_iso(),
        "source": "caliper.inspect",
        "roots": [r.root for r in report.roots],
    }
    proj_path = caliper_dir / "project.json"
    storage.write_json_atomic(proj_path, payload)
    return proj_path
