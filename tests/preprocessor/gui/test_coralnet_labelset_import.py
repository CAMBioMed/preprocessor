"""Exercise real conflict dialogs and atomic observable imports."""

from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import pytest
from _pytest.monkeypatch import MonkeyPatch
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget
from pytestqt.qtbot import QtBot

import preprocessor.gui.coralnet_labelset_import as importer
from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.gui.message_dialog import MessageDialog
from preprocessor.gui.model import QAnnotationLabelModel, QProjectModel
from tests.preprocessor.core.serialization.test_coralnet_labelset_csv_reader import EXTENDED, INVALID, MINIMAL


def make_project(values: list[tuple[int | None, str | None, str | None]]) -> QProjectModel:
    """Create a clean project with deterministic UUIDs."""
    project = QProjectModel()
    project.labels[:] = [
        QAnnotationLabelModel(AnnotationLabel(id=UUID(int=i + 1), coralnet_id=cid, coralnet_short_code=code, name=name))
        for i, (cid, code, name) in enumerate(values)
    ]
    project.mark_clean()
    return project


def label_values(project: QProjectModel) -> list[tuple[int | None, str | None, str | None]]:
    """Return observable fields in project order."""
    return [(label.coralnet_id, label.coralnet_short_code, label.name) for label in project.labels]


def choose_conflict(qtbot: QtBot, choice: str, parent: QWidget | None = None) -> list[str]:
    """Schedule an actual conflict button click, close, or Escape."""
    messages: list[str] = []

    def drive() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, QMessageBox)
        try:
            assert dialog.parentWidget() is parent
            assert dialog.textFormat() == Qt.TextFormat.PlainText
            assert dialog.defaultButton().text() == "Keep Existing"
            assert dialog.escapeButton().text() == "Cancel"
            messages.append(dialog.text())
            if choice == "close":
                dialog.close()
            elif choice == "escape":
                qtbot.keyClick(dialog, Qt.Key.Key_Escape)
            else:
                button = next(button for button in dialog.buttons() if button.text() == choice)
                qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
        finally:
            if dialog.isVisible():
                dialog.close()

    QTimer.singleShot(0, drive)
    return messages


@pytest.mark.parametrize("choice", ["Cancel", "close", "escape", "Keep Existing", "Overwrite"])
@pytest.mark.parametrize("dirty", [False, True])
def test_should_merge_atomically_when_batch_choice_is_made(
    qtbot: QtBot, tmp_path: Path, choice: str, dirty: bool
) -> None:
    """Should merge atomically when batch choice is made."""
    # Arrange
    project = make_project([(7, "Old", "Existing"), (8, None, None)])
    originals = list(project.labels)
    ids = [label.id for label in originals]
    if dirty:
        project.mark_dirty()
    path = tmp_path / "labels.csv"
    path.write_text("Label ID,Short Code,Name\n7,New,Imported\n8,Eight,Eight Name\n9,Nine,\n")
    parent = QWidget()
    qtbot.addWidget(parent)
    messages = choose_conflict(qtbot, choice, parent)
    # Act
    result = importer.import_coralnet_labelset(project, path, parent)
    # Assert
    assert messages == ["Imported information differs for 2 existing label(s). Choose how to import this labelset."]
    assert list(project.labels)[:2] == originals
    assert [label.id for label in originals] == ids
    if choice in ("Cancel", "close", "escape"):
        assert not result
        assert label_values(project) == [(7, "Old", "Existing"), (8, None, None)]
        assert list(project.labels) == originals
        assert project.dirty == dirty
    else:
        assert result
        first = (7, "New", "Imported") if choice == "Overwrite" else (7, "Old", "Existing")
        assert label_values(project) == [first, (8, "Eight", "Eight Name"), (9, "Nine", None)]
        assert project.dirty


