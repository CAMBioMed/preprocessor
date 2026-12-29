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
    assert tree.selectionMode() == QAbstractItemView.SelectionMode.SingleSelection
    assert not tree.isSortingEnabled()
    for i, name in enumerate(names):
        item = tree.topLevelItem(i)
        assert item is not None
        assert item.text(0) == name
        assert item.childCount() == 0
        assert not item.flags() & Qt.ItemFlag.ItemIsEditable
        assert item.data(0, Qt.ItemDataRole.CheckStateRole) is None
        assert item.data(0, Qt.ItemDataRole.UserRole) is labels[i]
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


def test_should_emit_selected_wrapper_when_toolbar_buttons_are_clicked(qtbot: QtBot) -> None:
    """Should emit selected wrapper when toolbar buttons are clicked."""
    # Arrange
    labels = [QAnnotationLabelModel(AnnotationLabel(id=UUID(int=i), name="Same")) for i in range(2)]
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    dock.set_labels(iter(labels))
    dock.show()
    qtbot.waitExposed(dock)
    ui = dock.ui
    add = ui.toolbar.widgetForAction(ui.addLabelAction)
    edit = ui.toolbar.widgetForAction(ui.editLabelAction)
    remove = ui.toolbar.widgetForAction(ui.removeLabelAction)
    assert add is not None
    assert edit is not None
    assert remove is not None
    added: list[bool] = []
    edited: list[QAnnotationLabelModel] = []
    removed: list[QAnnotationLabelModel] = []
    dock.on_add_label_action.connect(lambda: added.append(True))
    dock.on_edit_label_action.connect(edited.append)
    dock.on_remove_label_action.connect(removed.append)
    # Act / Assert: no selection means no target-dependent intent
    assert add.isEnabled()
    assert not edit.isEnabled()
    assert not remove.isEnabled()
    qtbot.mouseClick(add, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(edit, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(remove, Qt.MouseButton.LeftButton)
    assert added == [True]
    assert edited == removed == []
    # Act: select the second duplicate name by clicking its actual row
    item = ui.treeLabels.topLevelItem(1)
    assert item is not None
    qtbot.mouseClick(
        ui.treeLabels.viewport(), Qt.MouseButton.LeftButton, pos=ui.treeLabels.visualItemRect(item).center()
    )
    qtbot.mouseClick(edit, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(remove, Qt.MouseButton.LeftButton)
    # Assert
    assert edited == [labels[1]]
    assert removed == [labels[1]]
    # Act / Assert: deselection must not use a stale current item
    ui.treeLabels.clearSelection()
    assert ui.treeLabels.currentItem() is item
    assert not edit.isEnabled()
    assert not remove.isEnabled()


def test_should_retain_only_identical_selection_when_labels_are_rebuilt(qtbot: QtBot) -> None:
    """Should retain only identical selection when labels are rebuilt."""
    # Arrange
    first = QAnnotationLabelModel(AnnotationLabel(id=UUID(int=1), name="Same"))
    selected = QAnnotationLabelModel(AnnotationLabel(id=UUID(int=2), name="Same"))
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    dock.set_labels([first, selected])
    item = dock.ui.treeLabels.topLevelItem(1)
    assert item is not None
    dock.ui.treeLabels.setCurrentItem(item)
    # Act
    selected.name = "Renamed"
    dock.set_labels(iter([selected, first]))
    # Assert
    items = dock.ui.treeLabels.selectedItems()
    assert len(items) == 1
    assert items[0].text(0) == "Renamed"
    assert items[0].data(0, Qt.ItemDataRole.UserRole) is selected
    assert dock.ui.editLabelAction.isEnabled()
    # Act / Assert: disappearing selection must not auto-select the remaining row
    dock.set_labels([first])
    assert not dock.ui.treeLabels.selectedItems()
    assert not dock.ui.editLabelAction.isEnabled()
    assert not dock.ui.removeLabelAction.isEnabled()
    # Act / Assert: same UUID in another project is not the selected wrapper
    first_item = dock.ui.treeLabels.topLevelItem(0)
    assert first_item is not None
    dock.ui.treeLabels.setCurrentItem(first_item)
    replacement = QAnnotationLabelModel(AnnotationLabel(id=first.id, name=first.name))
    dock.set_labels([replacement])
    assert not dock.ui.treeLabels.selectedItems()
    assert not dock.ui.editLabelAction.isEnabled()
    dock.set_labels([])
    assert not dock.ui.removeLabelAction.isEnabled()
