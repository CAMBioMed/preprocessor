from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QDialog, QStyle, QWidget

from preprocessor.gui.designer.ui_message_dialog import Ui_MessageDialog


class MessageDialog(QDialog):
    """Show an error message with read-only, copyable diagnostic details."""

    def __init__(self, message: str, details: str = "", parent: QWidget | None = None) -> None:
        """
        Initialize an error dialog using the system icon and fixed-width font.

        :param message: Plain-text message to display beside the error icon.
        :param details: Plain-text diagnostics; an empty string leaves the details blank.
        :param parent: Parent widget, or ``None`` for a standalone dialog.
        """
        super().__init__(parent)
        self.ui = Ui_MessageDialog()
        self.ui.setupUi(self)
        self.ui.lblMessage.setText(message)
        self.ui.txtDetails.setPlainText(details)
        self.ui.txtDetails.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxCritical)
        icon_size = self.style().pixelMetric(QStyle.PixelMetric.PM_MessageBoxIconSize)
        self.ui.lblIcon.setPixmap(icon.pixmap(icon_size, icon_size))
