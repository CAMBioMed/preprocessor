"""Flat project label presentation and selection-aware editing intents."""

from collections.abc import Iterable

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QDockWidget, QHeaderView, QMenu, QTreeWidgetItem, QWidget

from preprocessor.gui.designer.ui_labels_dock import Ui_LabelsDock
from preprocessor.gui.model._q_annotation_label_model import QAnnotationLabelModel
from preprocessor.gui.utils import icon_from_resource


def _label_sort_key(label: QAnnotationLabelModel) -> tuple[bool, str, bool, int]:
    """Sort trimmed, case-insensitive codes first, then numeric IDs, with unknown IDs last."""
    code = (label.coralnet_short_code or "").strip().casefold()
    if code:
        return False, code, False, 0
    return True, "", label.coralnet_id is None, label.coralnet_id or 0


class _LabelTreeItem(QTreeWidgetItem):
    """Compare label columns using case-insensitive text and numeric CoralNet IDs."""

    def __init__(self, label: QAnnotationLabelModel) -> None:
        super().__init__(
            [
                label.displayName(),
                label.coralnet_short_code or "",
                "" if label.coralnet_id is None else str(label.coralnet_id),
            ]
        )
        self.setData(0, Qt.ItemDataRole.UserRole, label)
        self._sort_keys = (
            (False, self.text(0).casefold(), False, 0),
            _label_sort_key(label),
            (label.coralnet_id is None, "", False, label.coralnet_id or 0),
        )

    def __lt__(self, other: QTreeWidgetItem) -> bool:
        """Compare the active column, leaving direction to the tree's sort order."""
        tree = self.treeWidget()
        if tree is None or not isinstance(other, _LabelTreeItem):
            return super().__lt__(other)
        column = tree.sortColumn()
        return self._sort_keys[column] < other._sort_keys[column]


class LabelsDockWidget(QDockWidget):
    """Display label names, short codes and IDs in sorted order, with shared edit actions."""

    on_add_label_action: Signal = Signal()
    """Request creation of a label in the active project."""
    on_edit_label_action: Signal = Signal(object)
    """Request editing the selected :class:`QAnnotationLabelModel` wrapper."""
    on_remove_label_action: Signal = Signal(object)
    """Request removal of the selected :class:`QAnnotationLabelModel` wrapper."""

    ui: Ui_LabelsDock
    """The dock's generated controls."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create the label tree with an optional owning widget."""
        super().__init__(parent)
        self.ui = Ui_LabelsDock()
        self.ui.setupUi(self)
        header = self.ui.treeLabels.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.ui.treeLabels.sortItems(1, Qt.SortOrder.AscendingOrder)
        header.resizeSection(0, 160)
        self.ui.treeLabels.resizeColumnToContents(1)
        self.ui.treeLabels.resizeColumnToContents(2)
        self._setup_icons()
        self.ui.addLabelAction.triggered.connect(self._add_label)
        self.ui.editLabelAction.triggered.connect(self._edit_selected_label)
        self.ui.removeLabelAction.triggered.connect(self._remove_selected_label)
        self.ui.treeLabels.itemSelectionChanged.connect(self._update_actions)
        self._context_menu = QMenu(self)
        self._context_menu.addActions([self.ui.editLabelAction, self.ui.removeLabelAction])
        self.ui.treeLabels.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.ui.treeLabels.customContextMenuRequested.connect(self._handle_context_menu)

    def _setup_icons(self) -> None:
        """Use bundled tag icons for the shared label actions."""
        self.ui.addLabelAction.setIcon(icon_from_resource("icons/fuguex2/tag--plus.png"))
        self.ui.editLabelAction.setIcon(icon_from_resource("icons/fuguex2/tag--pencil.png"))
        self.ui.removeLabelAction.setIcon(icon_from_resource("icons/fuguex2/tag--minus.png"))

    def _handle_context_menu(self, pos: QPoint) -> None:
        """Select the clicked label and offer the toolbar's Edit and Remove actions."""
        tree = self.ui.treeLabels
        item = tree.itemAt(pos)
        if item is None:
            return
        tree.setCurrentItem(item)
        self._context_menu.exec(tree.viewport().mapToGlobal(pos))

    def set_labels(self, labels: Iterable[QAnnotationLabelModel]) -> None:
        """
        Refresh rows while preserving header sorting, column widths and wrapper selection.

        Initially sort by trimmed, case-insensitive code, then codeless labels by
        numeric CoralNet ID, with missing IDs last. Header clicks select a column
        and direction; ID sorting is numeric. Ties retain input order. Consume the
        iterable once without reordering project data.
        """
        selected = self._selected_label()
        tree = self.ui.treeLabels
        tree.setSortingEnabled(False)
        tree.clear()
        for label in labels:
            item = _LabelTreeItem(label)
            tree.addTopLevelItem(item)
            if label is selected:
                tree.setCurrentItem(item)
        tree.setSortingEnabled(True)
        self._update_actions()

    def _selected_label(self) -> QAnnotationLabelModel | None:
        """Return the selected row's wrapper, or ``None`` when no row is selected."""
        items = self.ui.treeLabels.selectedItems()
        if not items:
            return None
        label = items[0].data(0, Qt.ItemDataRole.UserRole)
        return label if isinstance(label, QAnnotationLabelModel) else None

    def _update_actions(self) -> None:
        """Enable target-dependent actions only while a label is selected."""
        selected = self._selected_label() is not None
        self.ui.editLabelAction.setEnabled(selected)
        self.ui.removeLabelAction.setEnabled(selected)

    def _add_label(self) -> None:
        """Emit an add intent for the active project."""
        self.on_add_label_action.emit()

    def _edit_selected_label(self) -> None:
        """Emit an edit intent only for a currently selected wrapper."""
        label = self._selected_label()
        if label is not None:
            self.on_edit_label_action.emit(label)

    def _remove_selected_label(self) -> None:
        """Emit a remove intent only for a currently selected wrapper."""
        label = self._selected_label()
        if label is not None:
            self.on_remove_label_action.emit(label)
