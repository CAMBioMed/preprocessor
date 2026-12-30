import os
from collections.abc import Callable, Iterable

import pytest
from _pytest.monkeypatch import MonkeyPatch
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QWidget
from pytestqt.qtbot import QtBot

import preprocessor.gui.main_window as main_window_mod
from preprocessor.gui.jobs.qjobs import QJob
from preprocessor.gui.message_dialog import MessageDialog
from preprocessor.gui.progress_dialog import ProgressDialog as OrigProgressDialog


def pytest_configure() -> None:
    """Default tests to offscreen Qt rendering unless a platform is explicitly selected."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def close_message_dialog(qtbot: QtBot) -> Callable[[], list[MessageDialog]]:
    """Schedule a Close click immediately before an action opens a modal message dialog."""

    def schedule_close() -> list[MessageDialog]:
        dialogs: list[MessageDialog] = []

        def close_dialog() -> None:
            dialog = QApplication.activeModalWidget()
            assert isinstance(dialog, MessageDialog)
            dialogs.append(dialog)
            qtbot.mouseClick(
                dialog.ui.btnButtons.button(QDialogButtonBox.StandardButton.Close), Qt.MouseButton.LeftButton
            )

        QTimer.singleShot(0, close_dialog)
        return dialogs

    return schedule_close


@pytest.fixture
def auto_close_progress_dialog(monkeypatch: MonkeyPatch) -> None:
    """
    Monkeypatch MainWindow's ProgressDialog to a test variant that auto-closes.

    This fixture forces jobs to run on the Qt event loop (run_in_thread=False)
    and sets auto_close_on_finish=True so modal dialogs don't block tests.
    """

    class TestProgressDialog(OrigProgressDialog):
        def __init__(
            self,
            title: str,
            jobs: Iterable[QJob],
            parent: QWidget | None = None,
            run_in_thread: bool = True,
        ) -> None:
            # Force deterministic execution on the Qt event loop and auto-close
            super().__init__(title, jobs, parent=parent, run_in_thread=False, auto_close_on_finish=True)

    monkeypatch.setattr(main_window_mod, "ProgressDialog", TestProgressDialog)
