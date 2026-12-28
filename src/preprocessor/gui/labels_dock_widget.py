"""Read-only presentation of a project's flat labels."""

from collections.abc import Iterable

from PySide6.QtWidgets import QDockWidget, QTreeWidgetItem, QWidget

from preprocessor.gui.designer.ui_labels_dock import Ui_LabelsDock
from preprocessor.gui.model._q_annotation_label_model import QAnnotationLabelModel


class LabelsDockWidget(QDockWidget):
    """Display project labels in their supplied order without editing or grouping."""

    ui: Ui_LabelsDock
    """The dock's generated controls."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create the label tree with an optional owning widget."""
        super().__init__(parent)
        self.ui = Ui_LabelsDock()
        self.ui.setupUi(self)

    def set_labels(self, labels: Iterable[QAnnotationLabelModel]) -> None:
        """Replace all rows with literal label names; empty input clears the tree."""
        self.ui.treeLabels.clear()
        for label in labels:
            item = QTreeWidgetItem()
            item.setText(0, label.name)
            self.ui.treeLabels.addTopLevelItem(item)
