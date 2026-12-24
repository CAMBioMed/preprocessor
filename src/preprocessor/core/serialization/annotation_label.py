"""Flat annotation labels stored in project files."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AnnotationLabel(BaseModel, validate_assignment=True):
    """A project-local annotation label with optional CoralNet identifiers."""

    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(description="The caller-supplied project-local primary key.")
    name: str = Field(description="The human-readable name, preserved without normalization.")
    coralnet_short_code: str | None = Field(default=None, description="The CoralNet short code, or None if unknown.")
    coralnet_id: int | None = Field(default=None, description="The CoralNet identifier, or None if unknown.")
