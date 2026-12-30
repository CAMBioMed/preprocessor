import contextlib
import logging
import os
from pathlib import Path
from traceback import format_exception
from typing import Any
from uuid import UUID, uuid4

from pydantic import JsonValue
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget

from preprocessor.core.serialization.folder import Folder
from preprocessor.core.serialization.project import Project
from preprocessor.gui.message_dialog import MessageDialog
from preprocessor.gui.model._q_annotation_label_model import QAnnotationLabelModel
from preprocessor.gui.model._q_list_model import QListModel
from preprocessor.gui.model._q_model import QModel
from preprocessor.gui.model._q_photo_model import QPhotoModel

logger = logging.getLogger(__name__)


class QProjectModel(QModel[Project]):
    """The model for a project, used for the GUI."""

    on_id_changed: Signal = Signal(object)
    on_name_changed: Signal = Signal(str)
    on_metadata_changed: Signal = Signal(object)
    on_folders_changed: Signal = Signal(object)
    on_project_file_changed: Signal = Signal(object)
    on_photos_changed: Signal = Signal()
    on_labels_changed: Signal = Signal()
    """Emit when the label collection or a contained label changes."""
    on_photos_path_changed: Signal = Signal(object)
    on_export_path_changed: Signal = Signal(object)

    _labels: QListModel[QAnnotationLabelModel]
    _photos: QListModel[QPhotoModel]
    _connected_photos: set[QPhotoModel]
    _project_file: Path | None
    _photos_path: Path | None
    _export_path: Path | None

    def __init__(
        self,
        data: Project | dict[str, Any] | None = None,
        *,
        project_file: Path | None = None,
        photos_path: Path | None = None,
        export_path: Path | None = None,
    ) -> None:
        if data is None:
            data = Project(id=uuid4(), name="Untitled Project", metadata={}, photos=[], folders=[])
        super().__init__(model_cls=Project, data=data)
        self._project_file = project_file
        self._photos_path = photos_path
        self._export_path = export_path

        # Create QListModel containers for interactive use
        self._photos = QListModel[QPhotoModel](parent=self)
        # Track which model instances we've connected signal handlers to
        self._connected_photos: set[QPhotoModel] = set()
        # Wire photos list changes to mark dirty and (re)wire photo handlers
        self._photos.bind_to_model(self, "photos", self._handle_photos_changed)
        # Populate the QListModel containers from the initial data
        self._photos.populate_from_data(self._data.photos, QPhotoModel)
        self._labels = QListModel[QAnnotationLabelModel](parent=self)
        self._labels.bind_to_model(self, "labels", self._handle_labels_changed)
        self._labels.populate_from_data(self._data.labels, QAnnotationLabelModel)

    ################
    ## Properties ##
    ################

    @property
    def project_file(self) -> Path | None:
        """
        The file path where the project is or will be saved, or None if not set.
        This property is not serialized/deserialized.
        """
        return self._project_file

    @project_file.setter
    def project_file(self, path: Path | None) -> None:
        if self._project_file != path:
            self._project_file = path
            self.on_project_file_changed.emit(path)
            self.on_changed.emit()

    @property
    def photos(self) -> QListModel[QPhotoModel]:
        """The list of photos in the project."""
        return self._photos

    @property
    def id(self) -> UUID:
        """The validated project UUID."""
        return self._data.id

    @id.setter
    def id(self, value: UUID) -> None:
        self._set_field("id", value)

    @property
    def name(self) -> str:
        """The project display name."""
        return self._data.name

    @name.setter
    def name(self, value: str) -> None:
        self._set_field("name", value)

    @property
    def metadata(self) -> dict[str, JsonValue]:
        """The project metadata dictionary."""
        return self._data.metadata

    @metadata.setter
    def metadata(self, value: dict[str, JsonValue]) -> None:
        self._set_field("metadata", value)

    @property
    def folders(self) -> list[Folder]:
        """The project's serialized folder tree."""
        return self._data.folders

    @folders.setter
    def folders(self, value: list[Folder]) -> None:
        self._set_field("folders", value)

    @property
    def labels(self) -> QListModel[QAnnotationLabelModel]:
        """The ordered, flat collection of project-local labels."""
        return self._labels

    @property
    def photos_path(self) -> Path | None:
        """The session-only directory from which photos were last added."""
        return self._photos_path

    @photos_path.setter
    def photos_path(self, path: Path | None) -> None:
        if self._photos_path != path:
            self._photos_path = path
            self.on_photos_path_changed.emit(path)
            self.on_changed.emit()

    @property
    def export_path(self) -> Path | None:
        """The session-only directory to which photos will be exported."""
        return self._export_path

    @export_path.setter
    def export_path(self, path: Path | None) -> None:
        if self._export_path != path:
            self._export_path = path
            self.on_export_path_changed.emit(path)
            self.on_changed.emit()

    #####################
    ## Signal Handlers ##
    #####################

    def _handle_labels_changed(self) -> None:
        """Notify callers that a contained label changed."""
        self.mark_dirty()
        self.on_labels_changed.emit()
        self.on_changed.emit()

    def _handle_photos_changed(self) -> None:
        """Handle a change in the photo models."""
        self.mark_dirty()
        with contextlib.suppress(Exception):
            self.on_photos_changed.emit()
        with contextlib.suppress(Exception):
            self.on_changed.emit()

    @staticmethod
    def new_project(
        parent: QWidget | None,
        old_project: "QProjectModel | None",
        initial_dir: Path | None,
    ) -> "QProjectModel | None":
        """
        Return the new QProjectModel if successful, or None if canceled or failed.

        If `old_project` is not None and there are unsaved changes, the user will be prompted to save
        before creating a new project; if they choose to cancel, this function will return None.

        :param parent: The parent widget for the dialog.
        :param old_project: The existing project model that may have unsaved changes;
        can be None if no project is open.
        :param initial_dir: An optional initial directory for the save dialog;
        can be None to use the default.
        :return: A new QProjectModel if a project was created, or None if the operation was canceled or failed.
        """
        if not QProjectModel.save_project_if_dirty(parent, old_project, initial_dir):
            return None
        return QProjectModel()

    @staticmethod
    def open_project(
        parent: QWidget | None,
        old_project: "QProjectModel | None",
        initial_dir: Path | None,
    ) -> "QProjectModel | None":
        """
        Show a file dialog to open a project file, and return the loaded QProjectModel if successful,
        or None if canceled or failed.

        If `old_project` is not None and there are unsaved changes, the user will be prompted to save
        before opening a new project; if they choose to cancel, this function will return None.

        :param parent: The parent widget for the dialog.
        :param old_project: The existing project model that may have unsaved changes;
        can be None if no project is open.
        :param initial_dir: An optional initial directory to open the file dialog in;
        can be None to use the default.
        :return: A loaded QProjectModel if a project was opened, or None if the operation was canceled or failed.
        """
        path, _ = QFileDialog.getOpenFileName(
            parent,
            "Open Project",
            str(initial_dir) if initial_dir else "",
            "Project Files (*.pbproj);;All Files (*)",
        )
        if not path:
            return None
        return QProjectModel.open_project_from_path(parent, old_project, Path(path), initial_dir)

    @staticmethod
    def save_project(
        parent: QWidget | None,
        project: "QProjectModel",
        initial_dir: Path | None,
    ) -> bool:
        """
        Save the given project; return True if successful, False if canceled or failed.

        :param parent: The parent widget for any dialogs; can be None if not needed.
        :param project: The project model to save; must not be None.
        :param initial_dir: An optional initial directory to open the file save dialog in;
        can be None to use the default.
        :return: True if the project was successfully saved, or False if the operation was canceled or failed.
        """
        if project.project_file is not None:
            return QProjectModel.save_project_to_path(parent, project, project.project_file)
        return QProjectModel.save_project_as(parent, project, initial_dir)

    @staticmethod
    def save_project_as(
        parent: QWidget | None,
        project: "QProjectModel",
        initial_dir: Path | None,
    ) -> bool:
        """
        Show a file dialog to save the given project.

        :param parent: The parent widget for the dialog.
        :param project: The project model to save; must not be None.
        :param initial_dir: An optional initial directory to open the file dialog in;
        can be None to use the default.
        :return: True if the project was successfully saved, or False if the operation was canceled or failed.
        """
        path, _ = QFileDialog.getSaveFileName(
            parent,
            "Save Project",
            str(project.project_file) if project.project_file else str(initial_dir) if initial_dir else "",
            "Project Files (*.pbproj);;All Files (*)",
        )
        if not path:
            return False
        return QProjectModel.save_project_to_path(parent, project, Path(path))

    @staticmethod
    def save_project_if_dirty(
        parent: QWidget | None,
        project: "QProjectModel | None",
        initial_dir: Path | None,
    ) -> bool:
        """
        If the project has unsaved changes, prompt the user to save; return True if it's now safe to proceed
        (either no unsaved changes or the user saved or chose not to save), or False if the user canceled.

        :param parent: The parent widget for the dialog.
        :param project: The project model that may have unsaved changes; can be None if no project is open.
        :return: True if it's safe to proceed (no unsaved changes, or the user saved, or the user chose not to save),
        or False if the user canceled.
        """
        if project is None or not project.dirty:
            return True
        msg_box = QMessageBox(parent)
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setWindowTitle("Unsaved Changes")
        msg_box.setText("The current project has unsaved changes. Do you want to save before proceeding?")
        save_button = msg_box.addButton("Save", QMessageBox.ButtonRole.AcceptRole)
        discard_button = msg_box.addButton("Discard", QMessageBox.ButtonRole.DestructiveRole)
        msg_box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        msg_box.exec()

        clicked_button = msg_box.clickedButton()
        if clicked_button == save_button:
            return QProjectModel.save_project(parent, project, initial_dir)
        return clicked_button == discard_button

    @staticmethod
    def open_project_from_path(
        parent: QWidget | None,
        old_project: "QProjectModel | None",
        new_project_file: Path,
        initial_dir: Path | None,
    ) -> "QProjectModel | None":
        """
        Load a project file, returning None if canceled or failed.

        If `old_project` is not None and there are unsaved changes, the user will be prompted to save
        before opening a new project; if they choose to cancel, this function will return None.
        File access, import, and validation failures are logged. When a QApplication exists,
        a modal error dialog shows diagnostic details until the user closes it.

        :param parent: The parent widget for the dialog.
        :param old_project: The existing project model that may have unsaved changes; can be None if no project is open.
        :param new_project_file: The file path to the project file to open.
        :param initial_dir: An optional initial directory to open the file save dialog in;
        can be None to use the default.
        :return: A loaded QProjectModel if a project was opened, or None if the operation was canceled or failed.
        """
        if not QProjectModel.save_project_if_dirty(parent, old_project, initial_dir):
            return None
        try:
            project = Project.load_from_file(new_project_file)
            photo_dirs = [photo.image_path.parent for photo in project.photos]
            photos_path = Path(os.path.commonpath(photo_dirs)) if photo_dirs else None
            project_model = QProjectModel(
                project,
                project_file=new_project_file,
                photos_path=photos_path,
                export_path=None,
            )
            project_model.mark_clean()
            return project_model
        except (OSError, ValueError, ImportError) as exc:
            logger.exception("Failed to open project file %s: %s", new_project_file, exc, exc_info=exc)
            if QApplication.instance() is not None:
                dialog = MessageDialog(
                    f"Could not open project:\n{new_project_file}",
                    details="".join(format_exception(exc)),
                    parent=parent,
                )
                dialog.setWindowTitle("Open Project Failed")
                dialog.exec()
            return None

    @staticmethod
    def save_project_to_path(
        parent: QWidget | None,
        project_model: "QProjectModel",
        path: Path,
    ) -> bool:
        """
        Save the given project to the given path; return True if successful, False if canceled or failed.

        :param parent: The parent widget for any dialogs; can be None if not needed.
        :param project_model: The project model to save; must not be None.
        :param path: The file path to save the project to.
        :return: True if the project was successfully saved, or False if the operation failed.
        """
        try:
            project = project_model._data
            project.save_to_file(path)
            project_model.project_file = path
            project_model.mark_clean()
        except Exception as exc:
            logger.exception("Failed to save project file %s: %s", path, exc)
            if QApplication.instance() is not None:
                QMessageBox.critical(
                    parent,
                    "Save Project Failed",
                    f"Failed to save project file:\n{path}\n\n{exc}",
                )
            return False
        return True
