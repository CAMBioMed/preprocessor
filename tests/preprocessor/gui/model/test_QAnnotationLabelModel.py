from typing import override
from uuid import UUID

import pytest
from pydantic import ValidationError
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.gui.model import QAnnotationLabelModel
from tests.preprocessor.gui.model.cls_QModelTestBase import QModelTestBase

LABEL_ID = UUID("33333333-3333-3333-3333-333333333333")
OTHER_ID = UUID("44444444-4444-4444-4444-444444444444")


@pytest.fixture(autouse=True)
def ensure_qapp(qapp: QApplication) -> QApplication:
    return qapp


class Test_QAnnotationLabelModel(QModelTestBase[QAnnotationLabelModel]):
    @override
    def create_model(self) -> QAnnotationLabelModel:
        """Return a clean model with a fixed identifier and name."""
        return QAnnotationLabelModel(AnnotationLabel(id=LABEL_ID, name="Coral"))

    @pytest.mark.parametrize("from_dict", [False, True])
    @pytest.mark.parametrize("populated", [False, True])
    def test_should_expose_clean_values_when_constructed(self, from_dict: bool, populated: bool) -> None:
        """Should expose clean values when constructed."""
        # Arrange
        short_code = "AC" if populated else None
        coralnet_id = 42 if populated else None
        data = AnnotationLabel(id=LABEL_ID, name="Coral", coralnet_short_code=short_code, coralnet_id=coralnet_id)
        payload = data.model_dump(mode="json", exclude_none=True) if from_dict else data

        # Act
        model = QAnnotationLabelModel(payload)

        # Assert
        assert model.id == LABEL_ID
        assert isinstance(model.id, UUID)
        assert model.name == "Coral"
        assert model.coralnet_short_code == short_code
        assert model.coralnet_id == coralnet_id
        assert not model.dirty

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
    def test_should_reject_invalid_fields_when_constructed(self, payload: dict[str, object]) -> None:
        """Should reject invalid fields when constructed."""
        # Arrange: invalid dictionary supplied by the parameter.
        # Act / Assert
        with pytest.raises(ValidationError):
            QAnnotationLabelModel(payload)

    def test_should_update_display_name_when_fallback_fields_change(self) -> None:
        """Should update display name when fallback fields change."""
        # Arrange
        model = QAnnotationLabelModel({"id": str(LABEL_ID)})

        # Act / Assert: each edit promotes the first present value.
        assert model.name is None
        assert model.displayName() == str(LABEL_ID)
        model.coralnet_id = 0
        assert model.displayName() == "0"
        model.coralnet_short_code = "AC"
        assert model.displayName() == "AC"
        model.name = "Coral"
        assert model.displayName() == "Coral"
        model.name = None
        assert model.displayName() == "AC"

    @pytest.mark.parametrize(
        ("field", "initial", "value"),
        [
            ("id", LABEL_ID, OTHER_ID),
            ("name", "Coral", "Algae"),
            ("coralnet_short_code", None, "AC"),
            ("coralnet_id", None, 42),
        ],
    )
    def test_should_update_properties_when_valid_values_are_set(
        self, field: str, initial: object, value: object, qtbot: QtBot
    ) -> None:
        """Should update properties when valid values are set."""
        # Arrange: fixed initial values supplied by the parameters.
        # Act
        self.assert_property_valid_value_and_signals(field, initial, value, qtbot)

        # Assert
        self.assert_has_a_property_for_each_data_field(QAnnotationLabelModel, AnnotationLabel)

    @pytest.mark.parametrize(
        ("field", "value", "expected"),
        [
            ("id", OTHER_ID, OTHER_ID),
            ("name", "Algae", "Algae"),
            ("name", None, None),
            ("name", "", ""),
            ("name", " ", " "),
            ("name", "  Corail é  ", "  Corail é  "),
            ("coralnet_short_code", "AC", "AC"),
            ("coralnet_short_code", "", ""),
            ("coralnet_short_code", " ", " "),
            ("coralnet_short_code", "  é  ", "  é  "),
            ("coralnet_short_code", None, None),
            ("coralnet_id", None, None),
            ("coralnet_id", -1, -1),
            ("coralnet_id", "42", 42),
        ],
    )
    def test_should_notify_validated_values_and_update_backing_entity_when_edited(
        self, field: str, value: object, expected: object
    ) -> None:
        """Should notify validated values and update backing entity when edited."""
        # Arrange
        data = AnnotationLabel(id=LABEL_ID, name="Coral", coralnet_short_code="OLD", coralnet_id=7)
        model = QAnnotationLabelModel(data)
        field_spy = QSignalSpy(getattr(model, f"on_{field}_changed"))
        changed_spy = QSignalSpy(model.on_changed)
        dirty_spy = QSignalSpy(model.on_dirty_changed)

        # Act
        setattr(model, field, value)

        # Assert
        assert getattr(model, field) == expected
        assert getattr(data, field) == expected
        assert field_spy.count() == 1
        assert field_spy.at(0) == [expected]
        assert type(field_spy.at(0)[0]) is type(expected)
        assert changed_spy.count() == 1
        assert dirty_spy.count() == 1
        assert dirty_spy.at(0) == [True]
        assert model.dirty
        if field != "id":
            assert model.id == data.id == LABEL_ID

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("id", LABEL_ID),
            ("name", "Coral"),
            ("coralnet_short_code", "AC"),
            pytest.param("coralnet_id", 42, id="integer-id"),
            pytest.param("coralnet_id", "42", id="coerced-id"),
        ],
    )
    def test_should_remain_clean_and_silent_when_validated_value_is_unchanged(self, field: str, value: object) -> None:
        """Should remain clean and silent when validated value is unchanged."""
        # Arrange
        model = QAnnotationLabelModel(
            AnnotationLabel(id=LABEL_ID, name="Coral", coralnet_short_code="AC", coralnet_id=42)
        )
        previous = getattr(model, field)
        field_spy = QSignalSpy(getattr(model, f"on_{field}_changed"))
        changed_spy = QSignalSpy(model.on_changed)
        dirty_spy = QSignalSpy(model.on_dirty_changed)

        # Act
        setattr(model, field, value)

        # Assert
        assert getattr(model, field) == previous
        assert type(getattr(model, field)) is type(previous)
        assert field_spy.count() == changed_spy.count() == dirty_spy.count() == 0
        assert not model.dirty

    def test_should_emit_dirty_transitions_when_edited_and_cleaned(self) -> None:
        """Should emit dirty transitions when edited and cleaned."""
        # Arrange
        model = self.create_model()
        field_spy = QSignalSpy(model.on_name_changed)
        changed_spy = QSignalSpy(model.on_changed)
        dirty_spy = QSignalSpy(model.on_dirty_changed)

        # Act: two edits before cleaning.
        model.name = "Algae"
        model.name = "Sand"

        # Assert
        assert field_spy.count() == changed_spy.count() == 2
        assert field_spy.at(0) == ["Algae"]
        assert field_spy.at(1) == ["Sand"]
        assert dirty_spy.count() == 1
        assert dirty_spy.at(0) == [True]

        # Act: clean, then edit again.
        model.mark_clean()

        # Assert
        assert not model.dirty
        assert dirty_spy.count() == 2
        assert dirty_spy.at(1) == [False]

        # Act
        model.name = "Coral"

        # Assert
        assert model.dirty
        assert field_spy.count() == changed_spy.count() == 3
        assert field_spy.at(2) == ["Coral"]
        assert dirty_spy.count() == 3
        assert dirty_spy.at(2) == [True]

    @pytest.mark.parametrize(
        ("field", "value"),
        [("id", "invalid"), ("name", []), ("coralnet_short_code", []), ("coralnet_id", "invalid")],
    )
    def test_should_preserve_clean_state_and_emit_nothing_when_assignment_is_invalid(
        self, field: str, value: object
    ) -> None:
        """Should preserve clean state and emit nothing when assignment is invalid."""
        # Arrange
        data = AnnotationLabel(id=LABEL_ID, name="Coral", coralnet_short_code="AC", coralnet_id=42)
        model = QAnnotationLabelModel(data)
        before = data.model_dump()
        field_spy = QSignalSpy(getattr(model, f"on_{field}_changed"))
        changed_spy = QSignalSpy(model.on_changed)
        dirty_spy = QSignalSpy(model.on_dirty_changed)

        # Act
        with pytest.raises(ValidationError):
            setattr(model, field, value)

        # Assert
        assert getattr(model, field) == before[field]
        assert data.model_dump() == before
        assert field_spy.count() == changed_spy.count() == dirty_spy.count() == 0
        assert not model.dirty
