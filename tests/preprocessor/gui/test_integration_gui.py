from pathlib import Path

from _pytest.monkeypatch import MonkeyPatch
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from preprocessor.gui.utils import (
    patch_getOpenFileNames_dialog,
    patch_getSaveFileName_dialog,
)


def test_should_add_images_and_save_project_when_new_project_is_created(
    qtbot: QtBot, tmp_path: Path, monkeypatch: MonkeyPatch, auto_close_progress_dialog: object
) -> None:
    """
    Integration test: New Project -> add images -> save -> quit.

    This test simulates the user clicking New Project in the launch dialog (we monkeypatch
    the file dialogs to avoid UI popups), then opens the main window, adds two images from
    the example set, saves the project to disk and closes the window.
    """
    with qtbot.capture_exceptions():
        # Local imports (import under test-time Qt app context)
        from preprocessor.gui.launch_dialog import LaunchDialog
        from preprocessor.gui.main_window import MainWindow
        from preprocessor.gui.model import QApplicationState

        # Prepare project file path in a temporary directory
        project_file = tmp_path / "test_project.pbproj"

        # Patch the save dialog used by "New Project" to return our temporary filename
        patch_getSaveFileName_dialog(str(project_file), monkeypatch)

        # Create the application model and show the launch dialog
        model = QApplicationState()
        model.read_settings()

        launch = LaunchDialog(model)
        qtbot.addWidget(launch)
        launch.show()
        qtbot.waitExposed(launch)

        # Simulate clicking the New Project button (which will call our patched getSaveFileName)
        qtbot.mouseClick(launch.ui.btnNewProject, Qt.MouseButton.LeftButton)

        # The dialog handler should have returned the project and accepted the dialog
        assert launch.project_model is not None
        model.current_project = launch.project_model

        # Now open the main window for that model
        main_win = MainWindow(model)
        qtbot.addWidget(main_win)
        main_win.show()
        qtbot.waitExposed(main_win)

        # Copy example images into the project directory so the directory tree can group them
        photos_dir = tmp_path / "photos"
        photos_dir.mkdir()
        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        example_photos_dir = (repo_root / "tests" / "preprocessor" / "photos").resolve()
        img1_src = (example_photos_dir / "IMG_1054.JPG").resolve()
        img2_src = (example_photos_dir / "IMG_1069.JPG").resolve()
        assert img1_src.exists(), f"Example image not found: {img1_src}"
        assert img2_src.exists(), f"Example image not found: {img2_src}"
        img1 = photos_dir / img1_src.name
        img2 = photos_dir / img2_src.name
        img1.write_bytes(img1_src.read_bytes())
        img2.write_bytes(img2_src.read_bytes())

        # Patch the open-files dialog used by the Add Photos action to return our two images
        patch_getOpenFileNames_dialog([str(img1), str(img2)], monkeypatch)

        # Trigger the Add Photos action on the thumbnail dock
        main_win.thumbnail_dock.ui.addPhotoAction.trigger()

        # Wait until the photos have been added to the project (or timeout)
        qtbot.waitUntil(lambda: len(model.current_project.photos) >= 2, timeout=3000)

        assert len(model.current_project.photos) == 2

        # Trigger save action (should write the project file set earlier)
        main_win.ui.menuFile_SaveProject.trigger()

        # Ensure file was created on disk and contains the image filenames
        assert project_file.exists(), f"Project file was not written: {project_file}"
        content = project_file.read_text(encoding="utf-8")
        assert img1.name.split(".")[0] in content
        assert img2.name.split(".")[0] in content

        # Close the main window (simulate user quit)
        main_win.close()
