"""Observable flat label tree behavior."""

from uuid import UUID

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QAbstractItemView, QApplication, QMenu, QToolButton
from pytestqt.qtbot import QtBot

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.gui.labels_dock_widget import LabelsDockWidget
from preprocessor.gui.model._q_annotation_label_model import QAnnotationLabelModel
from preprocessor.gui.model._q_project_model import QProjectModel


def _request_context_menu(qtbot: QtBot, dock: LabelsDockWidget, pos: QPoint, action_index: int | None) -> list[str]:
    """Send a mouse context-menu event and safely click or dismiss the actual popup."""
    texts: list[str] = []
    errors: list[Exception] = []

    def interact() -> None:
        menu = QApplication.activePopupWidget()
        if not isinstance(menu, QMenu):
            return
        try:
            actions = menu.actions()
            texts.extend(action.text() for action in actions)
            if action_index is not None:
                qtbot.mouseClick(
                    menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(actions[action_index]).center()
                )
        except Exception as exc:
            errors.append(exc)
        finally:
            menu.close()

    timer = QTimer(dock)
    timer.setSingleShot(True)
    timer.timeout.connect(interact)
    timer.start(0)
    viewport = dock.ui.treeLabels.viewport()
    event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, viewport.mapToGlobal(pos))
    try:
        QApplication.sendEvent(viewport, event)
    finally:
        timer.stop()
    if errors:
        raise errors[0]
    return texts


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
    assert tree.columnCount() == 3
    assert not tree.isHeaderHidden()
    assert tree.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers
    assert tree.dragDropMode() == QAbstractItemView.DragDropMode.NoDragDrop
    assert tree.selectionMode() == QAbstractItemView.SelectionMode.SingleSelection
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


def test_should_show_sorted_columns_when_labels_have_codes_and_optional_ids(qtbot: QtBot) -> None:
    """Should show sorted columns when labels have codes and optional IDs."""
    # Arrange: source order is deliberately different from the display order.
    values: list[tuple[str, str | None, int | None]] = [
        ("Unknown", None, None),
        ("Ten", None, 10),
        ("Bee", "b", 7),
        ("Two", "", 2),
        ("Ay", " A ", 99),
        ("Negative", None, -3),
        ("Zero", "   ", 0),
        ("Tie", "a", None),
        ("Two tie", None, 2),
    ]
    project = QProjectModel()
    labels = [
        QAnnotationLabelModel(
            AnnotationLabel(id=UUID(int=i), name=name, coralnet_short_code=code, coralnet_id=identifier)
        )
        for i, (name, code, identifier) in enumerate(values)
    ]
    project.labels[:] = labels
    project.mark_clean()
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    dock.resize(640, 400)
    dock.show()
    qtbot.waitExposed(dock)
    tree = dock.ui.treeLabels
    # Act: consume a one-pass iterable without changing stored order.
    with qtbot.assertNotEmitted(project.on_labels_changed):
        dock.set_labels(iter(project.labels))
    # Assert: code comparison ignores case/outer spaces; missing codes use numeric IDs.
    assert not tree.isHeaderHidden()
    assert [tree.headerItem().text(column) for column in range(3)] == ["Label", "CoralNet Short Code", "CoralNet ID"]
    expected_order = [4, 7, 2, 5, 6, 3, 8, 1, 0]
    for row, index in enumerate(expected_order):
        item = tree.topLevelItem(row)
        assert item is not None
        name, code, identifier = values[index]
        assert [item.text(column) for column in range(3)] == [
            name,
            code or "",
            "" if identifier is None else str(identifier),
        ]
        assert item.data(0, Qt.ItemDataRole.UserRole) is labels[index]
    for column in range(3):
        assert not tree.isColumnHidden(column)
        assert tree.columnWidth(column) > 0
        assert tree.columnViewportPosition(column) + tree.columnWidth(column) <= tree.viewport().width()
    assert list(project.labels) == labels
    assert not project.dirty
    assert all(not label.dirty for label in labels)
    # Act: select through the code column, then move the same wrapper by changing its code.
    selected = tree.topLevelItem(2)
    assert selected is not None
    pos = QPoint(tree.columnViewportPosition(1) + tree.columnWidth(1) // 2, tree.visualItemRect(selected).center().y())
    qtbot.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=pos)
    labels[2].coralnet_short_code = "0"
    dock.set_labels(iter(project.labels))
    # Assert: selection follows the wrapper, not its old row.
    assert tree.selectedItems() == [tree.topLevelItem(0)]
    assert tree.selectedItems()[0].data(0, Qt.ItemDataRole.UserRole) is labels[2]
    assert tree.selectedItems()[0].text(1) == "0"
    # Act: removing its code moves it into the numeric-ID group.
    labels[2].coralnet_short_code = None
    labels[2].coralnet_id = -5
    dock.set_labels(iter(project.labels))
    # Assert
    assert tree.selectedItems() == [tree.topLevelItem(2)]
    assert tree.selectedItems()[0].data(0, Qt.ItemDataRole.UserRole) is labels[2]
    assert tree.selectedItems()[0].text(1) == ""
    assert tree.selectedItems()[0].text(2) == "-5"
    assert list(project.labels) == labels
    assert dock.ui.editLabelAction.isEnabled()
    assert dock.ui.removeLabelAction.isEnabled()


