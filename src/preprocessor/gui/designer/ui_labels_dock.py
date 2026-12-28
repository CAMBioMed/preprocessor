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
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDockWidget, QGridLayout,
    QHeaderView, QSizePolicy, QTreeWidget, QTreeWidgetItem,
    QWidget)

class Ui_LabelsDock(object):
    def setupUi(self, LabelsDock):
        if not LabelsDock.objectName():
            LabelsDock.setObjectName(u"LabelsDock")
        self.dockWidgetContents = QWidget()
        self.dockWidgetContents.setObjectName(u"dockWidgetContents")
        self.gridLayout = QGridLayout(self.dockWidgetContents)
        self.gridLayout.setObjectName(u"gridLayout")
        self.gridLayout.setContentsMargins(3, 3, 3, 3)
        self.treeLabels = QTreeWidget(self.dockWidgetContents)
        self.treeLabels.setObjectName(u"treeLabels")
        self.treeLabels.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.treeLabels.setDragEnabled(False)
        self.treeLabels.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.treeLabels.setSortingEnabled(False)
        self.treeLabels.setHeaderHidden(True)

        self.gridLayout.addWidget(self.treeLabels, 0, 0, 1, 1)

        LabelsDock.setWidget(self.dockWidgetContents)

        self.retranslateUi(LabelsDock)

        QMetaObject.connectSlotsByName(LabelsDock)
    # setupUi

    def retranslateUi(self, LabelsDock):
        LabelsDock.setWindowTitle(QCoreApplication.translate("LabelsDock", u"Labels", None))
        ___qtreewidgetitem = self.treeLabels.headerItem()
        ___qtreewidgetitem.setText(0, QCoreApplication.translate("LabelsDock", u"Label", None))
    # retranslateUi

