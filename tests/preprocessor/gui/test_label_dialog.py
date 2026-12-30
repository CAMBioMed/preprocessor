"""Label editing through the dialog's real controls."""

from uuid import UUID

import pytest
from _pytest.monkeypatch import MonkeyPatch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
from pytestqt.qtbot import QtBot

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.core.serialization.project import Project
from preprocessor.gui.label_dialog import LabelDialog
from preprocessor.gui.model import QProjectModel


def _project() -> QProjectModel:
    """Return a clean project with nonadjacent conflicts and legacy padded values."""
    return QProjectModel(
        Project(
            id=UUID(int=100),
            name="Project",
            metadata={},
            photos=[],
            folders=[],
            labels=[
                AnnotationLabel(id=UUID(int=1), name="Original", coralnet_id=7, coralnet_short_code="Own"),
                AnnotationLabel(id=UUID(int=2), name="Middle", coralnet_short_code="   "),
                AnnotationLabel(id=UUID(int=3), name="Other", coralnet_id=0, coralnet_short_code="  Ac  "),
            ],
        )
    )


def _snapshot(project: QProjectModel) -> list[tuple[object, ...]]:
    """Capture membership, fields and dirty state without sharing mutable data."""
    return [(x, x.id, x.name, x.coralnet_id, x.coralnet_short_code, x.dirty) for x in project.labels]


def _show(qtbot: QtBot, dialog: LabelDialog) -> None:
    """Show a dialog so clicks and focus assertions exercise actual widgets."""
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)


@pytest.mark.parametrize("identifier", [None, 0, -42, 10**80])
def test_should_add_unique_labels_when_optional_values_are_supplied(qtbot: QtBot, identifier: int | None) -> None:
    """Should add unique labels when optional values are supplied."""
    # Arrange
    project = QProjectModel()
    for index in range(3):
        dialog = LabelDialog(project)
        _show(qtbot, dialog)
        assert dialog.windowTitle() == "Add label"
        assert not dialog.ui.lblError.isVisible()
        dialog.ui.txtName.setText("  Coral  ")
        dialog.ui.txtCoralnetId.setText(" " if identifier is None or index else f" {identifier} ")
        dialog.ui.txtCoralnetShortCode.setText("  Ac  " if index == 0 else "   ")
        existing_ids = {x.id for x in project.labels}
        # Act
        qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
        # Assert
        added = project.labels[index]
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert not dialog.isVisible()
        assert added.id not in existing_ids
        assert added.name == "  Coral  "
        assert added.coralnet_id == (identifier if index == 0 else None)
        assert added.coralnet_short_code == ("Ac" if index == 0 else None)
        assert project.dirty


def test_should_retry_uuid_when_generated_identifier_already_exists(qtbot: QtBot, monkeypatch: MonkeyPatch) -> None:
    """Should retry UUID when generated identifier already exists."""
    # Arrange
    project = _project()
    ids = iter([project.labels[0].id, UUID(int=99)])
    monkeypatch.setattr("preprocessor.gui.label_dialog.uuid.uuid4", lambda: next(ids))
    dialog = LabelDialog(project)
    _show(qtbot, dialog)
    dialog.ui.txtName.setText("Coral")
    # Act
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
    # Assert
    assert project.labels[-1].id == UUID(int=99)


def test_should_stay_clean_when_edit_with_absent_identifiers_is_applied(qtbot: QtBot) -> None:
    """Should stay clean when edit with absent identifiers is applied."""
    # Arrange
    project = QProjectModel(
        Project(
            id=UUID(int=100),
            name="Project",
            metadata={},
            photos=[],
            folders=[],
            labels=[AnnotationLabel(id=UUID(int=1), name="Coral")],
        )
    )
    target = project.labels[0]
    dialog = LabelDialog(project, target)
    _show(qtbot, dialog)
    assert dialog.ui.txtCoralnetId.text() == ""
    assert dialog.ui.txtCoralnetShortCode.text() == ""
    # Act
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
    # Assert
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert project.labels[0] is target
    assert target.coralnet_id is None
    assert target.coralnet_short_code is None
    assert not target.dirty
    assert not project.dirty


