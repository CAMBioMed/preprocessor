import json
import logging
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import cv2
import pytest
from _pytest.monkeypatch import MonkeyPatch
from PIL import Image
from PySide6.QtCore import QByteArray, QPoint, QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication, QDockWidget, QFileDialog, QMainWindow, QMessageBox
from pytestqt.qtbot import QtBot

import preprocessor.gui.main_window as main_window
import preprocessor.gui.model._q_project_model as qpm_mod
from preprocessor.core.serialization import CropParams, LensCorrectionParams, Photo, Point2D, RulerParams
from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.core.serialization.project import Project
from preprocessor.core.type_corners import Corners
from preprocessor.gui.label_dialog import LabelDialog
from preprocessor.gui.main_window import MainWindow
from preprocessor.gui.message_dialog import MessageDialog
from preprocessor.gui.model import QApplicationState, QPhotoModel, QProjectModel
from preprocessor.gui.model._q_annotation_label_model import QAnnotationLabelModel
from preprocessor.gui.utils import patch_getOpenFileName_dialog
from tests.preprocessor.gui.cls_FakeMsgBox import _FakeMsgBox
from tests.preprocessor.gui.test_coralnet_labelset_import import choose_conflict, label_values


def _labels_state(tmp_path: Path, names: tuple[str, ...] = ("Coral", "Algae")) -> QApplicationState:
    """Create isolated settings and a clean project with fixed label identifiers."""
    state = QApplicationState()
    state.settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    state.main_window_geometry = QByteArray()
    state.main_window_state = QByteArray()
    state.current_project = QProjectModel(
        Project(
            id=UUID(int=100),
            name="Project",
            metadata={},
            photos=[],
            folders=[],
            labels=[AnnotationLabel(id=UUID(int=i), name=name) for i, name in enumerate(names)],
        )
    )
    return state


def _label_texts(window: MainWindow) -> list[str]:
    """Return the visible label row texts."""
    tree = window.labels_dock.ui.treeLabels
    texts: list[str] = []
    for i in range(tree.topLevelItemCount()):
        item = tree.topLevelItem(i)
        assert item is not None
        texts.append(item.text(0))
    return texts


def _click_label_action(qtbot: QtBot, window: MainWindow, action_name: str) -> None:
    """Click an actual label toolbar button."""
    ui = window.labels_dock.ui
    button = ui.toolbar.widgetForAction(getattr(ui, action_name))
    assert button is not None
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def _use_label_dialog(
    qtbot: QtBot, window: MainWindow, action_name: str, interact: Callable[[LabelDialog], None]
) -> None:
    """Drive the real modal dialog, surfacing callback errors without blocking exec."""
    errors: list[Exception] = []
    visited: list[bool] = []

    def drive() -> None:
        dialog = QApplication.activeModalWidget()
        try:
            assert isinstance(dialog, LabelDialog)
            visited.append(True)
            interact(dialog)
        except Exception as exc:
            errors.append(exc)
        finally:
            if isinstance(dialog, LabelDialog) and dialog.isVisible():
                dialog.reject()

    timer = QTimer(window)
    timer.setSingleShot(True)
    timer.timeout.connect(drive)
    timer.start(0)
    try:
        _click_label_action(qtbot, window, action_name)
    finally:
        timer.stop()
    if errors:
        raise errors[0]
    assert visited == [True]


def _select_label(qtbot: QtBot, window: MainWindow, index: int) -> None:
    """Select a visible label by clicking its row."""
    tree = window.labels_dock.ui.treeLabels
    item = tree.topLevelItem(index)
    assert item is not None
    tree.scrollToItem(item)
    visible_rect = tree.visualItemRect(item).intersected(tree.viewport().rect())
    assert not visible_rect.isEmpty()
    qtbot.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=visible_rect.center())


def test_should_persist_remaining_labels_when_toolbar_flow_edits_and_removes(qtbot: QtBot, tmp_path: Path) -> None:
    """Should persist remaining labels when toolbar flow edits and removes."""
    # Arrange
    state = _labels_state(tmp_path)
    project = state.current_project
    original = list(project.labels)
    window = MainWindow(state)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    ui = window.labels_dock.ui

    def add(dialog: LabelDialog) -> None:
        assert dialog.windowTitle() == "Add label"
        dialog.ui.txtName.setText("Coral")
        dialog.ui.txtCoralnetId.setText("42")
        dialog.ui.txtCoralnetShortCode.setText("  Ac  ")
        qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
        assert not dialog.isVisible()

    # Act: add a duplicate display name with unique identifiers
    _use_label_dialog(qtbot, window, "addLabelAction", add)
    # Assert
    added = project.labels[2]
    added_id = added.id
    assert added_id not in {x.id for x in original}
    assert added.coralnet_id == 42
    assert added.coralnet_short_code == "Ac"
    assert _label_texts(window) == ["Coral", "Coral", "Algae"]
    assert project.dirty
    assert "*" in window.windowTitle()
    assert not ui.editLabelAction.isEnabled()
    assert not ui.removeLabelAction.isEnabled()
    project.mark_clean()

    def conflict(dialog: LabelDialog) -> None:
        dialog.ui.txtName.setText("Duplicate")
        dialog.ui.txtCoralnetShortCode.setText("aC")
        qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
        assert dialog.isVisible()
        assert dialog.ui.lblError.text() == "CoralNet short code is already used by another label."
        assert list(project.labels) == [*original, added]
        assert not project.dirty
        qtbot.mouseClick(dialog.ui.btnCancel, Qt.MouseButton.LeftButton)

    # Act / Assert: failed Add must not mutate the clean project
    _use_label_dialog(qtbot, window, "addLabelAction", conflict)
    assert not project.dirty
    assert _label_texts(window) == ["Coral", "Coral", "Algae"]

    def edit(dialog: LabelDialog) -> None:
        assert dialog.windowTitle() == "Edit label"
        assert dialog.ui.txtCoralnetId.text() == "42"
        dialog.ui.txtName.setText("Branch")
        dialog.ui.txtCoralnetId.clear()
        qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
        assert not dialog.isVisible()

    # Arrange: overflowing columns must not move the click outside the viewport.
    ui.treeLabels.setColumnWidth(0, ui.treeLabels.viewport().width() * 3)
    # Act: target the coded Coral, not its identically named predecessor
    _select_label(qtbot, window, 0)
    _use_label_dialog(qtbot, window, "editLabelAction", edit)
    # Assert
    assert project.labels[2] is added
    assert added.id == added_id
    assert added.coralnet_id is None
    assert added.coralnet_short_code == "Ac"
    assert original[0].name == "Coral"
    assert _label_texts(window) == ["Branch", "Coral", "Algae"]
    selected = ui.treeLabels.selectedItems()
    assert len(selected) == 1
    assert selected[0].data(0, Qt.ItemDataRole.UserRole) is added
    assert ui.editLabelAction.isEnabled()
    # Act: remove the retained selection; no second row is auto-selected
    _click_label_action(qtbot, window, "removeLabelAction")
    # Assert
    assert list(project.labels) == original
    assert _label_texts(window) == ["Coral", "Algae"]
    assert not ui.treeLabels.selectedItems()
    assert not ui.editLabelAction.isEnabled()
    assert not ui.removeLabelAction.isEnabled()
    project.mark_clean()
    with qtbot.assertNotEmitted(project.on_labels_changed):
        added.name = "Detached"
    assert not project.dirty

    def edit_remaining(dialog: LabelDialog) -> None:
        dialog.ui.txtName.setText("Remaining")
        dialog.ui.txtCoralnetShortCode.setText("  Ag  ")
        qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
        assert not dialog.isVisible()

    # Act: persist an actual dialog edit and the earlier removal
    _select_label(qtbot, window, 1)
    _use_label_dialog(qtbot, window, "editLabelAction", edit_remaining)
    path = tmp_path / "labels.pbproj"
    assert QProjectModel.save_project_to_path(parent=window, project_model=project, path=path)
    reopened = QProjectModel.open_project_from_path(
        parent=window, old_project=None, new_project_file=path, initial_dir=tmp_path
    )
    # Assert
    assert reopened is not None
    assert [(x.id, x.name, x.coralnet_id, x.coralnet_short_code) for x in reopened.labels] == [
        (original[0].id, "Coral", None, None),
        (original[1].id, "Remaining", None, "Ag"),
    ]
    assert all(x.id != added_id for x in reopened.labels)
    assert not reopened.dirty


