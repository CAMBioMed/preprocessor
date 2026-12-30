import logging
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import pytest
from _pytest.logging import LogCaptureFixture
from _pytest.monkeypatch import MonkeyPatch
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.core.serialization.photo import Photo
from preprocessor.core.serialization.project import Project
from preprocessor.gui.message_dialog import MessageDialog
from preprocessor.gui.model import QListModel, QPhotoModel, QProjectModel
from preprocessor.gui.model._q_annotation_label_model import QAnnotationLabelModel


@pytest.fixture(autouse=True)
def ensure_qapp(qapp: QApplication) -> QApplication:
    """Ensure a QApplication exists for tests that rely on it."""
    return qapp


def test_should_preserve_clean_ordered_labels_when_project_is_constructed() -> None:
    """Should preserve clean ordered labels when project is constructed."""
    # Arrange
    labels = [AnnotationLabel(id=UUID(int=i), name=str(i)) for i in (2, 1)]
    # Act
    project = QProjectModel(Project(id=UUID(int=0), name="Project", metadata={}, photos=[], folders=[], labels=labels))
    # Assert
    assert [label.id for label in project.labels] == [label.id for label in labels]
    assert project.labels.parent() is project
    assert not project.dirty
    assert all(not label.dirty for label in project.labels)


def test_should_sync_and_disconnect_labels_when_collection_and_children_change(qtbot: QtBot) -> None:
    """Should sync and disconnect labels when collection and children change."""
    # Arrange
    project = QProjectModel()
    first = QAnnotationLabelModel(AnnotationLabel(id=UUID(int=1), name="Coral"))
    second = QAnnotationLabelModel(AnnotationLabel(id=UUID(int=2), name="Algae"))
    third = QAnnotationLabelModel(AnnotationLabel(id=UUID(int=3), name="Branch"))
    # Act / Assert: append and replace synchronize the saved sequence
    with qtbot.waitSignal(project.on_labels_changed):
        project.labels.append(first)
    with qtbot.waitSignal(project.on_labels_changed):
        project.labels.append(second)
    with qtbot.waitSignal(project.on_labels_changed):
        project.labels[0] = third
    assert [label.name for label in project._data.labels] == ["Branch", "Algae"]
    project.mark_clean()
    with qtbot.waitSignal(project.on_labels_changed):
        third.name = "Renamed"
    assert project.dirty
    assert project._data.labels[0].name == "Renamed"
    # Act / Assert: removed children no longer notify or dirty the project
    with qtbot.assertNotEmitted(project.on_labels_changed):
        first.name = "Detached after replacement"
    with qtbot.waitSignal(project.on_labels_changed):
        project.labels.remove(third)
    assert [label.name for label in project._data.labels] == ["Algae"]
    project.mark_clean()
    with qtbot.assertNotEmitted(project.on_labels_changed):
        third.name = "Detached"
        first.name = "Also detached"
    assert not project.dirty


def test_should_preserve_label_values_when_project_is_saved_and_reopened(tmp_path: Path) -> None:
    """Should preserve label values when project is saved and reopened."""
    # Arrange
    labels = [
        AnnotationLabel(id=UUID(int=2), name="Coral / Branch", coralnet_id=42, coralnet_short_code="CB"),
        AnnotationLabel(id=UUID(int=1), name="  Algae é  "),
    ]
    project = QProjectModel(Project(id=UUID(int=0), name="Project", metadata={}, photos=[], folders=[], labels=labels))
    path = tmp_path / "labels.pbproj"
    # Act
    assert QProjectModel.save_project_to_path(parent=None, project_model=project, path=path)
    reopened = QProjectModel.open_project_from_path(
        parent=None, old_project=None, new_project_file=path, initial_dir=tmp_path
    )
    # Assert
    assert reopened is not None
    assert reopened._data.labels == labels
    assert [label.id for label in reopened.labels] == [label.id for label in labels]
    assert not reopened.dirty