@pytest.mark.parametrize("changed", [False, True])
def test_should_keep_wrapper_and_uuid_when_edit_is_applied(qtbot: QtBot, changed: bool) -> None:
    """Should keep wrapper and UUID when edit is applied."""
    # Arrange
    project = _project()
    target = project.labels[2]
    target.coralnet_short_code = "Ac"
    target.mark_clean()
    project.mark_clean()
    dialog = LabelDialog(project, target)
    _show(qtbot, dialog)
    assert dialog.windowTitle() == "Edit label"
    assert dialog.ui.txtName.text() == "Other"
    assert dialog.ui.txtCoralnetId.text() == "0"
    assert dialog.ui.txtCoralnetShortCode.text() == "Ac"
    if changed:
        dialog.ui.txtName.setText("  Branch  ")
        dialog.ui.txtCoralnetId.setText("-2")
        dialog.ui.txtCoralnetShortCode.setText("  Br  ")
    # Act
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
    # Assert
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert project.labels[2] is target
    assert target.id == UUID(int=3)
    assert target.name == ("  Branch  " if changed else "Other")
    assert target.coralnet_id == (-2 if changed else 0)
    assert target.coralnet_short_code == ("Br" if changed else "Ac")
    assert project.dirty == changed
    assert target.dirty == changed


@pytest.mark.parametrize("edit", [False, True])
@pytest.mark.parametrize("existing_code", ["Ac", "  Ac  "])
@pytest.mark.parametrize("dirty", [False, True])
@pytest.mark.parametrize(
    ("identifier", "code", "message", "field"),
    [
        ("0", "Fresh", "CoralNet ID is already used by another label.", "txtCoralnetId"),
        ("0", "ac", "CoralNet ID is already used by another label.", "txtCoralnetId"),
        ("", "ac", "CoralNet short code is already used by another label.", "txtCoralnetShortCode"),
        ("", " Ac ", "CoralNet short code is already used by another label.", "txtCoralnetShortCode"),
        ("", " aC ", "CoralNet short code is already used by another label.", "txtCoralnetShortCode"),
        ("7", "Fresh", "CoralNet ID is already used by another label.", "txtCoralnetId"),
    ],
)
def test_should_preserve_all_state_when_identifiers_conflict(
    qtbot: QtBot, edit: bool, existing_code: str, dirty: bool, identifier: str, code: str, message: str, field: str
) -> None:
    """Should preserve all state when identifiers conflict."""
    # Arrange: conflict is last in the collection, not adjacent to the edit target
    project = _project()
    project.labels[2].coralnet_short_code = existing_code
    project.labels[2].mark_clean()
    project.mark_clean()
    if dirty:
        project.labels[1].name = "Already dirty"
    target = project.labels[1] if identifier == "7" else project.labels[0]
    dialog = LabelDialog(project, target if edit else None)
    _show(qtbot, dialog)
    dialog.ui.txtName.setText("Changed")
    dialog.ui.txtCoralnetId.setText(identifier)
    dialog.ui.txtCoralnetShortCode.setText(code)
    before = _snapshot(project)
    # Act
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
    # Assert
    assert dialog.isVisible()
    assert dialog.ui.lblError.text() == message
    assert dialog.ui.lblError.isVisible()
    assert dialog.focusWidget() is getattr(dialog.ui, field)
    assert _snapshot(project) == before
    assert project.dirty == dirty
    # Act: correct both inputs and retry the real Apply control
    dialog.ui.txtCoralnetId.clear()
    dialog.ui.txtCoralnetShortCode.setText(" Fixed ")
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
    # Assert
    assert dialog.result() == QDialog.DialogCode.Accepted
    result = target if edit else project.labels[-1]
    assert result.name == "Changed"
    assert result.coralnet_id is None
    assert result.coralnet_short_code == "Fixed"
    assert project.dirty


