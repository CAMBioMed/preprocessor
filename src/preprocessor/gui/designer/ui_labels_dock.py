# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'labels_dock.ui'
##
## Created by: Qt User Interface Compiler version 6.11.3
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QBrush, QColor, QConicalGradient,
    QCursor, QFont, QFontDatabase, QGradient,
    QIcon, QImage, QKeySequence, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
    QTransform)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDockWidget, QGridLayout,
    QHeaderView, QSizePolicy, QToolBar, QTreeWidget,
    QTreeWidgetItem, QWidget)

class Ui_LabelsDock(object):
    def setupUi(self, LabelsDock):
        if not LabelsDock.objectName():
            LabelsDock.setObjectName(u"LabelsDock")
        self.addLabelAction = QAction(LabelsDock)
        self.addLabelAction.setObjectName(u"addLabelAction")
        self.editLabelAction = QAction(LabelsDock)
        self.editLabelAction.setObjectName(u"editLabelAction")
        self.editLabelAction.setEnabled(False)
        self.removeLabelAction = QAction(LabelsDock)
        self.removeLabelAction.setObjectName(u"removeLabelAction")
        self.removeLabelAction.setEnabled(False)
        self.dockWidgetContents = QWidget()
        self.dockWidgetContents.setObjectName(u"dockWidgetContents")
        self.gridLayout = QGridLayout(self.dockWidgetContents)
        self.gridLayout.setObjectName(u"gridLayout")
        self.gridLayout.setContentsMargins(3, 3, 3, 3)
        self.toolbar = QToolBar(self.dockWidgetContents)
        self.toolbar.setObjectName(u"toolbar")
        self.toolbar.setMovable(False)
        self.toolbar.setFloatable(False)
        self.toolbar.setOrientation(Qt.Horizontal)
        self.toolbar.setToolButtonStyle(Qt.ToolButtonIconOnly)

        self.gridLayout.addWidget(self.toolbar, 0, 0, 1, 1)

        self.treeLabels = QTreeWidget(self.dockWidgetContents)
        self.treeLabels.setObjectName(u"treeLabels")
        self.treeLabels.setSelectionMode(QAbstractItemView.SingleSelection)
        self.treeLabels.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.treeLabels.setDragEnabled(False)
        self.treeLabels.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.treeLabels.setSortingEnabled(False)
        self.treeLabels.setHeaderHidden(False)

        self.gridLayout.addWidget(self.treeLabels, 1, 0, 1, 1)

        self.gridLayout.setRowStretch(1, 1)
        LabelsDock.setWidget(self.dockWidgetContents)

        self.toolbar.addAction(self.addLabelAction)
        self.toolbar.addAction(self.editLabelAction)
        self.toolbar.addAction(self.removeLabelAction)

        self.retranslateUi(LabelsDock)

        QMetaObject.connectSlotsByName(LabelsDock)
    # setupUi

    def retranslateUi(self, LabelsDock):
        LabelsDock.setWindowTitle(QCoreApplication.translate("LabelsDock", u"Labels", None))
        self.addLabelAction.setText(QCoreApplication.translate("LabelsDock", u"Add", None))
        self.editLabelAction.setText(QCoreApplication.translate("LabelsDock", u"Edit", None))
        self.removeLabelAction.setText(QCoreApplication.translate("LabelsDock", u"Remove", None))
        ___qtreewidgetitem = self.treeLabels.headerItem()
        ___qtreewidgetitem.setText(2, QCoreApplication.translate("LabelsDock", u"CoralNet ID", None))
        ___qtreewidgetitem.setText(1, QCoreApplication.translate("LabelsDock", u"CoralNet Short Code", None))
        ___qtreewidgetitem.setText(0, QCoreApplication.translate("LabelsDock", u"Label", None))
    # retranslateUi

