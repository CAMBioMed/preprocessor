from uuid import UUID

import pytest
from pydantic import ValidationError

from preprocessor.core.serialization.annotation_label import AnnotationLabel

LABEL_ID = UUID("33333333-3333-3333-3333-333333333333")


@pytest.mark.parametrize(
    ("fields", "short_code", "coralnet_id"),
    [
        ({}, None, None),
        ({"coralnet_short_code": None, "coralnet_id": None}, None, None),
        ({"coralnet_short_code": " Ac "}, " Ac ", None),
        ({"coralnet_id": -1}, None, -1),
        ({"coralnet_short_code": "AC", "coralnet_id": "42"}, "AC", 42),
    ],
)
def test_should_preserve_typed_values_when_label_is_validated(
    fields: dict[str, object], short_code: str | None, coralnet_id: int | None
) -> None:
    """Should preserve typed values when a label is validated."""

    # Arrange
    payload = {"id": str(LABEL_ID), "name": "  Corail é  ", **fields}

    # Act
    label = AnnotationLabel.model_validate(payload)

    # Assert
    assert label.id == LABEL_ID
    assert label.name == "  Corail é  "
    assert label.coralnet_short_code == short_code
    assert label.coralnet_id == coralnet_id


@pytest.mark.parametrize("name", ["", " ", "Coral"])
def test_should_preserve_name_when_it_is_empty_or_untrimmed(name: str) -> None:
    """Should preserve a name when it is empty or untrimmed."""

    # Arrange / Act
    label = AnnotationLabel(id=LABEL_ID, name=name)

    # Assert
    assert label.name == name


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Coral"},
        {"id": str(LABEL_ID)},
        {"id": "invalid", "name": "Coral"},
        {"id": [], "name": "Coral"},
        {"id": str(LABEL_ID), "name": []},
        {"id": str(LABEL_ID), "name": "Coral", "coralnet_short_code": []},
        {"id": str(LABEL_ID), "name": "Coral", "coralnet_id": "invalid"},
        {"id": str(LABEL_ID), "name": "Coral", "unknown": True},
    ],
)
def test_should_reject_invalid_values_when_label_is_validated(payload: dict[str, object]) -> None:
    """Should reject invalid values when a label is validated."""

    # Arrange / Act / Assert
    with pytest.raises(ValidationError):
        AnnotationLabel.model_validate(payload)


def test_should_reject_invalid_assignment_when_scalar_is_changed() -> None:
    """Should reject invalid assignment when a scalar is changed."""

    # Arrange
    label = AnnotationLabel(id=LABEL_ID, name="Coral")

    field = "coralnet_id"

    # Act / Assert
    with pytest.raises(ValidationError):
        setattr(label, field, "invalid")
    assert label.coralnet_id is None
