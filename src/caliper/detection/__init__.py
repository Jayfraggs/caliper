"""L4 read-only project intelligence package."""

from caliper.detection.file_index import FileIndex, UnsafeFileError
from caliper.detection.inspect_service import (
    derive_project_id,
    inspect_project,
    save_project_inspection,
)
from caliper.detection.js_tooling import detect_js_package_manager, detect_ts_runner
from caliper.detection.models import (
    Confidence,
    Conflict,
    DeclaredVsObserved,
    Evidence,
    Finding,
    FindingCategory,
    HotspotHeuristic,
    InspectionReport,
    RootInspection,
    Suggestion,
)
from caliper.detection.rust_profile import inspect_rust_build_profile

__all__ = [
    "Confidence",
    "Conflict",
    "DeclaredVsObserved",
    "Evidence",
    "FileIndex",
    "Finding",
    "FindingCategory",
    "HotspotHeuristic",
    "InspectionReport",
    "RootInspection",
    "Suggestion",
    "UnsafeFileError",
    "derive_project_id",
    "detect_js_package_manager",
    "detect_ts_runner",
    "inspect_project",
    "inspect_rust_build_profile",
    "save_project_inspection",
]