@pytest.mark.parametrize("empty", [False, True])
def test_should_target_only_active_project_when_toolbar_is_used_after_switch(
    qtbot: QtBot, tmp_path: Path, empty: bool
) -> None:
    """Should target only active project when toolbar is used after switch."""
    # Arrange: different wrappers deliberately reuse UUIDs across projects
    state = _labels_state(tmp_path, ("Old",))
    project_a = state.current_project
    project_a.labels[0].coralnet_id = 42
    project_a.labels[0].coralnet_short_code = "Ac"
    project_a.labels[0].mark_clean()
    project_a.mark_clean()
    project_b = QProjectModel(
        Project(
            id=UUID(int=101),
            name="Project B",
            metadata={},
            photos=[],
            folders=[],
            labels=[] if empty else [AnnotationLabel(id=project_a.labels[0].id, name="New")],
        )
    )
    window = MainWindow(state)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    _select_label(qtbot, window, 0)
    # Act
    state.current_project = project_b
    # Assert: stale selection does not survive even with the same UUID
    ui = window.labels_dock.ui
    assert _label_texts(window) == ([] if empty else ["New"])
    assert not ui.treeLabels.selectedItems()
    assert ui.addLabelAction.isEnabled()
    assert not ui.editLabelAction.isEnabled()
    assert not ui.removeLabelAction.isEnabled()
    # Act / Assert: disabled buttons cannot edit or remove stale targets
    _click_label_action(qtbot, window, "editLabelAction")
    _click_label_action(qtbot, window, "removeLabelAction")
    assert [x.name for x in project_a.labels] == ["Old"]
    assert not project_a.dirty
    assert not project_b.dirty

    def add(dialog: LabelDialog) -> None:
        dialog.ui.txtName.setText("Active")
        # Identifiers in the inactive project do not conflict
        dialog.ui.txtCoralnetId.setText("42")
        dialog.ui.txtCoralnetShortCode.setText(" Ac ")
        qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
        assert not dialog.isVisible()

    # Act
    _use_label_dialog(qtbot, window, "addLabelAction", add)
    # Assert
    added = project_b.labels[-1]
    assert _label_texts(window) == (["Active"] if empty else ["Active", "New"])
    assert [x.name for x in project_b.labels] == (["Active"] if empty else ["New", "Active"])
    assert project_b.dirty
    assert not project_a.dirty

    def edit(dialog: LabelDialog) -> None:
        dialog.ui.txtName.setText("Active edit")
        qtbot.mouseClick(dialog.ui.btnApply, Qt.MouseButton.LeftButton)
        assert not dialog.isVisible()

    # Act: only the newly active project receives subsequent Edit and Remove
    _select_label(qtbot, window, 0)
    _use_label_dialog(qtbot, window, "editLabelAction", edit)
    # Assert
    assert added.name == "Active edit"
    assert project_b.labels[-1] is added
    assert _label_texts(window) == (["Active edit"] if empty else ["Active edit", "New"])
    assert [x.name for x in project_a.labels] == ["Old"]
    assert not project_a.dirty
    # Act
    _click_label_action(qtbot, window, "removeLabelAction")
    project_b.mark_clean()
    with qtbot.assertNotEmitted(project_b.on_labels_changed):
        added.name = "Detached"
    # Assert
    assert _label_texts(window) == ([] if empty else ["New"])
    assert not project_b.dirty
    assert not ui.treeLabels.selectedItems()
    assert not ui.editLabelAction.isEnabled()
    assert not ui.removeLabelAction.isEnabled()
    assert [x.name for x in project_a.labels] == ["Old"]
    assert not project_a.dirty


