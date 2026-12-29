from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QKeySequence
from PySide6.QtWidgets import QApplication, QDialogButtonBox
from pytestqt.qtbot import QtBot

from preprocessor.gui.message_dialog import MessageDialog


def test_should_show_plain_message_and_error_icon_when_opened(qtbot: QtBot) -> None:
    """Should show plain message and error icon when opened."""
    # Arrange
    message = "Unable to read <project> & settings."
    dialog = MessageDialog(message, "ValueError: invalid project")
    qtbot.addWidget(dialog)

    # Act
    dialog.show()
    qtbot.waitExposed(dialog)

    # Assert
    assert dialog.ui.lblMessage.text() == message
    assert dialog.ui.lblMessage.textFormat() == Qt.TextFormat.PlainText
    assert dialog.ui.lblMessage.wordWrap()
    assert not dialog.ui.lblIcon.pixmap().isNull()
    assert dialog.ui.lblIcon.geometry().right() < dialog.ui.lblMessage.geometry().left()
    assert dialog.ui.txtDetails.toPlainText() == "ValueError: invalid project"
    assert dialog.ui.txtDetails.font() == QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)


def test_should_allow_copy_but_not_edit_when_details_are_read_only(qtbot: QtBot) -> None:
    """Should allow copy but not edit when details are read only."""
    # Arrange
    details = "Traceback:\n    ValueError: invalid project"
    dialog = MessageDialog("Unable to load project.", details)
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)
    editor = dialog.ui.txtDetails
    clipboard = QApplication.clipboard()
    previous_text = clipboard.text()

    # Act
    try:
        editor.setFocus()
        editor.selectAll()
        qtbot.keySequence(editor, QKeySequence(QKeySequence.StandardKey.Copy))

        # Assert: selected diagnostics can be copied.
        assert clipboard.text() == details

        # Act: typing must not replace the selection.
        qtbot.keyClicks(editor, "replacement")

        # Assert
        assert editor.isReadOnly()
        assert editor.toPlainText() == details
    finally:
        clipboard.setText(previous_text)


def test_should_close_when_close_button_is_clicked(qtbot: QtBot) -> None:
    """Should close when Close button is clicked."""
    # Arrange
    dialog = MessageDialog("An error occurred.")
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)

    # Act
    qtbot.mouseClick(dialog.ui.btnButtons.button(QDialogButtonBox.StandardButton.Close), Qt.MouseButton.LeftButton)

    # Assert
    assert not dialog.isVisible()
    assert dialog.ui.txtDetails.toPlainText() == ""