@pytest.mark.parametrize(
    ("contents", "load_error", "expected_details"),
    [
        (None, None, ("FileNotFoundError",)),
        ("{}", None, ("id", "name", "Field required")),
        ('{"photos_path": "photos", "export_path": "export"}', None, ("Extra inputs are not permitted",)),
        ("{", None, ("Invalid JSON",)),
        (b"\xff", None, ("UnicodeDecodeError",)),
        (None, PermissionError("Permission denied"), ("PermissionError: Permission denied",)),
        (None, ImportError("Project importer unavailable"), ("ImportError: Project importer unavailable",)),
    ],
)
def test_should_show_diagnostics_until_closed_when_project_cannot_be_opened(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    caplog: LogCaptureFixture,
    close_message_dialog: Callable[[], list[MessageDialog]],
    contents: str | bytes | None,
    load_error: OSError | ImportError | None,
    expected_details: tuple[str, ...],
) -> None:
    """Should show diagnostics until closed when project cannot be opened."""
    # Arrange
    project_file = tmp_path / "invalid.pbproj"
    if isinstance(contents, bytes):
        project_file.write_bytes(contents)
    elif contents is not None:
        project_file.write_text(contents, encoding="utf-8")
    if load_error is not None:

        def fail_load(cls: type[Project], project_file: str | Path) -> Project:
            assert load_error is not None
            raise load_error

        monkeypatch.setattr(Project, "load_from_file", classmethod(fail_load))
    old_project = QProjectModel()
    old_project.mark_clean()

    # Act: the timer clicks the real Close button during the modal event loop.
    dialogs = close_message_dialog()
    with caplog.at_level(logging.ERROR):
        project = QProjectModel.open_project_from_path(None, old_project, project_file, None)

    # Assert
    assert project is None
    assert len(dialogs) == 1
    dialog = dialogs[0]
    assert not dialog.isVisible()
    assert dialog.windowTitle() == "Open Project Failed"
    assert str(project_file) in dialog.ui.lblMessage.text()
    details = dialog.ui.txtDetails.toPlainText()
    assert all(text in details for text in expected_details)
    assert caplog.records[-1].exc_info is not None
    assert old_project.project_file is None
    assert not old_project.dirty


def test_should_create_uuid_backed_project_when_data_is_omitted() -> None:
    """Test should create a UUID-backed project, when data is omitted."""
    # Arrange / Act
    model = QProjectModel()

    # Assert
    assert isinstance(model.id, UUID)
    assert model.name == "Untitled Project"
    assert model.metadata == {}
    assert model.folders == []
    assert len(model.photos) == 0


def test_should_validate_project_fields_when_property_is_assigned(qtbot: QtBot) -> None:
    """Test should validate project fields, when a property is assigned."""
    # Arrange
    model = QProjectModel()
    model.mark_clean()

    # Act / Assert
    with qtbot.waitSignal(model.on_name_changed):
        model.name = "Validated project"
    assert model.name == "Validated project"
    assert model.dirty
    with pytest.raises(ValueError, match="valid UUID"):
        model.id = "not-a-uuid"  # type: ignore[assignment]  # ty: ignore[invalid-assignment]
    assert model.name == "Validated project"


def test_should_emit_transient_path_signals_without_dirtying_when_path_changes(qtbot: QtBot, tmp_path: Path) -> None:
    """Test should emit transient path signals, when a session path changes."""
    # Arrange
    model = QProjectModel()
    model.mark_clean()
    project_file = tmp_path / "project.pbproj"
    photos_path = tmp_path / "photos"
    export_path = tmp_path / "export"

    # Act / Assert
    with qtbot.waitSignal(model.on_project_file_changed):
        model.project_file = project_file
    with qtbot.waitSignal(model.on_photos_path_changed):
        model.photos_path = photos_path
    with qtbot.waitSignal(model.on_export_path_changed):
        model.export_path = export_path
    assert not model.dirty
    assert model.project_file == project_file
    assert model.photos_path == photos_path
    assert model.export_path == export_path
    assert "photos_path" not in model._data.model_dump()
    assert "export_path" not in model._data.model_dump()


def test_should_bind_top_level_photos_when_project_is_initialized(qtbot: QtBot, tmp_path: Path) -> None:
    """Test should bind top-level photos, when a project is initialized."""
    # Arrange
    photo = Photo(id="photo", image_path=tmp_path / "photo.jpg", width=10, height=20, metadata={})
    project = Project(
        id=UUID("00000000-0000-0000-0000-000000000001"), name="Project", metadata={}, photos=[photo], folders=[]
    )

    # Act
    model = QProjectModel(project)

    # Assert
    assert isinstance(model.photos, QListModel)
    assert len(model.photos) == 1
    assert isinstance(model.photos[0], QPhotoModel)
    assert model.photos[0].image_path == photo.image_path
    assert model.photos.parent() is model


def test_should_save_and_reopen_direct_project_when_project_is_persisted(tmp_path: Path) -> None:
    """Test should save and reopen the direct Project payload, when persisted."""
    # Arrange
    photo_path = tmp_path / "photos" / "photo.jpg"
    photo = Photo(id="photo", image_path=photo_path, width=10, height=20, metadata={})
    project = Project(
        id=UUID("00000000-0000-0000-0000-000000000001"), name="Project", metadata={}, photos=[photo], folders=[]
    )
    model = QProjectModel(project)
    project_file = tmp_path / "project.pbproj"

    # Act
    assert QProjectModel.save_project_to_path(None, model, project_file)
    reopened = QProjectModel.open_project_from_path(None, None, project_file, None)

    # Assert
    assert reopened is not None
    assert reopened.project_file == project_file
    assert reopened.photos_path == photo_path.parent
    assert reopened.export_path is None
    assert reopened._data == project
    assert not reopened.dirty
