from pathlib import Path
from uuid import UUID

import pytest
from PySide6.QtCore import Slot
from PySide6.QtWidgets import QApplication

from preprocessor.core.serialization.project import Project
from preprocessor.gui.model import QApplicationState, QProjectModel


# Ensure a Qt application context exists for QObject usage in tests. Rely on pytest-qt's qapp.
@pytest.fixture(autouse=True)
def _ensure_qapp(qapp: QApplication) -> QApplication:
    return qapp


class TestApplicationModel:
    def test_should_return_current_project_when_current_project_is_requested(self) -> None:
        """Should return the current project when it is requested."""
        # Arrange
        app_model = QApplicationState()

        raised_on_changed = False

        @Slot()
        def handle_on_changed() -> None:
            nonlocal raised_on_changed
            raised_on_changed = True

        app_model.on_changed.connect(handle_on_changed)

        raised_on_current_project_changed = None

        @Slot(object)
        def handle_on_current_project_changed(project: QProjectModel) -> None:
            nonlocal raised_on_current_project_changed
            raised_on_current_project_changed = project

        app_model.on_current_project_changed.connect(handle_on_current_project_changed)

        project_model0 = QProjectModel(
            Project(
                id=UUID("00000000-0000-0000-0000-000000000001"), name="Project 0", metadata={}, photos=[], folders=[]
            ),
            project_file=Path("test_project0.json"),
        )

        # Assert
        assert project_model0.parent() is None
        assert not raised_on_changed
        assert raised_on_current_project_changed is None

        # Act: Set current_project to project_model0
        raised_on_changed = False
        app_model.current_project = project_model0

        # Assert
        assert app_model.current_project == project_model0
        assert project_model0.parent() == app_model
        assert raised_on_changed
        assert raised_on_current_project_changed == project_model0

        # Act: Set current_project to project_model1
        raised_on_changed = False
        project_model1 = QProjectModel(
            Project(
                id=UUID("00000000-0000-0000-0000-000000000002"), name="Project 1", metadata={}, photos=[], folders=[]
            ),
            project_file=Path("test_project1.json"),
        )
        app_model.current_project = project_model1

        # Assert
        assert app_model.current_project == project_model1
        assert project_model1.parent() == app_model
        assert project_model0.parent() is None
        assert raised_on_changed
        assert raised_on_current_project_changed == project_model1