@pytest.mark.parametrize("text", [MINIMAL, EXTENDED])
def test_should_add_all_rows_when_layout_is_supported(qtbot: QtBot, tmp_path: Path, text: str) -> None:
    """Should add all rows when layout is supported."""
    # Arrange
    project = make_project([])
    path = tmp_path / "labels.csv"
    path.write_text(text)
    # Act
    assert importer.import_coralnet_labelset(project, path)
    # Assert
    if text == MINIMAL:
        assert label_values(project) == [
            (2798, "Aca", None),
            (8116, "Ace_ace", None),
            (11677, "Acr", None),
            (11599, "AF", None),
            (1799, "AF_Hyd", None),
            (11600, "AF_Maa", None),
            (1252, "AF_Mac", None),
            (2143, "Ana_ste", None),
            (218, "Asp", None),
            (2486, "Asp_arm", None),
            (1869, "Asp_tax", None),
            (11603, "BB", None),
            (11604, "BBB", None),
        ]
    else:
        assert label_values(project) == [
            (147, "ES", "Encrusting sponge"),
            (11586, "ESO", "Encrusting sponge orange"),
            (11587, "ESO_Sco", "Scopalina lophiropoda"),
        ]
    assert all(
        set(label._data.model_dump()) == {"id", "name", "coralnet_id", "coralnet_short_code"}
        for label in project.labels
    )


@pytest.mark.parametrize("suffix", ["", ",Name", ",CoralNet Name"])
def test_should_preserve_name_when_overwrite_has_no_name(qtbot: QtBot, tmp_path: Path, suffix: str) -> None:
    """Should preserve name when overwrite has no name."""
    # Arrange
    project = make_project([(7, "Old", "Existing")])
    path = tmp_path / "labels.csv"
    blank = ",  " if suffix else ""
    path.write_text(f"Label ID,Short Code{suffix}\n7,New{blank}\n9,Nine{blank}\n")
    choose_conflict(qtbot, "Overwrite")
    # Act
    result = importer.import_coralnet_labelset(project, path)
    # Assert
    assert result
    assert label_values(project) == [(7, "New", "Existing"), (9, "Nine", None)]


def test_should_keep_literal_empty_fields_when_keeping_existing(qtbot: QtBot, tmp_path: Path) -> None:
    """Should keep literal empty fields when keeping existing."""
    # Arrange
    project = make_project([(7, "", "")])
    path = tmp_path / "labels.csv"
    path.write_text("Label ID,Short Code,Name\n7,New,Imported\n")
    messages = choose_conflict(qtbot, "Keep Existing")
    # Act
    assert importer.import_coralnet_labelset(project, path)
    # Assert
    assert len(messages) == 1
    assert label_values(project) == [(7, "", "")]
    assert not project.dirty


@pytest.mark.parametrize("text", ["Label ID,Short Code\n7,Old\n", "Label ID,Short Code\n"])
def test_should_remain_clean_when_import_is_noop(
    qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, text: str
) -> None:
    """Should remain clean when import is noop."""
    # Arrange
    project = make_project([(7, "Old", "Existing")])
    original = project.labels[0]
    path = tmp_path / "labels.csv"
    path.write_text(text)
    notifications: list[bool] = []
    project.on_labels_changed.connect(lambda: notifications.append(True))

    def unexpected() -> UUID:
        pytest.fail("No-op must not allocate UUIDs")

    monkeypatch.setattr(importer, "uuid4", unexpected)
    # Act
    assert importer.import_coralnet_labelset(project, path)
    # Assert
    assert project.labels[0] is original
    assert not notifications
    assert not project.dirty


@pytest.mark.parametrize(("text", "detail"), INVALID)
def test_should_report_without_mutation_when_csv_is_invalid(
    qtbot: QtBot, tmp_path: Path, close_message_dialog: Callable[[], list[MessageDialog]], text: str, detail: str
) -> None:
    """Should report without mutation when CSV is invalid."""
    # Arrange
    project = make_project([(99, "Existing", "Existing")])
    original = project.labels[0]
    path = tmp_path / "labels.csv"
    path.write_text(text)
    dialogs = close_message_dialog()
    # Act
    result = importer.import_coralnet_labelset(project, path)
    # Assert
    assert not result
    assert list(project.labels) == [original]
    assert label_values(project) == [(99, "Existing", "Existing")]
    assert not project.dirty
    assert len(dialogs) == 1
    assert detail in dialogs[0].ui.txtDetails.toPlainText()
    assert dialogs[0].windowTitle() == "Import CoralNet labelset Failed"
    assert str(path) in dialogs[0].ui.lblMessage.text()


