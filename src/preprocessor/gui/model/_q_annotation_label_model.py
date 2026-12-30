"""Observable annotation labels for GUI callers."""

from typing import Any
from uuid import UUID

from PySide6.QtCore import Signal

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.gui.model._q_model import QModel


class QAnnotationLabelModel(QModel[AnnotationLabel]):
    """A label wrapper that validates edits and emits change notifications."""

    on_id_changed: Signal = Signal(object)
    """Emit the new :class:`~uuid.UUID` when the identifier changes."""
    on_name_changed: Signal = Signal(object)
    """Emit the new, untrimmed name, or ``None`` when cleared."""
    on_coralnet_short_code_changed: Signal = Signal(object)
    """Emit the new short code, or ``None`` when cleared."""
    on_coralnet_id_changed: Signal = Signal(object)
    """Emit the new integer CoralNet identifier, or ``None`` when cleared."""

    def __init__(self, data: AnnotationLabel | dict[str, Any]) -> None:
        """
        Wrap an existing label in place or validate a dictionary, initially clean.

        :param data: A label or fields containing a caller-supplied UUID.
        :raises pydantic.ValidationError: If dictionary fields are invalid or missing.
        """
        super().__init__(model_cls=AnnotationLabel, data=data)

    @property
    def id(self) -> UUID:
        """The caller-supplied label identifier; invalid edits raise ``ValidationError``."""
        return self._data.id

    @id.setter
    def id(self, value: UUID) -> None:
        self._set_field("id", value)

    @property
    def name(self) -> str | None:
        """The untrimmed name or ``None`` if unknown; invalid edits raise ``ValidationError``."""
        return self._data.name

    @name.setter
    def name(self, value: str | None) -> None:
        self._set_field("name", value)

    def displayName(self) -> str:
        """
        Return the name, short code, CoralNet ID, or label ID, in that order.

        Only ``None`` is absent; empty strings are preserved. IDs are returned as text.
        """
        return self._data.display_name()

    @property
    def coralnet_short_code(self) -> str | None:
        """
        The untrimmed, possibly empty short code, or ``None`` if unknown.

        Invalid edits raise :class:`pydantic.ValidationError`.
        """
        return self._data.coralnet_short_code

    @coralnet_short_code.setter
    def coralnet_short_code(self, value: str | None) -> None:
        self._set_field("coralnet_short_code", value)

    @property
    def coralnet_id(self) -> int | None:
        """
        The CoralNet identifier, possibly negative, or ``None`` if unknown.

        Edits use Pydantic coercion; invalid edits raise :class:`pydantic.ValidationError`.
        """
        return self._data.coralnet_id

    @coralnet_id.setter
    def coralnet_id(self, value: int | None) -> None:
        self._set_field("coralnet_id", value)
