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


@pytest.mark.parametrize("name", [None, "", " ", "Coral"])
def test_should_preserve_name_when_it_is_absent_empty_or_untrimmed(name: str | None) -> None:
    """Should preserve a name when it is absent, empty or untrimmed."""

    # Arrange / Act
    label = AnnotationLabel(id=LABEL_ID, name=name)

    # Assert
    assert label.name == name


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Coral"},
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


@pytest.mark.parametrize(
    ("name", "code", "identifier", "expected"),
    [
        ("Coral", "AC", 42, "Coral"),
        ("", "AC", 42, ""),
        ("  Coral  ", "AC", 42, "  Coral  "),
        (None, "AC", 42, "AC"),
        (None, "", 42, ""),
        (None, None, 0, "0"),
        (None, None, -42, "-42"),
        (None, None, None, str(LABEL_ID)),
    ],
)
def test_should_choose_first_present_value_when_display_name_is_requested(
    name: str | None, code: str | None, identifier: int | None, expected: str
) -> None:
    """Should choose first present value when display name is requested."""
    # Arrange
    label = AnnotationLabel(id=LABEL_ID, name=name, coralnet_short_code=code, coralnet_id=identifier)

    # Act
    result = label.display_name()

    # Assert
    assert result == expected


def test_should_round_trip_unnamed_label_when_name_is_omitted() -> None:
    """Should round trip unnamed label when name is omitted."""
    # Arrange
    label = AnnotationLabel(id=LABEL_ID)

    # Act
    restored = AnnotationLabel.model_validate_json(label.model_dump_json(exclude_none=True))

    # Assert
    assert restored.name is None
    assert restored.display_name() == str(LABEL_ID)


def test_should_reject_invalid_assignment_when_scalar_is_changed() -> None:
    """Should reject invalid assignment when a scalar is changed."""

    # Arrange
    label = AnnotationLabel(id=LABEL_ID, name="Coral")

    field = "coralnet_id"

    # Act / Assert
    with pytest.raises(ValidationError):
        setattr(label, field, "invalid")
    assert label.coralnet_id is None
