from datetime import date, datetime
from pathlib import Path

import pytest
from pydantic import JsonValue, ValidationError
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from preprocessor.core.serialization import CropParams, LensCorrectionParams, Photo, Point2D, RulerParams
from preprocessor.gui.model import QPhotoModel


def _make_model() -> QPhotoModel:
    return QPhotoModel(Photo(id="image", image_path=Path("image.jpg"), width=640, height=480, metadata={}))


def test_should_expose_photo_fields_when_created(qapp: QApplication) -> None:
    """Should expose photo fields when created."""
    # Arrange / Act
    model = _make_model()

    # Assert
    assert model.id == "image"
    assert model.image_path == Path("image.jpg").resolve()
    assert model.width == 640
    assert model.height == 480
    assert model.metadata == {}
    assert model.quadrat is None
    assert model.params == []


def test_should_validate_fields_and_emit_changes_when_assigned(qtbot: QtBot) -> None:
    """Should validate fields and emit changes when assigned."""
    # Arrange
    model = _make_model()

    # Act
    with qtbot.waitSignal(model.on_width_changed, check_params_cb=lambda value: value == 800):
        model.width = 800

    # Assert
    assert model.width == 800
    assert model.dirty
    with pytest.raises(ValidationError, match="greater than 0"):
        model.width = 0
    assert model.width == 800


@pytest.mark.parametrize("kind", ["crop", "lens_correction", "ruler"])
def test_should_replace_last_matching_param_when_derived_property_changes(qtbot: QtBot, kind: str) -> None:
    """Should replace the last matching param when a derived property changes."""
    # Arrange
    model = _make_model()
    factory = {"crop": CropParams, "lens_correction": LensCorrectionParams, "ruler": RulerParams}[kind]
    first = factory(enabled=False)
    last = factory(enabled=True)
    separator = LensCorrectionParams() if kind != "lens_correction" else CropParams()
    model.params = [first, separator, last]
    original_params = model.params
    changed: list[object] = []
    getattr(model, f"on_{kind}_changed").connect(changed.append)
    model.mark_clean()
    replacement = factory(enabled=False)

    # Act
    setattr(model, kind, replacement)

    # Assert
    assert model.params == [first, separator, replacement]
    assert original_params == [first, separator, last]
    assert changed == [replacement]
    assert model.dirty


@pytest.mark.parametrize("kind", ["crop", "lens_correction", "ruler"])
def test_should_append_param_without_effective_signal_when_default_is_missing(qtbot: QtBot, kind: str) -> None:
    """Should append a param without an effective signal when the default is missing."""
    # Arrange
    model = _make_model()
    default = getattr(model, kind)
    changed: list[object] = []
    getattr(model, f"on_{kind}_changed").connect(changed.append)

    # Act
    setattr(model, kind, default)

    # Assert
    assert model.params == [default]
    assert getattr(model, kind) == default
    assert changed == []
    assert model.dirty


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  note  ", "note"),
        (date(2024, 6, 1), "2024-06-01"),
        (datetime(2024, 6, 1, 12), "2024-06-01T12:00:00"),
        (0, 0),
        (False, False),
    ],
)
def test_should_normalize_metadata_and_emit_changes_when_value_is_set(
    qtbot: QtBot, value: JsonValue | date | datetime, expected: JsonValue
) -> None:
    """Should normalize metadata and emit changes when a value is set."""
    # Arrange
    model = _make_model()
    original_metadata = model.metadata
    changed: list[object] = []
    overall: list[None] = []
    model.on_metadata_changed.connect(changed.append)
    model.on_changed.connect(lambda: overall.append(None))

    # Act
    model.set_metadata_value("comments", value)

    # Assert
    assert model.metadata_value("comments") == expected
    assert original_metadata == {}
    assert changed == [model.metadata]
    assert overall == [None]
    assert model.dirty


@pytest.mark.parametrize("value", [None, "", "   "])
def test_should_remove_metadata_key_when_value_is_empty(qtbot: QtBot, value: str | None) -> None:
    """Should remove a metadata key when its value is empty."""
    # Arrange
    model = _make_model()
    model.metadata = {"comments": "old", "site": "reef"}
    model.mark_clean()

    # Act
    model.set_metadata_value("comments", value)

    # Assert
    assert model.metadata == {"site": "reef"}
    assert model.dirty


@pytest.mark.parametrize("count", range(5))
def test_should_allow_intermediate_crop_corner_count_when_editing(qtbot: QtBot, count: int) -> None:
    """Should allow intermediate crop corner counts when editing."""
    # Arrange
    model = _make_model()
    all_corners: list[Point2D] = [(1, 2), (3, 4), (5, 6), (7, 8)]
    corners = all_corners[:count]

    # Act
    model.quadrat_corners = corners

    # Assert
    assert model.quadrat_corners == corners
    assert model.quadrat is None
