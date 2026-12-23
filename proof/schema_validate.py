"""Minimal stdlib JSON Schema validator for proof harness artifacts (no extra runtime deps)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


class SchemaValidationError(ValueError):
    """Raised when a proof artifact violates its JSON Schema."""


def load_schema(schema_path: Path) -> dict[str, Any]:
    data = json.loads(schema_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SchemaValidationError(f"Schema at {schema_path} must be a JSON object.")
    return data


def _matches_type(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    return False


def validate_instance(instance: Any, schema: dict[str, Any], path: str = "$") -> None:
    """Validate `instance` against the JSON Schema subset used under `proof/schema/`."""
    if "const" in schema and instance != schema["const"]:
        raise SchemaValidationError(f"{path}: expected const {schema['const']!r}, got {instance!r}")

    if "enum" in schema and instance not in schema["enum"]:
        raise SchemaValidationError(f"{path}: {instance!r} not in enum {schema['enum']!r}")

    if "type" in schema:
        types = schema["type"]
        allowed = [types] if isinstance(types, str) else list(types)
        if not any(_matches_type(instance, t) for t in allowed):
            raise SchemaValidationError(
                f"{path}: expected type {allowed!r}, got {type(instance).__name__} ({instance!r})"
            )

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            raise SchemaValidationError(
                f"{path}: string length {len(instance)} < minLength {schema['minLength']}"
            )
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            raise SchemaValidationError(
                f"{path}: string {instance!r} does not match pattern {schema['pattern']!r}"
            )

    if (
        isinstance(instance, (int, float))
        and not isinstance(instance, bool)
        and "minimum" in schema
        and instance < schema["minimum"]
    ):
        raise SchemaValidationError(f"{path}: value {instance} < minimum {schema['minimum']}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            raise SchemaValidationError(
                f"{path}: array length {len(instance)} < minItems {schema['minItems']}"
            )
        if "items" in schema and isinstance(schema["items"], dict):
            item_schema = schema["items"]
            for idx, item in enumerate(instance):
                validate_instance(item, item_schema, f"{path}[{idx}]")

    if isinstance(instance, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in instance:
                raise SchemaValidationError(f"{path}: missing required key {key!r}")
        props = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in props:
                validate_instance(value, props[key], f"{path}.{key}")
            elif additional is False:
                raise SchemaValidationError(f"{path}: unexpected additional key {key!r}")
            elif isinstance(additional, dict):
                validate_instance(value, additional, f"{path}.{key}")

    if "allOf" in schema:
        for sub in schema["allOf"]:
            validate_instance(instance, sub, path)

    if "if" in schema:
        try:
            validate_instance(instance, schema["if"], path)
            matched = True
        except SchemaValidationError:
            matched = False
        if matched and "then" in schema:
            validate_instance(instance, schema["then"], path)
