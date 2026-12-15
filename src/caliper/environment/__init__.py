"""L3 environment and diagnostics package."""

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

__all__ = [
    "DoctorCheck",
    "DoctorReport",
    "EnvironmentSnapshot",
    "build_minimal_project_record",
    "capture_environment",
    "default_capability_registry",
    "normalize_os_name",
    "run_doctor",
]
