"""Flat annotation labels stored in project files."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AnnotationLabel(BaseModel, validate_assignment=True):
    """A project-local annotation label with optional CoralNet identifiers."""

    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(description="The caller-supplied project-local primary key.")
    name: str | None = Field(
        default=None, description="The human-readable name, preserved without normalization, or None if unknown."
    )
    coralnet_short_code: str | None = Field(default=None, description="The CoralNet short code, or None if unknown.")
    coralnet_id: int | None = Field(default=None, description="The CoralNet identifier, or None if unknown.")

    def display_name(self) -> str:
        """
        Return the name, short code, CoralNet ID, or label ID, in that order.

        Only ``None`` is absent; empty strings are preserved. IDs are returned as text.
        """
        if self.name is not None:
            return self.name
        if self.coralnet_short_code is not None:
            return self.coralnet_short_code
        if self.coralnet_id is not None:
            return str(self.coralnet_id)
        return str(self.id)
