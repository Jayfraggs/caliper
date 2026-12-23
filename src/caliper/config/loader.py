"""Configuration loader and YAML writer."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from caliper.config.migrations import _parse_version
from caliper.config.schema import CURRENT_CONFIG_VERSION, CaliperConfig


class ConfigError(Exception):
    """Raised when configuration cannot be loaded or fails validation (exit code 2)."""


def _format_validation_error(path: Path, exc: ValidationError) -> str:
    lines = [f"Invalid configuration in {path}:"]
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ())) or "<root>"
        msg = err.get("msg", "validation error")
        err_type = err.get("type", "")
        if err_type == "extra_forbidden":
            lines.append(f"  - {loc}: unknown configuration key (check spelling)")
        else:
            lines.append(f"  - {loc}: {msg}")
    return "\n".join(lines)


def load_config(path: Path) -> CaliperConfig:
    """Load and strictly validate `.caliper/config.yaml`."""
    if not path.is_file():
        raise ConfigError(f"Configuration file not found: {path}")
    try:
        raw_text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"Cannot read configuration file {path}: {exc}") from exc

    try:
        data: Any = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {path}: {exc}") from exc

    if data is None:
        raise ConfigError(f"Configuration file {path} is empty; expected a YAML mapping.")
    if not isinstance(data, dict):
        raise ConfigError(f"Configuration file {path} must be a YAML mapping.")

    version = data.get("schema_version")
    if not isinstance(version, str):
        raise ConfigError(
            f"Invalid configuration in {path}:\n"
            f"  - schema_version: must be a string (supported: {CURRENT_CONFIG_VERSION!r})"
        )
    try:
        parsed_ver = _parse_version(version)
        supported_ver = _parse_version(CURRENT_CONFIG_VERSION)
    except Exception as exc:
        raise ConfigError(f"Invalid schema_version in {path}: {exc}") from exc

    if parsed_ver > supported_ver:
        raise ConfigError(
            f"Configuration {path} uses schema_version {version!r}, "
            f"which is newer than supported {CURRENT_CONFIG_VERSION!r}."
        )

    try:
        return CaliperConfig.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(_format_validation_error(path, exc)) from exc


def render_config_yaml(config: CaliperConfig) -> str:
    """Serialize a CaliperConfig to deterministic UTF-8 YAML."""
    return yaml.safe_dump(
        config.model_dump(mode="json"),
        sort_keys=False,
        allow_unicode=True,
    )
