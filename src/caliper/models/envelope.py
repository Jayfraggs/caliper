"""Shared persisted record envelope (spec §4)."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_WIN_FORBIDDEN_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


class RecordEnvelope(BaseModel):
    """Common envelope fields required on every persisted Caliper record."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0", pattern=r"^\d+\.\d+$")
    id: str = Field(min_length=3)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    project_id: str = Field(min_length=3)
    source: str | None = None

    @field_validator("id", "project_id")
    @classmethod
    def _validate_safe_id(cls, value: str) -> str:
        stem = value.split(".", 1)[0].upper()
        if (
            not value
            or value in {".", ".."}
            or value.endswith((".", " "))
            or _WIN_FORBIDDEN_RE.search(value)
            or stem in _WIN_RESERVED
        ):
            raise ValueError(f"Identifier {value!r} is not filesystem-safe.")
        return value

    @field_validator("created_at")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("created_at must be timezone-aware UTC.")
        return value.astimezone(UTC)
