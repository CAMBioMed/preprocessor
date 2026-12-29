# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'message_dialog.ui'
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
from PySide6.QtWidgets import (QAbstractButton, QApplication, QDialog, QDialogButtonBox,
    QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPlainTextEdit, QSizePolicy, QWidget)

class Ui_MessageDialog(object):
    def setupUi(self, MessageDialog):
        if not MessageDialog.objectName():
            MessageDialog.setObjectName(u"MessageDialog")
        MessageDialog.resize(701, 366)
        self.gridLayout = QGridLayout(MessageDialog)
        self.gridLayout.setObjectName(u"gridLayout")
        self.frame = QFrame(MessageDialog)
        self.frame.setObjectName(u"frame")
        self.frame.setFrameShape(QFrame.Shape.NoFrame)
        self.frame.setFrameShadow(QFrame.Shadow.Raised)
        self.horizontalLayout = QHBoxLayout(self.frame)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.lblIcon = QLabel(self.frame)
        self.lblIcon.setObjectName(u"lblIcon")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.lblIcon.sizePolicy().hasHeightForWidth())
        self.lblIcon.setSizePolicy(sizePolicy)
        self.lblIcon.setAlignment(Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignHCenter)

        self.horizontalLayout.addWidget(self.lblIcon)

        self.lblMessage = QLabel(self.frame)
        self.lblMessage.setObjectName(u"lblMessage")
        self.lblMessage.setTextFormat(Qt.TextFormat.PlainText)
        self.lblMessage.setWordWrap(True)

        self.horizontalLayout.addWidget(self.lblMessage)


        self.gridLayout.addWidget(self.frame, 0, 0, 1, 1)

        self.btnButtons = QDialogButtonBox(MessageDialog)
        self.btnButtons.setObjectName(u"btnButtons")
        self.btnButtons.setOrientation(Qt.Orientation.Horizontal)
        self.btnButtons.setStandardButtons(QDialogButtonBox.StandardButton.Close)

        self.gridLayout.addWidget(self.btnButtons, 2, 0, 1, 1)

        self.txtDetails = QPlainTextEdit(MessageDialog)
        self.txtDetails.setObjectName(u"txtDetails")
        self.txtDetails.setReadOnly(True)

        self.gridLayout.addWidget(self.txtDetails, 1, 0, 1, 1)


        self.retranslateUi(MessageDialog)
        self.btnButtons.rejected.connect(MessageDialog.reject)

        QMetaObject.connectSlotsByName(MessageDialog)
    # setupUi

    def retranslateUi(self, MessageDialog):
        MessageDialog.setWindowTitle(QCoreApplication.translate("MessageDialog", u"Error", None))
        self.lblIcon.setText("")
        self.lblMessage.setText(QCoreApplication.translate("MessageDialog", u"An error occurred.", None))
    # retranslateUi