@pytest.mark.parametrize(
    ("column", "ascending"),
    [
        (0, ["alpha", "Beta", "Missing", "Zulu"]),
        (1, ["alpha", "Zulu", "Beta", "Missing"]),
        (2, ["Beta", "alpha", "Zulu", "Missing"]),
    ],
)
def test_should_sort_and_retain_selection_when_column_header_is_clicked(
    qtbot: QtBot, column: int, ascending: list[str]
) -> None:
    """Should sort and retain selection when column header is clicked."""
    # Arrange
    project = QProjectModel()
    labels = [
        QAnnotationLabelModel(
            AnnotationLabel(id=UUID(int=i), name=name, coralnet_short_code=code, coralnet_id=identifier)
        )
        for i, (name, code, identifier) in enumerate(
            [("Zulu", "B", 10), ("alpha", "a", 2), ("Beta", None, -1), ("Missing", None, None)]
        )
    ]
    project.labels[:] = labels
    project.mark_clean()
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    dock.resize(700, 400)
    dock.set_labels(project.labels)
    dock.show()
    qtbot.waitExposed(dock)
    tree = dock.ui.treeLabels
    header = tree.header()
    selected = tree.findItems("Zulu", Qt.MatchFlag.MatchExactly, 0)[0]
    tree.setCurrentItem(selected)
    for direction, expected in (
        (Qt.SortOrder.AscendingOrder, ascending),
        (Qt.SortOrder.DescendingOrder, list(reversed(ascending))),
    ):
        # Act: click the header, toggling once more if its first direction differs.
        pos = QPoint(header.sectionViewportPosition(column) + header.sectionSize(column) // 2, header.height() // 2)
        qtbot.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, pos=pos)
        if header.sortIndicatorOrder() != direction:
            qtbot.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, pos=pos)
        # Assert: IDs compare numerically, not as the strings "10" and "2".
        assert header.sortIndicatorSection() == column
        assert header.sortIndicatorOrder() == direction
        assert tree.topLevelItemCount() == len(expected)
        for row, name in enumerate(expected):
            item = tree.topLevelItem(row)
            assert item is not None
            assert item.text(0) == name
        assert tree.selectedItems()[0].data(0, Qt.ItemDataRole.UserRole) is labels[0]
        # Act: refresh after an ordinary label notification.
        dock.set_labels(iter(project.labels))
        # Assert: refresh preserves the user sort and selection without modifying project data.
        assert tree.topLevelItemCount() == len(expected)
        for row, name in enumerate(expected):
            item = tree.topLevelItem(row)
            assert item is not None
            assert item.text(0) == name
        assert header.sortIndicatorSection() == column
        assert header.sortIndicatorOrder() == direction
        assert tree.selectedItems()[0].data(0, Qt.ItemDataRole.UserRole) is labels[0]
        assert list(project.labels) == labels
        assert not project.dirty
        assert all(not label.dirty for label in labels)


