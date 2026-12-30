import logging
import warnings
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QObject, Qt, Slot
from PySide6.QtGui import QCloseEvent, QIcon, QKeySequence
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QWidget

from preprocessor import app_formal_name
from preprocessor.core.serialization import Photo
from preprocessor.core.transform.detect_quadrat_analysis import (
    DetectQuadratAnalysisJob,
    defaultParams,
)
from preprocessor.core.types import ImageRGB
from preprocessor.gui.about_dialog import show_about_dialog
from preprocessor.gui.apply_parameters_dialog import ApplyParametersDialog
from preprocessor.gui.coralnet_labelset_import import import_coralnet_labelset
from preprocessor.gui.designer.ui_main_window import Ui_MainWindow
from preprocessor.gui.editor_dock_widget import EditorDockWidget
from preprocessor.gui.jobs.add_photo_job import AddPhotoJob
from preprocessor.gui.jobs.export_photo_job import ExportPhotoJob
from preprocessor.gui.jobs.qjobs import QJob
from preprocessor.gui.label_dialog import LabelDialog
from preprocessor.gui.labels_dock_widget import LabelsDockWidget
from preprocessor.gui.metadata_dialog import MetadataDialog
from preprocessor.gui.model import QAnnotationLabelModel, QApplicationState, QPhotoModel, QProjectModel
from preprocessor.gui.photo_editor_widget import PhotoEditorWidget, Tool
from preprocessor.gui.progress_dialog import ProgressDialog
from preprocessor.gui.project_settings_dialog import ProjectSettingsDialog
from preprocessor.gui.properties_dock_widget import PropertiesDockWidget
from preprocessor.gui.thumbnail_dock_widget import ThumbnailDockWidget
from preprocessor.gui.tree_dock_widget import TreeDockWidget
from preprocessor.gui.utils import icon_from_resource

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    ui: Ui_MainWindow
    model: QApplicationState

    properties_dock: PropertiesDockWidget
    """The dock widget showing properties."""
    thumbnail_dock: ThumbnailDockWidget
    """The dock widget showing image thumbnails."""
    editor_dock: EditorDockWidget
    """The dock widget with edit controls."""
    tree_dock: TreeDockWidget
    """The dock widget showing directories of project photos."""
    labels_dock: LabelsDockWidget
    """The dock widget showing project labels."""
    central_widget: PhotoEditorWidget
    """The central widget showing the image."""
    _bound_project: QProjectModel | None = None

    def __init__(self, model: QApplicationState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle(app_formal_name)
        self._setup_icons()
        self._setup_keyboard_shortcuts()
        self._create_thumbnail_dock()
        self._create_editor_dock()
        self._create_tree_dock()
        self._create_labels_dock()
        self._create_photo_editor()

        self.model = model
        self._connect_signals()

        self.read_settings()
        self._handle_current_project_changed(self.model.current_project)

    def _bind_project_signals(self, project: QProjectModel) -> None:
        """Connect/disconnect signals for the currently bound project."""
        # Disconnect previous project
        old_project = self._bound_project
        if old_project is not None:
            with warnings.catch_warnings():
                # Raises a RuntimeWarning when the old project was never connected (i.e. the initial empty project)
                warnings.filterwarnings("ignore", category=RuntimeWarning)
                old_project.on_project_file_changed.disconnect(self._handle_project_file_changed)
                old_project.on_dirty_changed.disconnect(self._handle_dirty_changed)
                old_project.photos.on_changed.disconnect(self._handle_photos_changed)
                old_project.on_labels_changed.disconnect(self._handle_labels_changed)

        self._bound_project = project
        # Connect new project
        if project is not None:
            project.on_project_file_changed.connect(self._handle_project_file_changed)
            project.on_dirty_changed.connect(self._handle_dirty_changed)
            project.photos.on_changed.connect(self._handle_photos_changed)
            project.on_labels_changed.connect(self._handle_labels_changed)

    def _handle_project_file_changed(self, _path: Path | None) -> None:
        """Handle when the project's file changes."""
        project = self.model.current_project
        if project is not None:
            project_directory = project.project_file.parent.resolve() if project.project_file else None
            self.tree_dock.set_photos(project.photos, project_directory=project_directory, reset_active=True)
            self._update_thumbnails()
        self._update_window_title()

    def _update_window_title(self) -> None:
        """Set the window title to include the current project's name, if any."""
        base_title = "Cambiomed Preprocessor"
        proj = self.model.current_project
        if proj is None:
            self.setWindowTitle(base_title)
            return
        fp = proj.project_file
        name = Path(fp).name if fp else "Untitled Project"
        photo_count = len(proj.photos)
        dirty_marker = "*" if proj.dirty else ""
        project_title = f"{name} ({photo_count} photos){dirty_marker}"
        photo_title = f"{self.model.current_photo.name}" if self.model.current_photo else "<none>"
        self.setWindowTitle(f"{base_title} — {project_title} {photo_title}")

    def _update_thumbnails(self, *_args: object) -> None:
        """Update the thumbnails to match the active directory of the current project."""
        if self.model.current_project is not None:
            active_directory = self.tree_dock.model.active_directory
            self.thumbnail_dock.update_thumbnails(
                self.tree_dock.model.photos_in_directory(active_directory),
                self.model.current_project.project_file,
            )

    def _setup_icons(self) -> None:
        """Set up icons for actions."""
        # File menu
        self.ui.menuFile_NewProject.setIcon(QIcon(QIcon.fromTheme(QIcon.ThemeIcon.DocumentNew)))
        self.ui.menuFile_OpenProject.setIcon(QIcon(QIcon.fromTheme(QIcon.ThemeIcon.DocumentOpen)))
        # prefer packaged resource icon if available
        self.ui.menuFile_OpenProject.setIcon(icon_from_resource("icons/fuguex2/folder-open-image.png"))
        self.ui.menuFile_SaveProject.setIcon(icon_from_resource("icons/fuguex2/disk-black.png"))
        self.ui.menuFile_SaveProjectAs.setIcon(icon_from_resource("icons/fuguex2/disks-black.png"))
        self.ui.menuFile_ExportAll.setIcon(icon_from_resource("icons/fuguex2/disk--arrow.png"))
        self.ui.menuFile_Exit.setIcon(QIcon(QIcon.fromTheme(QIcon.ThemeIcon.ApplicationExit)))

        # Tools menu
        self.ui.menuTools_Move.setIcon(icon_from_resource("icons/fuguex2/cursor.png"))
        self.ui.menuTools_DrawQuadrat.setIcon(icon_from_resource("icons/fuguex2/zone-select.png"))
        self.ui.menuTools_Ruler.setIcon(icon_from_resource("icons/fuguex2/ruler.png"))

        # Help menu
        self.ui.menuHelp_About.setIcon(QIcon(QIcon.fromTheme(QIcon.ThemeIcon.HelpAbout)))

    def _setup_keyboard_shortcuts(self) -> None:
        """
        Set up keyboard shortcuts for actions.

        As Qt Creator/Designer does not support setting StandardKey shortcuts,
        we do it manually here. See:
        https://forum.qt.io/topic/6259/qt-designer-does-not-support-qkeysequence-standardkey
        """
        # File menu
        self.ui.menuFile_NewProject.setShortcut(QKeySequence.StandardKey.New)
        self.ui.menuFile_OpenProject.setShortcut(QKeySequence.StandardKey.Open)
        self.ui.menuFile_SaveProject.setShortcut(QKeySequence.StandardKey.Save)
        self.ui.menuFile_SaveProjectAs.setShortcut(QKeySequence.StandardKey.SaveAs)
        self.ui.menuFile_Exit.setShortcut(QKeySequence.StandardKey.Quit)

        # Tools menu
        self.ui.menuTools_Move.setShortcut(QKeySequence(Qt.Key.Key_V))
        self.ui.menuTools_DrawQuadrat.setShortcut(QKeySequence(Qt.Key.Key_C))
        self.ui.menuTools_Ruler.setShortcut(QKeySequence(Qt.Key.Key_R))  # or CTRL+R/Cmd+R?

        # Help menu
        self.ui.menuHelp_About.setShortcut(QKeySequence.StandardKey.HelpContents)

    def _create_thumbnail_dock(self) -> None:
        """Create the thumbnail list dock widget."""
        self.thumbnail_dock = ThumbnailDockWidget(self)
        self.thumbnail_dock.setAllowedAreas(
            Qt.DockWidgetArea.TopDockWidgetArea | Qt.DockWidgetArea.BottomDockWidgetArea
        )
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.thumbnail_dock)

    def _create_editor_dock(self) -> None:
        """Create the editor dock widget."""
        self.editor_dock = EditorDockWidget(self)
        self.editor_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.editor_dock)

    def _create_tree_dock(self) -> None:
        """Create the directories tree dock widget."""
        self.tree_dock = TreeDockWidget(self)
        self.tree_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.tree_dock)

    def _create_labels_dock(self) -> None:
        """Create the flat label tree to the right of the editor controls."""
        self.labels_dock = LabelsDockWidget(self)
        self.labels_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.labels_dock)
        self.splitDockWidget(self.editor_dock, self.labels_dock, Qt.Orientation.Horizontal)

    def _create_photo_editor(self) -> None:
        """Create the central photo editor widget."""
        self.central_widget = PhotoEditorWidget(self)
        self.setCentralWidget(self.central_widget)

    def _connect_signals(self) -> None:
        """Connect signals to slots."""
        # File menu
        self.ui.menuFile_NewProject.triggered.connect(self._handle_new_project_action)
        self.ui.menuFile_OpenProject.triggered.connect(self._handle_open_project_action)
        self.ui.menuFile_SaveProject.triggered.connect(self._handle_save_project_action)
        self.ui.menuFile_SaveProjectAs.triggered.connect(self._handle_save_project_as_action)
        self.ui.menuFile_ProjectSettings.triggered.connect(self._handle_project_settings_action)
        self.ui.menuFile_ExportAll.triggered.connect(self._handle_export_all_action)
        self.ui.menuFile_Exit.triggered.connect(self.close)

        # Edit menu
        self.ui.menuEdit_DetectQuadrat.triggered.connect(self._handle_detect_quadrat_action)

        # Tools menu
        self.ui.menuTools_Move.triggered.connect(lambda: self._handle_tool_action(Tool.Move))
        self.ui.menuTools_DrawQuadrat.triggered.connect(lambda: self._handle_tool_action(Tool.DrawQuadrat))
        self.ui.menuTools_Ruler.triggered.connect(lambda: self._handle_tool_action(Tool.Ruler))

        # Extra menu
        self.ui.menuExtra_ImportCoralNetLabelset.triggered.connect(self._handle_import_coralnet_labelset_action)

        # Window menu
        self.ui.menuWindow_ShowThumbnailsPanel.triggered.connect(lambda: self.thumbnail_dock.setVisible(True))
        self.ui.menuWindow_ShowEditorPanel.triggered.connect(lambda: self.editor_dock.setVisible(True))
        self.ui.menuWindow_ShowDirectoriesPanel.triggered.connect(lambda: self.tree_dock.setVisible(True))
        self.ui.menuWindow_ShowLabelsPanel.triggered.connect(lambda: self.labels_dock.setVisible(True))

        # Help menu
        self.ui.menuHelp_About.triggered.connect(self._handle_help_about_action)

        # Editor dock
        self.editor_dock.on_autodetect_quadrat_clicked.connect(self._handle_detect_quadrat_action)
        self.editor_dock.on_edit_metadata_clicked.connect(self._handle_edit_metadata_action)

        # Thumbnail dock
        self.thumbnail_dock.on_add_photos_action.connect(self._handle_add_photos_action)
        self.thumbnail_dock.on_add_directory_action.connect(self._handle_add_directory_action)
        self.thumbnail_dock.on_remove_photos_action.connect(self._handle_remove_photos_action)
        self.thumbnail_dock.on_item_double_clicked.connect(self._handle_photo_opened)
        self.thumbnail_dock.on_apply_parameters_to_selected.connect(self._handle_apply_to_selected_action)
        self.thumbnail_dock.on_set_metadata_to_selected.connect(self._handle_edit_selected_metadata_action)

        # Labels dock
        self.labels_dock.on_add_label_action.connect(self._handle_add_label_action)
        self.labels_dock.on_edit_label_action.connect(self._handle_edit_label_action)
        self.labels_dock.on_remove_label_action.connect(self._handle_remove_label_action)

        # Directory tree dock
        self.tree_dock.model.on_active_directory_changed.connect(self._update_thumbnails)

        # Model
        self.model.on_current_project_changed.connect(self._handle_current_project_changed)
        self.model.on_current_photo_changed.connect(self._handle_current_photo_changed)

    def _handle_import_coralnet_labelset_action(self) -> None:
        """Choose a labelset CSV to import into the active, possibly untitled project."""
        project = self.model.current_project
        directory = project.project_file.parent if project.project_file else self.model.projects_path
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Import CoralNet labelset",
            str(directory) if directory is not None else "",
            "CSV Files (*.csv);;All Files (*)",
        )
        if not filename:
            return
        import_coralnet_labelset(self.model.current_project, Path(filename), parent=self)

    def _handle_add_label_action(self) -> None:
        """Open a modal dialog to add a label to the active project."""
        LabelDialog(self.model.current_project, parent=self).exec()

    def _handle_edit_label_action(self, label: QAnnotationLabelModel) -> None:
        """Open a modal dialog to edit the selected label without replacing it."""
        LabelDialog(self.model.current_project, label=label, parent=self).exec()

    def _handle_remove_label_action(self, label: QAnnotationLabelModel) -> None:
        """Remove the selected label immediately using the project collection."""
        self.model.current_project.labels.remove(label)

    def _handle_new_project_action(self) -> None:
        new_project = QProjectModel.new_project(self, self.model.current_project, self.model.projects_path)
        if new_project is not None:
            self.model.current_photo = None
            self.model.projects_path = (
                new_project.project_file.parent if new_project.project_file else self.model.projects_path
            )
            self.model.current_project = new_project

    def _handle_open_project_action(self) -> None:
        new_project = QProjectModel.open_project(self, self.model.current_project, self.model.projects_path)
        if new_project is not None:
            self.model.current_photo = None
            self.model.projects_path = (
                new_project.project_file.parent if new_project.project_file else self.model.projects_path
            )
            self.model.current_project = new_project

    def _handle_save_project_action(self) -> None:
        QProjectModel.save_project(self, self.model.current_project, self.model.current_project.project_file)

    def _handle_save_project_as_action(self) -> None:
        QProjectModel.save_project_as(self, self.model.current_project, self.model.projects_path)

    def _handle_project_settings_action(self) -> None:
        dialog = ProjectSettingsDialog(self.model.current_project, self)
        dialog.exec()

    def _handle_export_all_action(self) -> None:
        assert self.model.current_project is not None
        project = self.model.current_project
        # If the path is not valid (anymore), the dialog still works and defaults to the current working directory
        initial_path = str(project.export_path or "")
        export_dir = QFileDialog.getExistingDirectory(self, "Export photos", initial_path)
        if not export_dir:
            return
        export_path = Path(export_dir)

        # Save the settings
        self.model.current_project.export_path = export_path

        try:
            export_path.mkdir(parents=True, exist_ok=True)
        except FileExistsError:
            QMessageBox.warning(self, "Error", "The output path exists and is not a directory.")
            return

        # Group the photos
        groups = Photo.group_photos(photo._data for photo in self.model.current_project.photos)

        # Show the progress UI and start export
        jobs: list[QJob] = []
        for group in groups:
            for idx, p in enumerate(group):
                job = ExportPhotoJob(p, idx, export_path)
                jobs.append(job)

        # Show progress dialog and run jobs; dialog is modal and will block until done
        dlg = ProgressDialog("Exporting Photos", jobs, parent=self, run_in_thread=True)
        dlg.exec()

    def _handle_detect_quadrat_action(self) -> None:
        """Detect a quadrat, logging failures without changing existing annotations."""
        photo = self.model.current_photo
        if photo is None:
            return

        original_path = photo.image_path
        try:
            image = ImageRGB.from_file(original_path)
            job = DetectQuadratAnalysisJob(image, defaultParams)
            result = job()
            if not result.is_valid():
                logger.warning("Quadrat autodetection found no valid quadrat for %s", original_path)
                return
            corners = list(result.as_tuple())
        except Exception:
            logger.exception("Quadrat autodetection failed for %s", original_path)
            return

        photo.quadrat_corners = corners
        self._handle_current_photo_changed(photo)

    def _handle_tool_action(self, tool: Tool) -> None:
        self.ui.menuTools_Move.setChecked(tool == Tool.Move)
        self.ui.menuTools_DrawQuadrat.setChecked(tool == Tool.DrawQuadrat)
        self.ui.menuTools_Ruler.setChecked(tool == Tool.Ruler)
        self.central_widget.set_tool(tool)

    def _handle_help_about_action(self) -> None:
        show_about_dialog(self)

    def _project_for_photo_addition(self) -> QProjectModel | None:
        """Return the saved current project, or ``None`` when saving is canceled or fails."""
        project = self.model.current_project
        assert project is not None
        if project.project_file is None:
            if not QProjectModel.save_project(self, project, self.model.projects_path):
                return None
            assert project.project_file is not None
            self.model.projects_path = project.project_file.parent
        return project

    def _handle_add_photos_action(self) -> None:
        """Select individual files and add them to the current project."""
        project = self._project_for_photo_addition()
        if project is None:
            return
        assert project.project_file is not None
        initial_path = str(project.photos_path or project.project_file.parent)
        filenames, _ = QFileDialog.getOpenFileNames(
            self,
            "Add Photo",
            initial_path,
            "Photos (*.jpg;*.jpeg);;All Files (*)",
        )
        if not filenames:
            return

        paths = [Path(filename).resolve() for filename in filenames]
        self._add_photos(project, paths, paths[0].parent)

    def _handle_add_directory_action(self) -> None:
        """Select a directory and recursively add its JPEG photos."""
        project = self._project_for_photo_addition()
        if project is None:
            return
        assert project.project_file is not None
        initial_path = str(project.photos_path or project.project_file.parent)
        selected = QFileDialog.getExistingDirectory(self, "Add Photo Directory", initial_path)
        if not selected:
            return

        source_directory = Path(selected).resolve()
        project_directory = project.project_file.parent.resolve()
        if not source_directory.is_relative_to(project_directory):
            self._warn_photo_path_outside_project(source_directory, project_directory)
            return

        paths = sorted(
            candidate.resolve()
            for root, _directories, filenames in source_directory.walk(follow_symlinks=False)
            for filename in filenames
            if (candidate := root / filename).suffix.lower() in {".jpg", ".jpeg"} and candidate.is_file()
        )
        self._add_photos(project, paths, source_directory)

    def _warn_photo_path_outside_project(self, outside_path: Path, project_directory: Path) -> None:
        """Report that a selected or discovered photo path is outside the project directory."""
        QMessageBox.warning(
            self,
            "Cannot Add Photos",
            "A selected or discovered path is outside the project directory:"
            f"\n{outside_path}\n\nProject directory:\n{project_directory}",
        )

    def _add_photos(self, project: QProjectModel, paths: list[Path], source_directory: Path) -> None:
        """Add resolved photo paths from a source within the saved project directory."""
        assert project.project_file is not None
        project_directory = project.project_file.parent.resolve()
        outside_path = next(
            (path for path in (source_directory, *paths) if not path.is_relative_to(project_directory)),
            None,
        )
        if outside_path is not None:
            self._warn_photo_path_outside_project(outside_path, project_directory)
            return

        if not paths:
            QMessageBox.information(self, "No Photos Added", "No photos were added.")
            return

        if len(paths) > 10:
            directory_count = len({path.parent for path in paths})
            directory_word = "directory" if directory_count == 1 else "directories"
            response = QMessageBox.question(
                self,
                "Confirm Add Photos",
                f"Add {len(paths)} photos from {directory_count} {directory_word}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if response != QMessageBox.StandardButton.Yes:
                return

        photo_ids = {photo.id for photo in project._data.iter_photos()}

        class _AppendHelper(QObject):
            @Slot(object, bool)
            def handle_job_success(self, job: AddPhotoJob, _result: None) -> None:
                photo_data = job.result
                if photo_data is not None:
                    # Stems can repeat across directories or repeated imports.
                    if photo_data.id in photo_ids:
                        photo_data.id = str(uuid4())
                    photo_ids.add(photo_data.id)
                    project.photos.append(QPhotoModel(photo_data))

        photo_count_before = len(project.photos)
        jobs: list[QJob] = []
        helper = _AppendHelper(self)
        for path in paths:
            job = AddPhotoJob(path)
            job.signals.on_job_success.connect(helper.handle_job_success)
            jobs.append(job)

        dlg = ProgressDialog("Adding Photos", jobs, parent=self, run_in_thread=True)
        dlg.exec()

        if len(project.photos) == photo_count_before:
            QMessageBox.information(self, "No Photos Added", "No photos were added.")
            return
        project.photos_path = source_directory

    def _handle_remove_photos_action(self, selected: list[QPhotoModel]) -> None:
        assert self.model.current_project is not None
        for photo in selected:
            self.model.current_project.photos.remove(photo)

    def _handle_apply_to_selected_action(self, selected: list[QPhotoModel]) -> None:
        """Handle the 'Apply to all' context menu action."""
        if not selected:
            return
        dialog = ApplyParametersDialog(self.model, selected, self)
        dialog.exec()

    def _handle_edit_selected_metadata_action(self, selected: list[QPhotoModel]) -> None:
        """Handle the 'Edit Metadata' context menu action."""
        if not selected:
            # No photos selected
            return
        dialog = MetadataDialog(self.model, selected, self)
        dialog.exec()

    def _handle_edit_metadata_action(self) -> None:
        """Handle when the user clicks the 'Edit Metadata' button in the editor dock."""
        if self.model.current_photo is None:
            return
        dialog = MetadataDialog(self.model, [self.model.current_photo], self)
        dialog.exec()

    def _handle_dirty_changed(self) -> None:
        """Handle when the current project's dirty state changes."""
        self._update_window_title()

    def _handle_photos_changed(self) -> None:
        """Handle when the current project's photos change."""
        project = self.model.current_project
        if project is not None:
            project_directory = project.project_file.parent.resolve() if project.project_file else None
            self.tree_dock.set_photos(project.photos, project_directory=project_directory)
        self._update_window_title()
        self._update_thumbnails()

    def _handle_photo_opened(self, item: QPhotoModel | None) -> None:
        """Handle when the selected photo changes."""
        self.model.current_photo = item

    def _handle_labels_changed(self) -> None:
        """Replace the label rows with the active project's current labels."""
        self.labels_dock.set_labels(self.model.current_project.labels)

    def _handle_current_project_changed(self, project: QProjectModel) -> None:
        """Handle when the current project changes."""
        self._bind_project_signals(project)
        self._handle_labels_changed()
        project_directory = project.project_file.parent.resolve() if project.project_file else None
        self.tree_dock.set_photos(project.photos, project_directory=project_directory, reset_active=True)
        self._update_window_title()
        self._update_thumbnails()
        self._handle_current_photo_changed(self.model.current_photo)

    def _handle_current_photo_changed(self, photo: QPhotoModel | None) -> None:
        """Handle when the current photo changes."""
        self.central_widget.show_photo(photo, self.model.current_project)
        self.editor_dock.update_with_photo(photo)
        self._update_window_title()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Prompt to save unsaved project changes before closing the application."""
        if not QProjectModel.save_project_if_dirty(self, self.model.current_project, self.model.projects_path):
            event.ignore()
            return
        self.write_settings()
        super().closeEvent(event)
        event.accept()

    def write_settings(self) -> None:
        """Write window settings to persistent storage."""
        self.model.main_window_geometry = self.saveGeometry()
        self.model.main_window_state = self.saveState()
        self.model.write_settings()

    def read_settings(self) -> None:
        """Read window settings from persistent storage."""
        self.restoreGeometry(self.model.main_window_geometry)
        self.restoreState(self.model.main_window_state)
