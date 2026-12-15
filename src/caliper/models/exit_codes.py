"""Central exit-code registry for the Caliper CLI (D-06)."""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """Process exit codes returned by the Caliper CLI."""

    SUCCESS = 0
    GENERAL_FAILURE = 1
    INVALID_ARGS_OR_CONFIG = 2
    EXECUTION_FAILURE = 3
    REGRESSION_DETECTED = 4
    VALIDATION_OR_CORRECTNESS_FAILURE = 5
    INCONCLUSIVE = 6
    SAFETY_BLOCKED = 7
    TOOL_UNAVAILABLE = 8
    RUN_LOCK_HELD = 9
