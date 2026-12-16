"""Loader and resolver for `.caliper/budgets.yaml` performance budgets."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from caliper.regression.models import BudgetsFile, PerformanceBudget


def default_budgets_path(project_root: Path) -> Path:
    """Return the default budgets file path inside a project."""
    return project_root / ".caliper" / "budgets.yaml"


def load_budgets(path: Path) -> BudgetsFile:
    """Load and validate a budgets YAML file."""
    if not path.exists():
        raise FileNotFoundError(f"Budgets file not found: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw is None:
        return BudgetsFile()
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid budgets YAML in {path}: expected mapping")
    try:
        return BudgetsFile.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"Invalid budgets configuration in {path}: {exc}") from exc


def load_budgets_if_present(project_root: Path) -> BudgetsFile:
    """Load `.caliper/budgets.yaml` if present, otherwise return an empty BudgetsFile."""
    path = default_budgets_path(project_root)
    if not path.exists():
        return BudgetsFile()
    return load_budgets(path)


def resolve_budget(
    budgets: BudgetsFile,
    benchmark: str,
    metric: str,
) -> PerformanceBudget | None:
    """Resolve the most specific budget: exact (benchmark, metric) before `*` wildcards."""
    candidates = [
        (0, b)
        for b in budgets.performance_budgets
        if b.benchmark == benchmark and b.metric == metric
    ]
    if not candidates:
        candidates = [
            (1, b)
            for b in budgets.performance_budgets
            if b.benchmark == benchmark and b.metric == "*"
        ]
    if not candidates:
        candidates = [
            (2, b) for b in budgets.performance_budgets if b.benchmark == "*" and b.metric == metric
        ]
    if not candidates:
        candidates = [
            (3, b) for b in budgets.performance_budgets if b.benchmark == "*" and b.metric == "*"
        ]
    if not candidates:
        return None
    return candidates[0][1]
