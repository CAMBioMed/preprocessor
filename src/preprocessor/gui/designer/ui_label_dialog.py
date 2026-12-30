# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'label_dialog.ui'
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
from PySide6.QtWidgets import (QApplication, QDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QSizePolicy,
    QSpacerItem, QVBoxLayout, QWidget)

class Ui_LabelDialog(object):
    def setupUi(self, LabelDialog):
        if not LabelDialog.objectName():
            LabelDialog.setObjectName(u"LabelDialog")
        self.verticalLayout = QVBoxLayout(LabelDialog)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.formLayout = QFormLayout()
        self.formLayout.setObjectName(u"formLayout")
        self.lblName = QLabel(LabelDialog)
        self.lblName.setObjectName(u"lblName")

        self.formLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.lblName)

        self.txtName = QLineEdit(LabelDialog)
        self.txtName.setObjectName(u"txtName")

        self.formLayout.setWidget(0, QFormLayout.ItemRole.FieldRole, self.txtName)

        self.lblCoralnetId = QLabel(LabelDialog)
        self.lblCoralnetId.setObjectName(u"lblCoralnetId")

        self.formLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.lblCoralnetId)

        self.txtCoralnetId = QLineEdit(LabelDialog)
        self.txtCoralnetId.setObjectName(u"txtCoralnetId")

        self.formLayout.setWidget(1, QFormLayout.ItemRole.FieldRole, self.txtCoralnetId)

        self.lblCoralnetShortCode = QLabel(LabelDialog)
        self.lblCoralnetShortCode.setObjectName(u"lblCoralnetShortCode")

        self.formLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.lblCoralnetShortCode)

        self.txtCoralnetShortCode = QLineEdit(LabelDialog)
        self.txtCoralnetShortCode.setObjectName(u"txtCoralnetShortCode")

        self.formLayout.setWidget(2, QFormLayout.ItemRole.FieldRole, self.txtCoralnetShortCode)


        self.verticalLayout.addLayout(self.formLayout)

        self.lblError = QLabel(LabelDialog)
        self.lblError.setObjectName(u"lblError")
        self.lblError.setVisible(False)
        self.lblError.setTextFormat(Qt.PlainText)
        self.lblError.setWordWrap(True)

        self.verticalLayout.addWidget(self.lblError)

        self.buttonLayout = QHBoxLayout()
        self.buttonLayout.setObjectName(u"buttonLayout")
        self.buttonSpacer = QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonLayout.addItem(self.buttonSpacer)

        self.btnApply = QPushButton(LabelDialog)
        self.btnApply.setObjectName(u"btnApply")

        self.buttonLayout.addWidget(self.btnApply)

        self.btnCancel = QPushButton(LabelDialog)
        self.btnCancel.setObjectName(u"btnCancel")

        self.buttonLayout.addWidget(self.btnCancel)


        self.verticalLayout.addLayout(self.buttonLayout)

#if QT_CONFIG(shortcut)
        self.lblName.setBuddy(self.txtName)
        self.lblCoralnetId.setBuddy(self.txtCoralnetId)
        self.lblCoralnetShortCode.setBuddy(self.txtCoralnetShortCode)
#endif // QT_CONFIG(shortcut)

        self.retranslateUi(LabelDialog)

        self.btnApply.setDefault(True)


        QMetaObject.connectSlotsByName(LabelDialog)
    # setupUi

    def retranslateUi(self, LabelDialog):
        self.lblName.setText(QCoreApplication.translate("LabelDialog", u"Name (optional)", None))
        self.lblCoralnetId.setText(QCoreApplication.translate("LabelDialog", u"CoralNet ID (optional)", None))
        self.lblCoralnetShortCode.setText(QCoreApplication.translate("LabelDialog", u"CoralNet short code (optional)", None))
        self.lblError.setText("")
        self.btnApply.setText(QCoreApplication.translate("LabelDialog", u"Apply", None))
        self.btnCancel.setText(QCoreApplication.translate("LabelDialog", u"Cancel", None))
        pass
    # retranslateUi

