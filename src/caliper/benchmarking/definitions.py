"""Benchmark definition loader and sampling-plan resolution (L6)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import ValidationError

from caliper.benchmarking.models import BenchmarkDefinition, SamplingPlan, SamplingValue
from caliper.config import CaliperConfig

DEFAULT_WARMUP = 5
DEFAULT_ITERATIONS = 30
DEFAULT_MINIMUM_SAMPLES = 20


class DefinitionError(Exception):
    """Raised when a benchmark definition YAML file is missing or invalid."""


def load_definition(path: Path) -> BenchmarkDefinition:
    if not path.is_file():
        raise DefinitionError(f"Benchmark definition not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise DefinitionError(f"Cannot load benchmark definition {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise DefinitionError(f"{path}: expected a YAML mapping.")
    try:
        return BenchmarkDefinition.model_validate(raw)
    except ValidationError as exc:
        raise DefinitionError(f"Invalid benchmark definition in {path}: {exc}") from exc


def _resolve_one(
    cli_val: int | None,
    def_val: int | None,
    cfg_val: int | None,
    default_val: int,
) -> SamplingValue:
    if cli_val is not None:
        return SamplingValue(value=cli_val, source="cli")
    if def_val is not None:
        return SamplingValue(value=def_val, source="definition")
    if cfg_val is not None:
        return SamplingValue(value=cfg_val, source="config")
    return SamplingValue(value=default_val, source="default")


def resolve_sampling_plan(
    definition: BenchmarkDefinition,
    config: CaliperConfig | None = None,
    *,
    cli_warmup: int | None = None,
    cli_iterations: int | None = None,
    cli_minimum_samples: int | None = None,
    adapter_honor_mode: Literal["exact", "minimum", "unsupported"] = "exact",
    adapter_note: str | None = None,
) -> SamplingPlan:
    """Resolve warmup, iterations, and minimum_samples with full provenance."""
    cfg_w = config.benchmarking.warmup_iterations if config else None
    cfg_i = config.benchmarking.measurement_iterations if config else None
    cfg_m = config.benchmarking.minimum_samples if config else None

    return SamplingPlan(
        warmup_iterations=_resolve_one(
            cli_warmup, definition.warmup_iterations, cfg_w, DEFAULT_WARMUP
        ),
        measurement_iterations=_resolve_one(
            cli_iterations, definition.measurement_iterations, cfg_i, DEFAULT_ITERATIONS
        ),
        minimum_samples=_resolve_one(
            cli_minimum_samples, definition.minimum_samples, cfg_m, DEFAULT_MINIMUM_SAMPLES
        ),
        adapter_honor_mode=adapter_honor_mode,
        adapter_note=adapter_note,
    )
