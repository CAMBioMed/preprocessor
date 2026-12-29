"""Add or edit a project label with collection-aware validation."""

import uuid

from PySide6.QtWidgets import QDialog, QLineEdit, QWidget

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.gui.designer.ui_label_dialog import Ui_LabelDialog
from preprocessor.gui.model import QAnnotationLabelModel, QProjectModel


class LabelDialog(QDialog):
    """Apply a complete validated label, or reject without changing the project."""

    ui: Ui_LabelDialog
    """The dialog's generated fields, validation feedback and Apply/Cancel controls."""

    def __init__(
        self,
        project: QProjectModel,
        label: QAnnotationLabelModel | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """
        Populate the form without mutating the project.

        Apply validates required name and unique optional CoralNet identifiers,
        showing inline feedback on failure. Success adds a label or edits the
        existing wrapper in place and accepts the dialog. Cancel rejects all input.

        :param project: Project whose labels are checked and mutated on success.
        :param label: Existing edit target, or ``None`` to add a new UUID-backed label.
        :param parent: Optional owning widget.
        """
        super().__init__(parent)
        self._project = project
        self._label = label
        self.ui = Ui_LabelDialog()
        self.ui.setupUi(self)
        self.setWindowTitle("Add label" if label is None else "Edit label")
        if label is not None:
            self.ui.txtName.setText(label.name)
            self.ui.txtCoralnetId.setText("" if label.coralnet_id is None else str(label.coralnet_id))
            self.ui.txtCoralnetShortCode.setText(label.coralnet_short_code or "")
        self.ui.btnCancel.clicked.connect(self.reject)
        self.ui.btnApply.clicked.connect(self._apply_changes)

    def _show_error(self, message: str, field: QLineEdit) -> None:
        """Keep the dialog open with plain-text feedback and focus the invalid field."""
        self.ui.lblError.setText(message)
        self.ui.lblError.show()
        field.setFocus()

    def _apply_changes(self) -> None:
        """Validate all input before adding or editing a label, then accept on success."""
        name = self.ui.txtName.text()
        id_text = self.ui.txtCoralnetId.text().strip()
        code = self.ui.txtCoralnetShortCode.text().strip() or None
        if not name.strip():
            self._show_error("Name is required.", self.ui.txtName)
            return
        try:
            coralnet_id = int(id_text, 10) if id_text else None
        except ValueError:
            self._show_error("CoralNet ID must be an integer.", self.ui.txtCoralnetId)
            return

        if coralnet_id is not None and any(
            other is not self._label and other.coralnet_id == coralnet_id for other in self._project.labels
        ):
            self._show_error("CoralNet ID is already used by another label.", self.ui.txtCoralnetId)
            return
        if code is not None and any(
            other is not self._label and (other.coralnet_short_code or "").strip().casefold() == code.casefold()
            for other in self._project.labels
        ):
            self._show_error("CoralNet short code is already used by another label.", self.ui.txtCoralnetShortCode)
            return

        if self._label is None:
            label_id = uuid.uuid4()
            while any(other.id == label_id for other in self._project.labels):
                label_id = uuid.uuid4()
        else:
            label_id = self._label.id
        candidate = AnnotationLabel(id=label_id, name=name, coralnet_id=coralnet_id, coralnet_short_code=code)
        if self._label is None:
            self._project.labels.append(QAnnotationLabelModel(candidate))
        else:
            self._label.name = candidate.name
            self._label.coralnet_id = candidate.coralnet_id
            self._label.coralnet_short_code = candidate.coralnet_short_code
        self.accept()
