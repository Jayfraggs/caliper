"""Shared persisted record envelope (spec §4)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from caliper.utils import is_windows_safe_name, utc_now


class RecordEnvelope(BaseModel):
    """Common envelope fields required on every persisted Caliper record."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0", pattern=r"^\d+\.\d+$")
    id: str = Field(min_length=3)
    created_at: datetime = Field(default_factory=utc_now)
    project_id: str = Field(min_length=3)
    source: str | None = None

    @field_validator("id", "project_id")
    @classmethod
    def _validate_safe_id(cls, value: str) -> str:
        if not is_windows_safe_name(value):
            raise ValueError(f"Identifier {value!r} is not filesystem-safe.")
        return value

    @field_validator("created_at")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("created_at must be timezone-aware UTC.")
        return value.astimezone(UTC)
