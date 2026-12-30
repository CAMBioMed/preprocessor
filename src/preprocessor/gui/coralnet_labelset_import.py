"""Atomic CoralNet labelset imports into observable projects."""

import logging
from itertools import chain
from pathlib import Path
from uuid import UUID, uuid4

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QWidget

from preprocessor.core.serialization.annotation_label import AnnotationLabel
from preprocessor.core.serialization.coralnet_labelset_csv_reader import read_coralnet_labelset
from preprocessor.gui.message_dialog import MessageDialog
from preprocessor.gui.model import QAnnotationLabelModel, QProjectModel

logger = logging.getLogger(__name__)


def import_coralnet_labelset(project: QProjectModel, path: Path, parent: QWidget | None = None) -> bool:
    """
    Parse, confirm conflicts once, and apply a validated labelset by CoralNet ID.

    Return ``True`` for a completed import, including a valid no-op, or ``False``
    for cancellation or a reported read/validation failure. Invalid or canceled
    imports leave the project unchanged. Changes remain unsaved until the normal
    project save action. Missing imported names never clear existing names.

    :param project: Active project receiving labels in CSV order.
    :param path: UTF-8 CoralNet labelset CSV.
    :param parent: Optional owner for conflict and diagnostic dialogs.
    """
    try:
        rows = read_coralnet_labelset(path)
        if not rows:
            return True
        by_id: dict[int, QAnnotationLabelModel] = {}
        ambiguous: set[int] = set()
        used_ids: set[UUID] = set()
        for label in project.labels:
            used_ids.add(label.id)
            if label.coralnet_id is not None:
                if label.coralnet_id in by_id:
                    ambiguous.add(label.coralnet_id)
                by_id[label.coralnet_id] = label
        differences = 0
        for row in rows:
            if row.coralnet_id in ambiguous:
                message = f"Ambiguous CoralNet ID {row.coralnet_id}: multiple existing labels"
                raise ValueError(message)
            existing = by_id.get(row.coralnet_id)
            if existing is not None and (
                existing.coralnet_short_code != row.coralnet_short_code
                or (row.name is not None and existing.name != row.name)
            ):
                differences += 1

        overwrite = False
        if differences:
            dialog = QMessageBox(parent)
            dialog.setWindowTitle("Import CoralNet labelset")
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(
                f"Imported information differs for {differences} existing label(s). Choose how to import this labelset."
            )
            dialog.setInformativeText(
                "Keep Existing adds new labels and fills missing information. "
                "Overwrite replaces supplied information. Cancel imports nothing."
            )
            cancel = dialog.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            keep = dialog.addButton("Keep Existing", QMessageBox.ButtonRole.AcceptRole)
            replace = dialog.addButton("Overwrite", QMessageBox.ButtonRole.DestructiveRole)
            dialog.setDefaultButton(keep)
            dialog.setEscapeButton(cancel)
            dialog.exec()
            clicked = dialog.clickedButton()
            if clicked not in (keep, replace):
                return False
            overwrite = clicked == replace

        changes: dict[QAnnotationLabelModel, AnnotationLabel] = {}
        additions: list[AnnotationLabel] = []
        for row in rows:
            existing = by_id.get(row.coralnet_id)
            if existing is None:
                label_id = uuid4()
                while label_id in used_ids:
                    label_id = uuid4()
                used_ids.add(label_id)
                additions.append(
                    AnnotationLabel(
                        id=label_id,
                        coralnet_id=row.coralnet_id,
                        coralnet_short_code=row.coralnet_short_code,
                        name=row.name,
                    )
                )
                continue
            code = (
                row.coralnet_short_code
                if overwrite or existing.coralnet_short_code is None
                else existing.coralnet_short_code
            )
            name = row.name if row.name is not None and (overwrite or existing.name is None) else existing.name
            if code != existing.coralnet_short_code or name != existing.name:
                changes[existing] = AnnotationLabel(
                    id=existing.id, coralnet_id=existing.coralnet_id, coralnet_short_code=code, name=name
                )

        codes: set[str] = set()
        for candidate in chain((changes.get(label, label) for label in project.labels), additions):
            code = (candidate.coralnet_short_code or "").strip().casefold()
            if code:
                if code in codes:
                    message = f"CoralNet short code is already used by another label: {candidate.coralnet_short_code!r}"
                    raise ValueError(message)
                codes.add(code)
    except (OSError, UnicodeError, ValueError) as exc:
        logger.exception("Failed to import CoralNet labelset %s: %s", path, exc)
        error_dialog = MessageDialog(f"Could not import CoralNet labelset:\n{path}", details=str(exc), parent=parent)
        error_dialog.setWindowTitle("Import CoralNet labelset Failed")
        error_dialog.exec()
        return False

    for existing, candidate in changes.items():
        existing.name = candidate.name
        existing.coralnet_short_code = candidate.coralnet_short_code
    if additions:
        project.labels[len(project.labels) :] = [QAnnotationLabelModel(candidate) for candidate in additions]
    return True
