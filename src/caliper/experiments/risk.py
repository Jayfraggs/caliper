"""Risk classification and conservative diff-based escalation heuristics."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from caliper.experiments.models import ChangeType
from caliper.safety.policy import RiskTier

_TIER_ORDER: dict[RiskTier, int] = {
    RiskTier.GREEN: 0,
    RiskTier.AMBER: 1,
    RiskTier.RED: 2,
}

_CHANGE_TYPE_TIERS: dict[ChangeType, RiskTier] = {
    ChangeType.LOCAL_ALGORITHM: RiskTier.GREEN,
    ChangeType.ALLOCATION_REDUCTION: RiskTier.GREEN,
    ChangeType.CACHING: RiskTier.AMBER,
    ChangeType.CONCURRENCY: RiskTier.AMBER,
    ChangeType.DEPENDENCY: RiskTier.AMBER,
    ChangeType.NUMERIC_PRECISION: RiskTier.AMBER,
    ChangeType.DB_ACCESS: RiskTier.AMBER,
    ChangeType.SCHEMA: RiskTier.RED,
    ChangeType.INFRASTRUCTURE: RiskTier.RED,
    ChangeType.SECURITY_RELEVANT: RiskTier.RED,
    ChangeType.PUBLIC_API: RiskTier.RED,
    ChangeType.TEST_OR_VALIDATION_CHANGE: RiskTier.RED,
    ChangeType.OTHER: RiskTier.RED,
}

_MANIFEST_FILENAMES = {
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    "poetry.lock",
    "uv.lock",
    "setup.py",
    "setup.cfg",
    "package.json",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "cargo.toml",
    "cargo.lock",
    "go.mod",
    "go.sum",
}


def higher_tier(a: RiskTier, b: RiskTier) -> RiskTier:
    """Return the higher (more conservative) of two RiskTiers."""
    return a if _TIER_ORDER[a] >= _TIER_ORDER[b] else b


def classify_change_type(change_type: ChangeType | str) -> RiskTier:
    """Classify a declared change_type into GREEN, AMBER, or RED (unknown -> RED)."""
    try:
        ct = ChangeType(change_type)
    except ValueError:
        return RiskTier.RED
    return _CHANGE_TYPE_TIERS.get(ct, RiskTier.RED)


def inspect_diff_escalations(
    changed_files: Sequence[str],
    diff_text: str,
    *,
    declared_scope: Sequence[str] = (),
    sensitive_patterns: Sequence[str] = (
        "auth",
        "security",
        "permission",
        "crypto",
        "token",
        "secret",
        "password",
    ),
) -> tuple[RiskTier, list[str], list[str]]:
    """Inspect changed files and diff text for conservative risk escalation.

    Returns (escalated_min_tier, escalation_flags, warnings).
    """
    min_tier = RiskTier.GREEN
    flags: list[str] = []
    warnings: list[str] = []

    for fpath in changed_files:
        name_lower = Path(fpath).name.lower()
        path_lower = fpath.lower()

        if name_lower in _MANIFEST_FILENAMES or name_lower.startswith("requirements"):
            min_tier = higher_tier(min_tier, RiskTier.AMBER)
            flags.append(f"dependency_manifest_touched:{fpath}")

        if any(pat.lower() in path_lower for pat in sensitive_patterns):
            min_tier = higher_tier(min_tier, RiskTier.RED)
            flags.append(f"sensitive_file_touched:{fpath}")

        if declared_scope and not any(
            fpath == scope or fpath.startswith(scope.rstrip("/") + "/") for scope in declared_scope
        ):
            warnings.append(f"outside_declared_scope:{fpath}")

    if diff_text:
        for line in diff_text.splitlines():
            if line.startswith("---") or line.startswith("+++"):
                continue
            if line.startswith("-"):
                stripped = line[1:].strip()
                if (
                    stripped.startswith("def test_")
                    or stripped.startswith("async def test_")
                    or stripped.startswith("assert ")
                    or stripped.startswith("it(")
                    or stripped.startswith("test(")
                    or stripped.startswith("expect(")
                ):
                    min_tier = higher_tier(min_tier, RiskTier.RED)
                    if "test_or_assertion_weakened" not in flags:
                        flags.append("test_or_assertion_weakened")
            elif line.startswith("+"):
                stripped = line[1:].strip()
                if (
                    "@pytest.mark.skip" in stripped
                    or "pytest.skip(" in stripped
                    or ".skip(" in stripped
                    or stripped == "assert True"
                ):
                    min_tier = higher_tier(min_tier, RiskTier.RED)
                    if "test_or_assertion_weakened" not in flags:
                        flags.append("test_or_assertion_weakened")

    return min_tier, flags, warnings