def test_should_show_labels_at_far_right_when_layout_is_fresh(qtbot: QtBot, tmp_path: Path) -> None:
    """Should show labels at far right when layout is fresh."""
    # Arrange
    window = MainWindow(_labels_state(tmp_path))
    qtbot.addWidget(window)
    window.resize(1400, 900)
    # Act
    window.show()
    qtbot.waitExposed(window)
    # Assert
    qtbot.waitUntil(window.labels_dock.isVisible)
    assert window.dockWidgetArea(window.labels_dock) == Qt.DockWidgetArea.RightDockWidgetArea
    assert window.labels_dock.mapTo(window, QPoint()).x() > window.editor_dock.mapTo(window, QPoint()).x()
    assert _label_texts(window) == ["Coral", "Algae"]
    assert window.labels_dock.objectName() == "LabelsDock"
    # Act / Assert: Window action shows rather than toggles
    window.labels_dock.close()
    assert not window.labels_dock.isVisible()
    window.ui.menuWindow_ShowLabelsPanel.trigger()
    assert window.labels_dock.isVisible()
    window.ui.menuWindow_ShowLabelsPanel.trigger()
    assert window.labels_dock.isVisible()
    assert _label_texts(window) == ["Coral", "Algae"]


def test_should_follow_only_active_labels_when_projects_and_labels_change(qtbot: QtBot, tmp_path: Path) -> None:
    """Should follow only active labels when projects and labels change."""
    # Arrange
    state = _labels_state(tmp_path, ("A",))
    project_a = state.current_project
    project_b = QProjectModel(
        Project(
            id=UUID(int=101),
            name="Project B",
            metadata={},
            photos=[],
            folders=[],
            labels=[AnnotationLabel(id=UUID(int=10), name="B")],
        ),
        project_file=tmp_path / "project.pbproj",
    )
    window = MainWindow(state)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    # Act / Assert: project switch disconnects the formerly active project
    state.current_project = project_b
    source = tmp_path / "photo.jpg"
    Image.new("RGB", (16, 16)).save(source)
    photo = QPhotoModel(Photo(id="photo", image_path=source, width=16, height=16, metadata={}))
    project_b.photos.append(photo)
    state.current_photo = photo
    assert _label_texts(window) == ["B"]
    project_a.labels[0].name = "Detached"
    assert _label_texts(window) == ["B"]
    # Act / Assert: active child and structural changes refresh the tree
    project_b.labels[0].name = "Renamed"
    assert _label_texts(window) == ["Renamed"]
    # Act / Assert: edits to every fallback field refresh the visible label.
    project_b.labels[0].name = None
    assert _label_texts(window) == [str(UUID(int=10))]
    project_b.labels[0].coralnet_id = 0
    assert _label_texts(window) == ["0"]
    project_b.labels[0].coralnet_short_code = "AC"
    assert _label_texts(window) == ["AC"]
    project_b.labels[0].name = "Renamed"
    assert _label_texts(window) == ["Renamed"]
    added = QAnnotationLabelModel(AnnotationLabel(id=UUID(int=11), name="Added"))
    project_b.labels.append(added)
    assert _label_texts(window) == ["Renamed", "Added"]
    project_b.labels.remove(added)
    assert _label_texts(window) == ["Renamed"]
    tree = window.labels_dock.ui.treeLabels
    item = tree.topLevelItem(0)
    assert item is not None
    tree.setCurrentItem(item)
    tree.itemDoubleClicked.emit(item, 0)
    assert state.current_photo is photo
    # Act / Assert: an empty project clears all old rows
    state.current_project = QProjectModel()
    assert _label_texts(window) == []
    project_b.labels[0].name = "Also detached"
    assert _label_texts(window) == []
    assert state.current_photo is photo


def test_should_restore_hidden_left_labels_when_layout_was_saved(qtbot: QtBot, tmp_path: Path) -> None:
    """Should restore hidden left labels when layout was saved."""
    # Arrange
    state = _labels_state(tmp_path)
    original = MainWindow(state)
    qtbot.addWidget(original)
    original.show()
    qtbot.waitExposed(original)
    original.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, original.labels_dock)
    original.labels_dock.hide()
    # Act
    original.write_settings()
    restored_state = _labels_state(tmp_path)
    restored_state.read_settings()
    restored = MainWindow(restored_state)
    qtbot.addWidget(restored)
    restored.show()
    qtbot.waitExposed(restored)
    # Assert
    assert not restored.labels_dock.isVisible()
    assert restored.dockWidgetArea(restored.labels_dock) == Qt.DockWidgetArea.LeftDockWidgetArea
    restored.ui.menuWindow_ShowLabelsPanel.trigger()
    assert restored.labels_dock.isVisible()
    assert restored.dockWidgetArea(restored.labels_dock) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert _label_texts(restored) == ["Coral", "Algae"]


def test_should_keep_labels_available_when_restoring_layout_without_labels(qtbot: QtBot, tmp_path: Path) -> None:
    """Should keep labels available when restoring layout without labels."""
    # Arrange
    state = _labels_state(tmp_path)
    legacy = QMainWindow()
    qtbot.addWidget(legacy)
    for name, area in (
        ("EditorDock", Qt.DockWidgetArea.RightDockWidgetArea),
        ("TreeDock", Qt.DockWidgetArea.LeftDockWidgetArea),
        ("ThumbnailDock", Qt.DockWidgetArea.BottomDockWidgetArea),
    ):
        dock = QDockWidget(legacy)
        dock.setObjectName(name)
        legacy.addDockWidget(area, dock)
    state.main_window_state = legacy.saveState()
    # Act
    window = MainWindow(state)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    # Assert
    assert window.labels_dock.isVisible()
    assert window.dockWidgetArea(window.labels_dock) == Qt.DockWidgetArea.RightDockWidgetArea
    assert _label_texts(window) == ["Coral", "Algae"]


def _click_import_menu(qtbot: QtBot, window: MainWindow, choice: str | None = None) -> None:
    """Open Extra and click its visible import action, optionally answering a conflict."""
    bar = window.menuBar()
    bar.setNativeMenuBar(False)
    menu = window.ui.menuExtra
    qtbot.mouseClick(bar, Qt.MouseButton.LeftButton, pos=bar.actionGeometry(menu.menuAction()).center())
    assert menu.isVisible()
    action = window.ui.menuExtra_ImportCoralNetLabelset
    assert action.text() == "Import CoralNet labelset"
    if choice is not None:
        choose_conflict(qtbot, choice, window)
    qtbot.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(action).center())