@pytest.mark.parametrize("failure", ["encoding", "missing", "permission"])
def test_should_report_without_mutation_when_file_cannot_be_read(
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    close_message_dialog: Callable[[], list[MessageDialog]],
    failure: str,
) -> None:
    """Should report without mutation when file cannot be read."""
    # Arrange
    project = make_project([(99, "Existing", None)])
    original = project.labels[0]
    path = tmp_path / "labels.csv"
    if failure == "encoding":
        path.write_bytes(b"Label ID,Short Code\n7,A\n8,\xff\n")
    elif failure == "permission":

        def denied(*args: object, **kwargs: object) -> None:
            raise PermissionError(path)

        monkeypatch.setattr(Path, "open", denied)
    dialogs = close_message_dialog()
    # Act
    assert not importer.import_coralnet_labelset(project, path)
    # Assert
    assert list(project.labels) == [original]
    assert label_values(project) == [(99, "Existing", None)]
    assert not project.dirty
    assert dialogs[0].ui.txtDetails.toPlainText()


@pytest.mark.parametrize(
    ("existing", "text", "choice", "success", "expected"),
    [
        ([], "7,A\n8, a \n", None, False, []),
        ([(None, " A ", None)], "7,a\n", None, False, [(None, " A ", None)]),
        ([(99, " A ", None)], "7,a\n", None, False, [(99, " A ", None)]),
        ([(7, "Old", None)], "7,New\n8,old\n", "Keep Existing", False, [(7, "Old", None)]),
        ([(7, "Old", None)], "7,New\n8,old\n", "Overwrite", True, [(7, "New", None), (8, "old", None)]),
        ([(7, "A", None), (8, "B", None)], "7,B\n8,A\n", "Overwrite", True, [(7, "B", None), (8, "A", None)]),
        ([(7, "A", None), (8, "B", None)], "7,C\n8,C\n", "Keep Existing", True, [(7, "A", None), (8, "B", None)]),
        ([(7, "A", None), (8, "B", None)], "7,C\n8,C\n", "Overwrite", False, [(7, "A", None), (8, "B", None)]),
        ([(7, "A", None), (7, "B", None)], "7,A\n", None, False, [(7, "A", None), (7, "B", None)]),
    ],
)
def test_should_validate_final_state_when_codes_or_ids_collide(
    qtbot: QtBot,
    tmp_path: Path,
    close_message_dialog: Callable[[], list[MessageDialog]],
    existing: list[tuple[int | None, str | None, str | None]],
    text: str,
    choice: str | None,
    success: bool,
    expected: list[tuple[int | None, str | None, str | None]],
) -> None:
    """Should validate final state when codes or IDs collide."""
    # Arrange
    project = make_project(existing)
    original = list(project.labels)
    path = tmp_path / "labels.csv"
    path.write_text("Label ID,Short Code\n" + text)
    dialogs: list[MessageDialog] = []
    if choice:
        choose_conflict(qtbot, choice)
        if not success:
            # Schedule diagnostics after the conflict's nested event loop exits.
            QTimer.singleShot(0, close_message_dialog)
    else:
        dialogs = close_message_dialog()
    # Act
    result = importer.import_coralnet_labelset(project, path)
    # Assert
    assert result == success
    assert label_values(project) == expected
    assert list(project.labels)[: len(original)] == original
    if not success:
        assert not project.dirty
        if dialogs:
            assert any(word in dialogs[0].ui.txtDetails.toPlainText() for word in ("short code", "Ambiguous"))


def test_should_retry_uuid_when_generated_identifier_collides(
    qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    """Should retry UUID when generated identifier collides."""
    # Arrange
    project = make_project([(7, "Old", None)])
    original = project.labels[0]
    fresh = UUID(int=44)
    values = iter([original.id, fresh])
    monkeypatch.setattr(importer, "uuid4", lambda: next(values))
    path = tmp_path / "labels.csv"
    path.write_text("Label ID,Short Code\n8,New\n")
    # Act
    assert importer.import_coralnet_labelset(project, path)
    # Assert
    assert project.labels[0] is original
    assert original.id == UUID(int=1)
    assert project.labels[1].id == fresh