@pytest.mark.parametrize("column", [0, 1, 2])
def test_should_keep_user_width_when_column_boundary_is_dragged(qtbot: QtBot, column: int) -> None:
    """Should keep user width when column boundary is dragged."""
    # Arrange
    label = QAnnotationLabelModel(
        AnnotationLabel(id=UUID(int=1), name="Coral", coralnet_short_code="AC", coralnet_id=7)
    )
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    dock.resize(800, 400)
    dock.set_labels([label])
    dock.show()
    qtbot.waitExposed(dock)
    tree = dock.ui.treeLabels
    header = tree.header()
    width = header.sectionSize(column)
    start = QPoint(header.sectionViewportPosition(column) + width - 1, header.height() // 2)
    end = start + QPoint(40, 0)
    # Act: use the actual header grip, including on the last column.
    qtbot.mouseMove(header.viewport(), pos=start)
    qtbot.mousePress(header.viewport(), Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(header.viewport(), pos=end)
    qtbot.mouseRelease(header.viewport(), Qt.MouseButton.LeftButton, pos=end)
    # Assert
    resized = header.sectionSize(column)
    assert resized > width
    # Act: rebuilding rows must not reset a manually chosen width.
    dock.set_labels(iter([label]))
    # Assert
    assert header.sectionSize(column) == resized
    assert not label.dirty


@pytest.mark.parametrize(
    ("code", "identifier", "expected"),
    [("AC", 42, "AC"), (None, 0, "0"), (None, None, str(UUID(int=1)))],
)
def test_should_show_fallback_when_label_has_no_name(
    qtbot: QtBot, code: str | None, identifier: int | None, expected: str
) -> None:
    """Should show fallback when label has no name."""
    # Arrange
    label = QAnnotationLabelModel(AnnotationLabel(id=UUID(int=1), coralnet_short_code=code, coralnet_id=identifier))
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    dock.show()
    qtbot.waitExposed(dock)

    # Act
    dock.set_labels([label])

    # Assert
    item = dock.ui.treeLabels.topLevelItem(0)
    assert item is not None
    assert item.text(0) == expected
    assert item.data(0, Qt.ItemDataRole.UserRole) is label


@pytest.mark.parametrize("wide_columns", [False, True])
def test_should_emit_selected_wrapper_when_toolbar_buttons_are_clicked(qtbot: QtBot, wide_columns: bool) -> None:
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
    assert isinstance(add, QToolButton)
    assert isinstance(edit, QToolButton)
    assert isinstance(remove, QToolButton)
    for button, text in ((add, "Add"), (edit, "Edit"), (remove, "Remove")):
        assert button.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
        assert not button.icon().isNull()
        assert button.toolTip() == text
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
    # Arrange: exercise a row whose full width extends beyond the visible viewport.
    tree = ui.treeLabels
    if wide_columns:
        tree.setColumnWidth(0, tree.viewport().width() * 3)
    # Act: select the second duplicate name through the visible part of its row.
    item = tree.topLevelItem(1)
    assert item is not None
    tree.scrollToItem(item)
    visible_rect = tree.visualItemRect(item).intersected(tree.viewport().rect())
    assert not visible_rect.isEmpty()
    qtbot.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=visible_rect.center())
    assert tree.selectedItems() == [item]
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


@pytest.mark.parametrize("action_index", [0, 1, None])
@pytest.mark.parametrize("initial_selection", [None, 0, 1])
def test_should_target_right_clicked_label_when_context_menu_is_used(
    qtbot: QtBot, action_index: int | None, initial_selection: int | None
) -> None:
    """Should target right clicked label when context menu is used."""
    # Arrange: duplicate names must still resolve to the clicked wrapper
    labels = [QAnnotationLabelModel(AnnotationLabel(id=UUID(int=i), name="Same")) for i in range(2)]
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    dock.set_labels(labels)
    dock.resize(260, 350)
    dock.show()
    qtbot.waitExposed(dock)
    tree = dock.ui.treeLabels
    first = tree.topLevelItem(0)
    second = tree.topLevelItem(1)
    assert first is not None
    assert second is not None
    if initial_selection is not None:
        tree.setCurrentItem(first if initial_selection == 0 else second)
    intents: list[tuple[str, QAnnotationLabelModel]] = []
    dock.on_edit_label_action.connect(lambda label: intents.append(("Edit", label)))
    dock.on_remove_label_action.connect(lambda label: intents.append(("Remove", label)))
    # Act: open the real popup on the other row, then click an action or dismiss it
    tree.scrollToItem(second)
    visible_rect = tree.visualItemRect(second).intersected(tree.viewport().rect())
    assert not visible_rect.isEmpty()
    texts = _request_context_menu(qtbot, dock, visible_rect.center(), action_index)
    # Assert
    assert texts == ["Edit", "Remove"]
    assert tree.selectedItems() == [second]
    assert intents == ([] if action_index is None else [(texts[action_index], labels[1])])
    assert dock.ui.editLabelAction.isEnabled()
    assert dock.ui.removeLabelAction.isEnabled()
    assert all(not label.dirty for label in labels)


@pytest.mark.parametrize(("has_labels", "selected"), [(False, False), (True, False), (True, True)])
def test_should_offer_no_label_actions_when_context_menu_is_requested_on_empty_space(
    qtbot: QtBot, has_labels: bool, selected: bool
) -> None:
    """Should offer no label actions when context menu is requested on empty space."""
    # Arrange
    dock = LabelsDockWidget()
    qtbot.addWidget(dock)
    labels = [QAnnotationLabelModel(AnnotationLabel(id=UUID(int=1), name="Coral"))] if has_labels else []
    dock.set_labels(labels)
    dock.resize(260, 350)
    dock.show()
    qtbot.waitExposed(dock)
    tree = dock.ui.treeLabels
    if selected:
        item = tree.topLevelItem(0)
        assert item is not None
        tree.setCurrentItem(item)
    previous_selection = tree.selectedItems()
    pos = QPoint(10, tree.viewport().height() - 10)
    assert tree.itemAt(pos) is None
    # Act
    texts = _request_context_menu(qtbot, dock, pos, None)
    # Assert
    assert texts == []
    assert tree.selectedItems() == previous_selection
    assert dock.ui.editLabelAction.isEnabled() == selected
    assert dock.ui.removeLabelAction.isEnabled() == selected
    assert all(not label.dirty for label in labels)