def test_should_persist_imported_labels_when_extra_menu_is_clicked(
    qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    """Should persist imported labels when Extra menu is clicked."""
    # Arrange
    state = _labels_state(tmp_path)
    project = state.current_project
    existing = project.labels[0]
    existing.coralnet_id = 7
    existing.coralnet_short_code = "Old"
    project.mark_clean()
    original_id = existing.id
    path = tmp_path / "labels.csv"
    path.write_text("Label ID,Short Code,Name\n7,New,Imported\n9,Nine,\n8,Eight,Eighth\n")
    project_path = tmp_path / "project.json"
    assert QProjectModel.save_project_to_path(None, project, project_path)
    calls: list[tuple[object, ...]] = []

    def choose_file(*args: object) -> tuple[str, str]:
        calls.append(args)
        return str(path), "CSV Files (*.csv)"

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose_file)
    window = MainWindow(state)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    # Act
    _click_import_menu(qtbot, window, "Overwrite")
    # Assert
    assert calls == [(window, "Import CoralNet labelset", str(tmp_path), "CSV Files (*.csv);;All Files (*)")]
    assert _label_texts(window) == ["Eighth", "Imported", "Nine", "Algae"]
    assert project.labels[0] is existing
    assert existing.id == original_id
    expected = [(7, "New", "Imported"), (None, None, "Algae"), (9, "Nine", None), (8, "Eight", "Eighth")]
    assert label_values(project) == expected
    assert project.dirty
    assert "*" in window.windowTitle()
    ids = [label.id for label in project.labels]
    # Act: save and reopen the observable result
    assert QProjectModel.save_project_to_path(window, project, project_path)
    reopened = QProjectModel.open_project_from_path(window, None, project_path, tmp_path)
    # Assert
    assert reopened is not None
    assert label_values(reopened) == expected
    assert [label.id for label in reopened.labels] == ids
    assert not reopened.dirty
    assert "*" not in window.windowTitle()


@pytest.mark.parametrize("dirty", [False, True])
@pytest.mark.parametrize("choice", ["Cancel", "close", "escape"])
def test_should_preserve_selection_when_menu_import_is_canceled(
    qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, dirty: bool, choice: str
) -> None:
    """Should preserve selection when menu import is canceled."""
    # Arrange
    state = _labels_state(tmp_path)
    project = state.current_project
    project.labels[0].coralnet_id = 7
    project.labels[0].coralnet_short_code = "Old"
    project.mark_clean()
    if dirty:
        project.labels[0].name = "Edited"
    original = list(project.labels)
    values = label_values(project)
    flags = [label.dirty for label in project.labels]
    ids = [label.id for label in project.labels]
    path = tmp_path / "labels.csv"
    path.write_text("Label ID,Short Code\n7,New\n9,Nine\n")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))
    window = MainWindow(state)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    _select_label(qtbot, window, 0)
    selected = window.labels_dock.ui.treeLabels.selectedItems()
    # Act
    _click_import_menu(qtbot, window, choice)
    # Assert
    assert list(project.labels) == original
    assert label_values(project) == values
    assert [label.id for label in project.labels] == ids
    assert [label.dirty for label in project.labels] == flags
    assert project.dirty == dirty
    assert window.labels_dock.ui.treeLabels.selectedItems() == selected


@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize("saved", [True, False])
def test_should_target_active_project_when_menu_import_opens_file_picker(
    qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, cancel: bool, saved: bool
) -> None:
    """Should target active project when menu import opens file picker."""
    # Arrange
    state = _labels_state(tmp_path)
    old = state.current_project
    window = MainWindow(state)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    active = QProjectModel()
    active_path = tmp_path / "active" / "project.json"
    if saved:
        active.project_file = active_path
    state.current_project = active
    state.projects_path = tmp_path
    path = tmp_path / "labels.csv"
    path.write_text("Label ID,Short Code\n7,New\n9,Nine\n")
    calls: list[tuple[object, ...]] = []

    def choose_file(*args: object) -> tuple[str, str]:
        calls.append(args)
        return ("" if cancel else str(path)), ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose_file)
    # Act
    _click_import_menu(qtbot, window)
    # Assert
    assert calls == [
        (
            window,
            "Import CoralNet labelset",
            str(active_path.parent if saved else tmp_path),
            "CSV Files (*.csv);;All Files (*)",
        )
    ]
    assert label_values(old) == [(None, None, "Coral"), (None, None, "Algae")]
    assert not old.dirty
    assert label_values(active) == ([] if cancel else [(7, "New", None), (9, "Nine", None)])
    assert active.dirty == (not cancel)
    assert _label_texts(window) == ([] if cancel else ["New", "Nine"])
    assert state.projects_path == tmp_path


@pytest.fixture(autouse=True)
def discard_unsaved_changes_on_main_window_close(monkeypatch: MonkeyPatch) -> None:
    """Make unsaved-project prompts nonblocking in MainWindow tests."""
    _FakeMsgBox.next_clicked_text = "Discard"
    monkeypatch.setattr(qpm_mod, "QMessageBox", _FakeMsgBox)


@pytest.fixture
def autodetection_window(
    qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch
) -> tuple[MainWindow, QPhotoModel, QProjectModel]:
    """Show a clean project with a quadrat, rejecting any autodetection dialog."""
    source = tmp_path / "photo.jpg"
    Image.new("RGB", (64, 64)).save(source)
    model = QApplicationState()
    project = QProjectModel.new_project(None, None, None)
    assert project is not None
    project.project_file = tmp_path / "project.pbproj"
    photo = QPhotoModel(Photo(id="photo", image_path=source, width=64, height=64, metadata={}))
    project.photos.append(photo)
    model.current_project = project
    corners: list[Point2D] = [(5, 5), (55, 5), (55, 55), (5, 55)]
    photo.quadrat_corners = corners
    model.current_photo = photo
    main_win = MainWindow(model)
    qtbot.addWidget(main_win)
    main_win.show()
    qtbot.waitExposed(main_win)
    photo.mark_clean()
    project.mark_clean()

    def reject_dialog(*args: object, **kwargs: object) -> None:
        pytest.fail("Autodetection must log failures without a dialog")

    for method in ("warning", "critical", "information"):
        monkeypatch.setattr(main_window.QMessageBox, method, reject_dialog)
    return main_win, photo, project


