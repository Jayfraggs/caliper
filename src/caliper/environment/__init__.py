"""L4 environment and diagnostics package."""

from caliper.environment.basic import (
    EnvironmentSnapshot,
    build_minimal_project_record,
    capture_environment,
    normalize_os_name,
)
from caliper.environment.doctor import (
    DoctorCheck,
    DoctorReport,
    default_capability_registry,
    run_doctor,
)
from caliper.environment.git_info import inspect_git
from caliper.environment.hardware import capture_full_environment

__all__ = [
    "DoctorCheck",
    "DoctorReport",
    "EnvironmentSnapshot",
    "build_minimal_project_record",
    "capture_environment",
    "capture_full_environment",
    "default_capability_registry",
    "inspect_git",
    "normalize_os_name",
    "run_doctor",
]
