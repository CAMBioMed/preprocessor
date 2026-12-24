import logging
from pathlib import Path
from uuid import UUID

import pytest
from _pytest.logging import LogCaptureFixture
from _pytest.monkeypatch import MonkeyPatch
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from preprocessor.core.serialization.photo import Photo
from preprocessor.core.serialization.project import Project
from preprocessor.gui.model import QListModel, QPhotoModel, QProjectModel


@pytest.fixture(autouse=True)
def ensure_qapp(qapp: QApplication) -> QApplication:
    """Ensure a QApplication exists for tests that rely on it."""
    return qapp


@pytest.mark.parametrize("contents", [None, "{}", '{"photos_path": "photos", "export_path": "export"}'])
def test_should_report_open_failure_when_project_is_missing_or_obsolete(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    caplog: LogCaptureFixture,
    contents: str | None,
) -> None:
    """Should report open failure when a project is missing or obsolete."""
    # Arrange
    project_file = tmp_path / "invalid.pbproj"
    if contents is not None:
        project_file.write_text(contents, encoding="utf-8")
    errors: list[str] = []
    monkeypatch.setattr(QMessageBox, "critical", lambda parent, title, text: errors.append(text))

    # Act
    with caplog.at_level(logging.ERROR):
        project = QProjectModel.open_project_from_path(None, None, project_file, None)

    # Assert
    assert project is None
    assert len(errors) == 1
    assert str(project_file) in errors[0]
    assert caplog.records[-1].exc_info is not None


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