class TestMainWindow:
    """Tests for the MainWindow class in the preprocessor GUI."""

    def test_should_keep_current_project_when_failed_open_dialog_is_closed(
        self,
        qtbot: QtBot,
        tmp_path: Path,
        monkeypatch: MonkeyPatch,
        close_message_dialog: Callable[[], list[MessageDialog]],
    ) -> None:
        """Should keep current project when failed open dialog is closed."""
        # Arrange
        project_file = tmp_path / "invalid.pbproj"
        project_file.write_text("{}", encoding="utf-8")
        model = QApplicationState()
        project = QProjectModel()
        project.mark_clean()
        model.current_project = project
        initial_path = model.projects_path
        window = MainWindow(model)
        qtbot.addWidget(window)
        window.show()
        qtbot.waitExposed(window)
        patch_getOpenFileName_dialog(str(project_file), monkeypatch)

        # Act
        dialogs = close_message_dialog()
        window.ui.menuFile_OpenProject.trigger()

        # Assert
        assert len(dialogs) == 1
        assert not dialogs[0].isVisible()
        assert window.isVisible()
        assert model.current_project is project
        assert model.projects_path == initial_path
        assert not project.dirty

    def test_should_add_photos_when_paths_are_selected(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Test that photos are added and the photos_path is adjusted correctly."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Create a new project
        model = QApplicationState()
        project_model = QProjectModel.new_project(None, None, None)
        assert project_model is not None
        project_dir = tmp_path / "project_dir"
        project_dir.mkdir()
        project_file = project_dir / "test_project.pbproj"
        project_model.project_file = project_file
        model.current_project = project_model

        # Copy some photos in a temporary directory beneath the project directory
        photos_dir = project_dir / "photos"
        photos_dir.mkdir()
        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        example_photos_dir = (repo_root / "tests" / "preprocessor" / "photos").resolve()
        example_photos = [
            (example_photos_dir / "IMG_1054.JPG").resolve(),
            (example_photos_dir / "IMG_1069.JPG").resolve(),
        ]
        for example_photo in example_photos:
            (photos_dir / example_photo.name).write_bytes(example_photo.read_bytes())
        photos = [photos_dir / example_photo.name for example_photo in example_photos]

        # Open the main window
        main_win = MainWindow(model)
        qtbot.addWidget(main_win)
        main_win.show()
        qtbot.waitExposed(main_win)

        # Patch the open-files dialog used by the Add Photos action to return our two images
        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda parent, title, directory, filter: ([str(p) for p in photos], "Photos (*.jpg;*.jpeg)"),
        )

        # Trigger the Add Photos action on the thumbnail dock
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()
        qtbot.waitUntil(lambda: len(model.current_project.photos) >= 2, timeout=3000)
        assert len(model.current_project.photos) == 2

        # Assert: the photos are in the project and the photos_path has been adjusted
        assert model.current_project.photos_path == photos_dir
        assert model.current_project.photos[0].name == photos[0].name
        assert model.current_project.photos[1].name == photos[1].name

        # Act: edit metadata and parameters before saving.
        imported = model.current_project.photos[0]
        imported.set_metadata_value("site", " Reef ")
        imported.lens_correction = LensCorrectionParams(enabled=False)
        imported.crop = CropParams(enabled=False, quadrat=((0, 0), (10, 0), (10, 10), (0, 10)))
        imported.ruler = RulerParams(enabled=True, points=((0, 0), (10, 10)))
        expected_params = list(imported.params)
        expected_dimensions = (imported.width, imported.height)
        main_win.ui.menuFile_SaveProject.trigger()

        # Assert: the project file was created on disk and contains the image filenames
        assert project_file.exists(), f"Project file was not written: {project_file}"
        content = project_file.read_text(encoding="utf-8")
        assert photos[0].name in content
        assert photos[1].name in content
        payload = json.loads(content)
        saved_photo = payload["photos"][0]
        assert {"id", "image_path", "width", "height", "metadata", "params"} <= saved_photo.keys()
        assert Path(saved_photo["image_path"]) == Path("photos") / "IMG_1054.JPG"
        assert not {"image_id", "original_filename", "photos_path", "export_path"} & saved_photo.keys()
        assert not {"photos_path", "export_path"} & payload.keys()

        # Close the main window (simulate user quit)
        main_win.close()

        # Open the project file again and assert the photos are still there
        reopened_project_model = QProjectModel.open_project_from_path(None, None, project_file, None)
        assert reopened_project_model is not None
        assert reopened_project_model.photos_path == photos_dir
        assert len(reopened_project_model.photos) == 2
        assert reopened_project_model.photos[0].name == photos[0].name
        assert reopened_project_model.photos[1].name == photos[1].name
        reopened = reopened_project_model.photos[0]
        assert reopened.image_path == photos[0]
        assert (reopened.width, reopened.height) == expected_dimensions
        assert reopened.width > 0
        assert reopened.height > 0
        assert reopened.metadata_value("date") == "2016-05-29T16:45:03"
        assert reopened.metadata_value("site") == "Reef"
        assert reopened.params == expected_params

    def test_should_filter_thumbnails_when_directory_is_activated(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Double-clicking a directory filters thumbnails to that directory's photos."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create a project with a file and three photos at different depths
        model = QApplicationState()
        project_model = QProjectModel.new_project(None, None, None)
        assert project_model is not None
        project_dir = tmp_path / "project_dir"
        project_dir.mkdir()
        project_file = project_dir / "test_project.pbproj"
        project_model.project_file = project_file
        model.current_project = project_model

        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        example_photos_dir = (repo_root / "tests" / "preprocessor" / "photos").resolve()
        example_photo = (example_photos_dir / "IMG_1054.JPG").resolve()

        root_photo_path = project_dir / "ABC.jpg"
        root_photo_path.write_bytes(example_photo.read_bytes())
        nested_dir = project_dir / "x" / "y"
        nested_dir.mkdir(parents=True)
        nested_photo_path = nested_dir / "ABC.jpg"
        nested_photo_path.write_bytes(example_photo.read_bytes())
        sibling_dir = project_dir / "z"
        sibling_dir.mkdir()
        sibling_photo_path = sibling_dir / "ABC.jpg"
        sibling_photo_path.write_bytes(example_photo.read_bytes())

        photo_paths = [str(root_photo_path), str(nested_photo_path), str(sibling_photo_path)]
        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda parent, title, directory, filter: (photo_paths, "Photos (*.jpg;*.jpeg)"),
        )

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)
        main_win.show()
        qtbot.waitExposed(main_win)

        # Act: trigger Add Photos
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()
        qtbot.waitUntil(lambda: len(model.current_project.photos) >= 3, timeout=3000)

        # Assert: initial activation is the project root, thumbnails show only the root photo
        assert main_win.tree_dock.model.active_directory == project_dir.resolve()
        thumbnail_names = [
            main_win.thumbnail_dock.ui.thumbnailListWidget.item(i).text()
            for i in range(main_win.thumbnail_dock.ui.thumbnailListWidget.count())
        ]
        assert thumbnail_names == ["ABC.jpg"]

        # Snapshot the flat project list identities and order
        flat_photos = list(model.current_project.photos)
        assert len(flat_photos) == 3
        assert len({photo.id for photo in flat_photos}) == 3

        # Act: expand root and x, then double-click y to activate it
        tree_view = main_win.tree_dock.ui.treeView
        root_index = main_win.tree_dock.model.index(0, 0)
        x_index = main_win.tree_dock.model.index(0, 0, root_index)
        y_index = main_win.tree_dock.model.index(0, 0, x_index)
        tree_view.expand(root_index)
        tree_view.expand(x_index)
        tree_view.scrollTo(y_index)

        y_rect = tree_view.visualRect(y_index)
        assert not y_rect.isNull(), "y index should be visible after expanding ancestors"
        qtbot.mouseDClick(tree_view.viewport(), Qt.MouseButton.LeftButton, pos=y_rect.center())
        # If the mouse event did not trigger activation (headless QTreeView), emit the signal directly.
        if main_win.tree_dock.model.active_directory != nested_dir.resolve():
            tree_view.doubleClicked.emit(y_index)
        qtbot.wait(100)

        # Assert: thumbnails switch to only the nested photo
        assert main_win.tree_dock.model.active_directory == nested_dir.resolve()
        thumbnail_names = [
            main_win.thumbnail_dock.ui.thumbnailListWidget.item(i).text()
            for i in range(main_win.thumbnail_dock.ui.thumbnailListWidget.count())
        ]
        assert thumbnail_names == ["ABC.jpg"]
        assert len(thumbnail_names) == 1

        # Assert: the flat project list retains the same length, identities, order, and membership
        assert list(model.current_project.photos) == flat_photos

        main_win.close()

    def test_should_import_jpegs_in_path_order_when_directory_is_added(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Adding a directory recursively imports only JPEG files in deterministic order."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create a saved project and JPEG files at several depths
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        source_dir = project_dir / "photos"
        nested_dir = source_dir / "nested" / "deeper"
        nested_dir.mkdir(parents=True)
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project

        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        fixture_dir = repo_root / "tests" / "preprocessor" / "photos"
        expected_paths = [
            source_dir / "z.JPG",
            source_dir / "nested" / "a.jpeg",
            nested_dir / "m.jpg",
        ]
        fixture_paths = [fixture_dir / "IMG_1054.JPG", fixture_dir / "IMG_1069.JPG"]
        for index, path in enumerate(expected_paths):
            path.write_bytes(fixture_paths[index % len(fixture_paths)].read_bytes())
        (nested_dir / "ignored.png").write_bytes(fixture_paths[0].read_bytes())
        monkeypatch.setattr(
            QFileDialog,
            "getExistingDirectory",
            lambda parent, title, directory: str(source_dir),
        )

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: trigger recursive directory addition
        main_win.thumbnail_dock.ui.addDirectoryAction.trigger()
        qtbot.waitUntil(lambda: len(project.photos) == 3, timeout=3000)

        # Assert: only JPEGs were appended, sorted by resolved path
        assert [photo.image_path for photo in project.photos] == sorted(path.resolve() for path in expected_paths)
        assert project.photos_path == source_dir.resolve()

    def test_should_reject_all_paths_when_one_path_is_outside_project(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Selecting any file outside the project rejects the complete batch."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create one in-project path and one outside path
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        project_dir.mkdir()
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project
        inside_path = (project_dir / "inside.jpg").resolve()
        outside_path = (tmp_path / "outside.jpg").resolve()
        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda parent, title, directory, filter: ([str(inside_path), str(outside_path)], filter),
        )
        warnings: list[tuple[str, str]] = []
        monkeypatch.setattr(
            QMessageBox,
            "warning",
            lambda parent, title, text: warnings.append((title, text)),
        )

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: trigger file addition
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()

        # Assert: the exact containment warning is shown and nothing changes
        assert warnings == [
            (
                "Cannot Add Photos",
                (
                    "A selected or discovered path is outside the project directory:"
                    f"\n{outside_path}\n\nProject directory:\n{project_dir.resolve()}"
                ),
            )
        ]
        assert len(project.photos) == 0
        assert project.photos_path is None

    def test_should_reject_directory_when_it_is_outside_project(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Selecting an outside directory rejects it before recursive traversal."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create a saved project and an outside directory
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        outside_dir = tmp_path / "outside"
        project_dir.mkdir()
        outside_dir.mkdir()
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project
        monkeypatch.setattr(
            QFileDialog,
            "getExistingDirectory",
            lambda parent, title, directory: str(outside_dir),
        )
        warnings: list[tuple[str, str]] = []
        monkeypatch.setattr(
            QMessageBox,
            "warning",
            lambda parent, title, text: warnings.append((title, text)),
        )
        monkeypatch.setattr(Path, "walk", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("walk called")))

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: trigger directory addition
        main_win.thumbnail_dock.ui.addDirectoryAction.trigger()

        # Assert: traversal did not run and the exact warning is shown
        assert warnings == [
            (
                "Cannot Add Photos",
                (
                    "A selected or discovered path is outside the project directory:"
                    f"\n{outside_dir.resolve()}\n\nProject directory:\n{project_dir.resolve()}"
                ),
            )
        ]
        assert len(project.photos) == 0
        assert project.photos_path is None

    def test_should_skip_confirmation_when_exactly_ten_files_are_selected(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """A batch of exactly ten photos proceeds without confirmation."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create a saved project with ten valid JPEG paths
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        photos_dir = project_dir / "photos"
        photos_dir.mkdir(parents=True)
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project
        fixture = (
            Path(__file__).resolve().parent.parent.parent.parent / "tests" / "preprocessor" / "photos" / "IMG_1054.JPG"
        )
        paths = [photos_dir / f"{index:02}.jpg" for index in range(10)]
        for path in paths:
            path.write_bytes(fixture.read_bytes())
        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda parent, title, directory, filter: ([str(path) for path in paths], filter),
        )
        monkeypatch.setattr(
            QMessageBox,
            "question",
            lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("confirmation shown")),
        )

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: add exactly ten files
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()
        qtbot.waitUntil(lambda: len(project.photos) == 10, timeout=3000)

        # Assert: all files were added without asking for confirmation
        assert [photo.image_path for photo in project.photos] == [path.resolve() for path in paths]

    def test_should_leave_project_unchanged_when_eleven_files_are_declined(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Declining an eleven-photo batch leaves the project unchanged."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create eleven selected paths under two directories
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        first_dir = project_dir / "first"
        second_dir = project_dir / "second"
        first_dir.mkdir(parents=True)
        second_dir.mkdir()
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project
        paths = [first_dir / f"{index}.jpg" for index in range(6)]
        paths.extend(second_dir / f"{index}.jpg" for index in range(5))
        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda parent, title, directory, filter: ([str(path) for path in paths], filter),
        )
        questions: list[tuple[str, str, object, object]] = []

        def _decline(
            parent: object, title: str, text: str, buttons: object, default: object
        ) -> QMessageBox.StandardButton:
            questions.append((title, text, buttons, default))
            return QMessageBox.StandardButton.No

        monkeypatch.setattr(QMessageBox, "question", _decline)

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: decline the confirmation
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()

        # Assert: exact counts are shown and no state changes
        assert questions == [
            (
                "Confirm Add Photos",
                "Add 11 photos from 2 directories?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
        ]
        assert len(project.photos) == 0
        assert project.photos_path is None

    def test_should_add_all_selected_photos_when_eleven_files_are_confirmed(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Confirming an eleven-photo batch adds every selected photo."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create eleven valid files under two directories
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        first_dir = project_dir / "first"
        second_dir = project_dir / "second"
        first_dir.mkdir(parents=True)
        second_dir.mkdir()
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project
        fixture = (
            Path(__file__).resolve().parent.parent.parent.parent / "tests" / "preprocessor" / "photos" / "IMG_1054.JPG"
        )
        paths = [first_dir / f"{index}.jpg" for index in range(6)]
        paths.extend(second_dir / f"{index}.jpg" for index in range(5))
        for path in paths:
            path.write_bytes(fixture.read_bytes())
        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda parent, title, directory, filter: ([str(path) for path in paths], filter),
        )
        prompts: list[tuple[str, str]] = []

        def _accept(
            parent: object, title: str, text: str, buttons: object, default: object
        ) -> QMessageBox.StandardButton:
            prompts.append((title, text))
            return QMessageBox.StandardButton.Yes

        monkeypatch.setattr(QMessageBox, "question", _accept)

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: confirm the batch
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()
        qtbot.waitUntil(lambda: len(project.photos) == 11, timeout=3000)

        # Assert: the exact prompt was shown and every photo was added
        assert prompts == [("Confirm Add Photos", "Add 11 photos from 2 directories?")]
        assert [photo.image_path for photo in project.photos] == [path.resolve() for path in paths]
        assert project.photos_path == first_dir.resolve()

    def test_should_report_no_photos_added_when_directory_is_empty(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """An attempted empty directory import reports that no photos were added."""
        import preprocessor.gui.main_window as main_window_module
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create an empty in-project directory
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        empty_dir = project_dir / "empty"
        empty_dir.mkdir(parents=True)
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project
        monkeypatch.setattr(
            QFileDialog,
            "getExistingDirectory",
            lambda parent, title, directory: str(empty_dir),
        )
        messages: list[tuple[str, str]] = []
        monkeypatch.setattr(
            QMessageBox,
            "information",
            lambda parent, title, text: messages.append((title, text)),
        )
        monkeypatch.setattr(
            main_window_module,
            "ProgressDialog",
            lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("progress opened")),
        )

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: attempt the empty directory import
        main_win.thumbnail_dock.ui.addDirectoryAction.trigger()

        # Assert: no progress jobs run and the exact information is shown
        assert messages == [("No Photos Added", "No photos were added.")]
        assert len(project.photos) == 0
        assert project.photos_path is None

    def test_should_report_no_photos_added_when_all_photo_jobs_fail(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """A batch in which every photo job fails reports that no photos were added."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create an invalid JPEG file within a saved project
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project_dir = tmp_path / "project"
        project_dir.mkdir()
        invalid_path = project_dir / "invalid.jpg"
        invalid_path.write_bytes(b"not an image")
        project.project_file = project_dir / "project.pbproj"
        model.current_project = project
        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda parent, title, directory, filter: ([str(invalid_path)], filter),
        )
        messages: list[tuple[str, str]] = []
        monkeypatch.setattr(
            QMessageBox,
            "information",
            lambda parent, title, text: messages.append((title, text)),
        )

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)

        # Act: attempt to add the invalid image
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()

        # Assert: the failed batch reports zero additions and preserves state
        assert messages == [("No Photos Added", "No photos were added.")]
        assert len(project.photos) == 0
        assert project.photos_path is None

    def test_should_abort_add_photos_when_save_is_canceled(
        self, qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
    ) -> None:
        """Canceling the first save aborts both add flows before either picker opens."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange: create a project with no file
        model = QApplicationState()
        project_model = QProjectModel.new_project(None, None, None)
        assert project_model is not None
        model.current_project = project_model

        picker_calls = {"files": False, "directory": False}

        def _get_open_filenames(_parent: object, _title: str, _directory: str, _filter: str) -> tuple[list[str], str]:
            picker_calls["files"] = True
            return ([], "")

        def _get_existing_directory(_parent: object, _title: str, _directory: str) -> str:
            picker_calls["directory"] = True
            return ""

        monkeypatch.setattr(QFileDialog, "getOpenFileNames", _get_open_filenames)
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", _get_existing_directory)
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: ("", ""))

        main_win = MainWindow(model)
        qtbot.addWidget(main_win)
        main_win.show()
        qtbot.waitExposed(main_win)

        # Act: trigger both add actions; each canceled save must stop before source selection
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()
        main_win.thumbnail_dock.ui.addDirectoryAction.trigger()

        # Assert: neither photo picker was opened
        assert picker_calls == {"files": False, "directory": False}
        assert len(model.current_project.photos) == 0

        main_win.close()

    def test_should_keep_window_open_when_unsaved_project_close_is_canceled(
        self, qtbot: QtBot, monkeypatch: MonkeyPatch
    ) -> None:
        """Canceling the unsaved-project prompt keeps the main window open."""
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Arrange
        model = QApplicationState()
        project = QProjectModel.new_project(None, None, None)
        assert project is not None
        project.mark_dirty()
        model.current_project = project
        save_prompt_calls: list[tuple[object, QProjectModel | None, Path | None]] = []

        def _cancel_save_prompt(
            parent: object, current_project: QProjectModel | None, initial_dir: Path | None
        ) -> bool:
            save_prompt_calls.append((parent, current_project, initial_dir))
            return False

        monkeypatch.setattr(QProjectModel, "save_project_if_dirty", staticmethod(_cancel_save_prompt))
        main_win = MainWindow(model)
        qtbot.addWidget(main_win)
        main_win.show()
        qtbot.waitExposed(main_win)

        # Act
        main_win.close()

        # Assert
        assert main_win.isVisible()
        assert save_prompt_calls == [(main_win, project, model.projects_path)]


@pytest.mark.parametrize("error_type", [ValueError, cv2.error, RuntimeError])
def test_should_preserve_quadrat_when_autodetection_raises(
    autodetection_window: tuple[MainWindow, QPhotoModel, QProjectModel],
    monkeypatch: MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error_type: type[Exception],
) -> None:
    """Should preserve quadrat when autodetection raises."""
    # Arrange
    main_win, photo, project = autodetection_window
    before = (photo.crop.model_dump(), photo.dirty, project.dirty)

    def fail_detection(self: main_window.DetectQuadratAnalysisJob) -> Corners:
        raise error_type("detector failure")

    monkeypatch.setattr(main_window.DetectQuadratAnalysisJob, "__call__", fail_detection)

    # Act
    with caplog.at_level(logging.ERROR, logger=main_window.__name__):
        main_win._handle_detect_quadrat_action()

    # Assert
    assert (photo.crop.model_dump(), photo.dirty, project.dirty) == before
    assert main_win.isVisible()
    record = next(record for record in caplog.records if record.name == main_window.__name__)
    assert record.levelno == logging.ERROR
    assert "autodetection failed" in record.getMessage()
    assert str(photo.image_path) in record.getMessage()
    assert record.exc_info
    assert str(record.exc_info[1]) == "detector failure"


def test_should_preserve_quadrat_when_autodetection_image_loading_fails(
    autodetection_window: tuple[MainWindow, QPhotoModel, QProjectModel],
    monkeypatch: MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Should preserve quadrat when autodetection image loading fails."""
    # Arrange
    main_win, photo, project = autodetection_window
    before = (photo.crop.model_dump(), photo.dirty, project.dirty)

    def fail_loading(path: Path) -> main_window.ImageRGB:
        raise ValueError("image loading failure")

    monkeypatch.setattr(main_window.ImageRGB, "from_file", fail_loading)

    # Act
    with caplog.at_level(logging.ERROR, logger=main_window.__name__):
        main_win._handle_detect_quadrat_action()

    # Assert
    assert (photo.crop.model_dump(), photo.dirty, project.dirty) == before
    assert main_win.isVisible()
    record = next(record for record in caplog.records if record.name == main_window.__name__)
    assert record.levelno == logging.ERROR
    assert "autodetection failed" in record.getMessage()
    assert str(photo.image_path) in record.getMessage()
    assert record.exc_info
    assert str(record.exc_info[1]) == "image loading failure"


