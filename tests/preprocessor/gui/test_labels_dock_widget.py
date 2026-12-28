"""Observable flat label tree behavior."""

from uuid import UUID

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView
from pytestqt.qtbot import QtBot

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.gui.labels_dock_widget import LabelsDockWidget
from preprocessor.gui.model._q_annotation_label_model import QAnnotationLabelModel


def test_should_preserve_literal_flat_names_when_labels_are_displayed(qtbot: QtBot) -> None:
    """Should preserve literal flat names when labels are displayed."""
    # Arrange
    names = ["Zebra", "Coral / Branch", "Coral / Branch", "  Corail é  ", ""]
    labels = [QAnnotationLabelModel(AnnotationLabel(id=UUID(int=i), name=name)) for i, name in enumerate(names)]
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    tree = dock.ui.treeLabels
    # Act: consume a one-pass iterable
    dock.set_labels(iter(labels))
    # Assert
    assert tree.topLevelItemCount() == len(names)
    assert tree.columnCount() == 1
    assert tree.isHeaderHidden()
    assert tree.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers
    assert tree.dragDropMode() == QAbstractItemView.DragDropMode.NoDragDrop
    assert not tree.isSortingEnabled()
    for i, name in enumerate(names):
        item = tree.topLevelItem(i)
        assert item is not None
        assert item.text(0) == name
        assert item.childCount() == 0
        assert not item.flags() & Qt.ItemFlag.ItemIsEditable
        assert item.data(0, Qt.ItemDataRole.CheckStateRole) is None
    assert all(not label.dirty for label in labels)
    # Act / Assert: replacement and clearing leave no stale rows
    dock.set_labels(labels[:1])
    assert tree.topLevelItemCount() == 1
    first = tree.topLevelItem(0)
    assert first is not None
    assert first.text(0) == "Zebra"
    dock.set_labels([])
    assert tree.topLevelItemCount() == 0
    assert all(not label.dirty for label in labels)
