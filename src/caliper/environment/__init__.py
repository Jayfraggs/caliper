"""L4 environment and diagnostics package."""

from caliper.environment.basic import (
    EnvironmentSnapshot,
    build_minimal_project_record,
    capture_environment,
    normalize_os_name,
)
from caliper.environment.comparability import (
    EnvironmentComparison,
    EnvironmentRecord,
    FieldDifference,
    capture_environment_record,
    compare_environments,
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
    "EnvironmentComparison",
    "EnvironmentRecord",
    "EnvironmentSnapshot",
    "FieldDifference",
    "build_minimal_project_record",
    "capture_environment",
    "capture_environment_record",
    "capture_full_environment",
    "compare_environments",
    "default_capability_registry",
    "inspect_git",
    "normalize_os_name",
    "run_doctor",
]