@pytest.mark.parametrize("annotated", [True, False])
@pytest.mark.parametrize(
    "result",
    [
        Corners(()),
        Corners(((5, 5), (55, 5), (55, 55))),
        Corners(((5, 5), (15, 15), (25, 25), (35, 35))),
    ],
)
def test_should_preserve_quadrat_when_autodetection_result_is_invalid(
    autodetection_window: tuple[MainWindow, QPhotoModel, QProjectModel],
    monkeypatch: MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    result: Corners,
    annotated: bool,
) -> None:
    """Should preserve quadrat when autodetection result is invalid."""
    # Arrange
    main_win, photo, project = autodetection_window
    if not annotated:
        photo.quadrat_corners = None
        photo.mark_clean()
        project.mark_clean()
    before = (photo.crop.model_dump(), photo.dirty, project.dirty)
    monkeypatch.setattr(main_window.DetectQuadratAnalysisJob, "__call__", lambda self: result)

    # Act
    with caplog.at_level(logging.WARNING, logger=main_window.__name__):
        main_win._handle_detect_quadrat_action()

    # Assert
    assert (photo.crop.model_dump(), photo.dirty, project.dirty) == before
    assert main_win.isVisible()
    record = next(record for record in caplog.records if record.name == main_window.__name__)
    assert record.levelno == logging.WARNING
    assert "no valid quadrat" in record.getMessage()
    assert str(photo.image_path) in record.getMessage()
    assert record.exc_info is None