@pytest.mark.parametrize("edit", [False, True])
@pytest.mark.parametrize(
    ("name", "identifier", "message"),
    [
        ("Coral", "abc", "CoralNet ID must be an integer."),
        ("Coral", "1.5", "CoralNet ID must be an integer."),
    ],
)
def test_should_reject_without_mutation_when_identifier_input_is_invalid(
    qtbot: QtBot, edit: bool, name: str, identifier: str, message: str
) -> None:
    """Should reject without mutation when identifier input is invalid."""
    # Arrange
    project = _project()
    dialog = LabelDialog(project, project.labels[0] if edit else None)
    _show(qtbot, dialog)
    dialog.ui.txtName.setText(name)
    dialog.ui.txtCoralnetId.setText(identifier)
    before = _snapshot(project)
    # Act
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
    # Assert
    assert dialog.isVisible()
    assert dialog.ui.lblError.text() == message
    assert _snapshot(project) == before
    assert not project.dirty


@pytest.mark.parametrize("edit", [False, True])
@pytest.mark.parametrize("name", ["", " \t "])
def test_should_save_absent_name_when_name_field_is_blank(qtbot: QtBot, edit: bool, name: str) -> None:
    """Should save absent name when name field is blank."""
    # Arrange
    project = _project()
    target = project.labels[0] if edit else None
    dialog = LabelDialog(project, target)
    _show(qtbot, dialog)
    dialog.ui.txtName.setText(name)

    # Act
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)

    # Assert
    assert dialog.result() == QDialog.DialogCode.Accepted
    result = target if target is not None else project.labels[-1]
    assert result.name is None
    assert result.displayName() == ("Own" if edit else str(result.id))
    assert project.dirty

    # Act: reopen without promoting the fallback to a stored name.
    reopened = LabelDialog(project, result)
    _show(qtbot, reopened)

    # Assert
    assert reopened.ui.txtName.text() == ""


@pytest.mark.parametrize("code", ["", "   ", "  Ac  "])
def test_should_normalize_legacy_code_when_edit_is_applied(qtbot: QtBot, code: str) -> None:
    """Should normalize legacy code when edit is applied."""
    # Arrange
    project = _project()
    target = project.labels[2]
    dialog = LabelDialog(project, target)
    _show(qtbot, dialog)
    assert dialog.ui.txtCoralnetShortCode.text() == "  Ac  "
    dialog.ui.txtCoralnetShortCode.setText(code)
    dialog.ui.txtCoralnetId.clear()
    # Act
    qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
    # Assert
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert target.coralnet_short_code == (code.strip() or None)
    assert target.coralnet_id is None


@pytest.mark.parametrize("edit", [False, True])
@pytest.mark.parametrize("dirty", [False, True])
@pytest.mark.parametrize("dismiss", ["cancel", "escape", "close", "reject"])
def test_should_discard_typed_input_when_dialog_is_dismissed(
    qtbot: QtBot, edit: bool, dirty: bool, dismiss: str
) -> None:
    """Should discard typed input when dialog is dismissed."""
    # Arrange
    project = _project()
    if dirty:
        project.labels[0].name = "Already dirty"
    before = _snapshot(project)
    dialog = LabelDialog(project, project.labels[0] if edit else None)
    _show(qtbot, dialog)
    dialog.ui.txtName.setText("Changed")
    dialog.ui.txtCoralnetId.setText("99")
    dialog.ui.txtCoralnetShortCode.setText("New")
    # Act
    if dismiss == "cancel":
        qtbot.mouseClick(dialog.ui.btnCancel, Qt.MouseButton.LeftButton)
    elif dismiss == "escape":
        qtbot.keyClick(dialog, Qt.Key.Key_Escape)
    elif dismiss == "close":
        dialog.close()
    else:
        dialog.reject()
    # Assert
    assert not dialog.isVisible()
    assert dialog.result() == QDialog.DialogCode.Rejected
    assert _snapshot(project) == before
    assert project.dirty == dirty