def test_should_apply_quadrat_when_autodetection_succeeds_after_failure(
    autodetection_window: tuple[MainWindow, QPhotoModel, QProjectModel],
    monkeypatch: MonkeyPatch,
) -> None:
    """Should apply quadrat when autodetection succeeds after failure."""
    # Arrange
    main_win, photo, project = autodetection_window
    before = (photo.crop.model_dump(), photo.dirty, project.dirty)
    corners: list[Point2D] = [(10, 10), (50, 10), (50, 50), (10, 50)]
    calls = 0

    def detect(self: main_window.DetectQuadratAnalysisJob) -> Corners:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("first detection failed")
        return Corners(tuple(corners))

    monkeypatch.setattr(main_window.DetectQuadratAnalysisJob, "__call__", detect)

    # Act: fail through the menu entry point
    main_win.ui.menuEdit_DetectQuadrat.trigger()
    QApplication.processEvents()

    # Assert: failure leaves annotations and dirty state unchanged
    assert (photo.crop.model_dump(), photo.dirty, project.dirty) == before

    # Act: retry through the editor entry point
    main_win.editor_dock.on_autodetect_quadrat_clicked.emit()
    QApplication.processEvents()

    # Assert
    assert photo.quadrat_corners == corners
    assert main_win.isVisible()
    editor = main_win.central_widget
    assert editor._widget_points() == [editor._image_to_widget_point(x, y) for x, y in corners]
